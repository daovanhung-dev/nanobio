import hashlib
import json
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import select
from starlette.websockets import WebSocketDisconnect

from nanobio_backend.db.models import (
    CloudSnapshot,
    IotDevice,
    IotDeviceConsent,
    IotDeviceCredential,
    IotDeviceSession,
    IotPairingSession,
    User,
)


def _signup(client, phone: str) -> tuple[dict[str, str], dict[str, str]]:
    response = client.post(
        "/api/v1/auth/phone-signup",
        json={"phone": phone, "password": "StrongPass123", "full_name": "Nabi Test"},
    )
    assert response.status_code == 201
    data = response.json()["data"]
    return data, {"Authorization": f"Bearer {data['access_token']}"}


def _pair_device(client, headers: dict[str, str], *, device_id: str) -> tuple[str, str, str]:
    pairing = client.post("/api/v1/iot/pairing-sessions", headers=headers)
    assert pairing.status_code == 201
    pair_data = pairing.json()["data"]
    claim = client.post(
        "/api/v1/iot/devices/claim",
        json={"device_id": device_id, "pairing_token": pair_data["pairing_token"]},
    )
    assert claim.status_code == 200
    device = claim.json()["data"]
    return device["access_token"], device["refresh_token"], pair_data["pairing_session_id"]


def _login_device(client, *, device_id: str, phone: str, password: str = "StrongPass123"):
    return client.post(
        "/api/v1/iot/devices/credentials/login",
        json={
            "device_id": device_id,
            "identifier_type": "phone",
            "identifier": phone,
            "password": password,
        },
    )


def test_device_account_login_issues_only_device_scoped_tokens(runtime):
    client, factory, _ = runtime
    account, headers = _signup(client, "0912345670")
    device_id = "10123456789abcdef0123456789abcde"

    response = _login_device(client, device_id=device_id, phone="0912345670")

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["device_id"] == device_id
    assert data["protocol_version"] == 3
    assert len(data["access_token"]) >= 32
    assert len(data["refresh_token"]) >= 32
    assert "password" not in data
    with factory() as db:
        user = db.get(User, UUID(account["user"]["id"]))
        device = db.get(IotDevice, device_id)
        credentials = db.get(IotDeviceCredential, device_id)
        assert user is not None and user.password_hash != "StrongPass123"
        assert device is not None and str(device.owner_id) == account["user"]["id"]
        assert credentials is not None
        assert (
            credentials.access_token_hash
            == hashlib.sha256(data["access_token"].encode()).hexdigest()
        )
        assert (
            credentials.refresh_token_hash
            == hashlib.sha256(data["refresh_token"].encode()).hexdigest()
        )

    listed = client.get("/api/v1/iot/devices", headers=headers)
    assert listed.status_code == 200
    assert listed.json()["data"][0]["device_id"] == device_id


def test_device_account_login_rejects_bad_credentials_and_limits_retries(runtime):
    client, factory, _ = runtime
    _signup(client, "0912345671")
    device_id = "20123456789abcdef0123456789abcde"

    for attempt in range(10):
        response = _login_device(
            client,
            device_id=device_id,
            phone="0912345671",
            password="WrongPass123",
        )
        assert response.status_code == 401, attempt
        assert response.json()["businessCode"] == "INVALID_CREDENTIALS"

    limited = _login_device(
        client,
        device_id=device_id,
        phone="0912345671",
        password="WrongPass123",
    )
    assert limited.status_code == 429
    assert limited.json()["businessCode"] == "RATE_LIMITED"
    with factory() as db:
        assert db.get(IotDevice, device_id) is None


def test_device_account_login_enforces_owner_and_resets_unbound_device(runtime):
    client, factory, _ = runtime
    _, owner_headers = _signup(client, "0912345672")
    other_account, _other_headers = _signup(client, "0912345673")
    device_id = "30123456789abcdef0123456789abcde"

    initial = _login_device(client, device_id=device_id, phone="0912345672")
    assert initial.status_code == 200
    foreign = _login_device(client, device_id=device_id, phone="0912345673")
    assert foreign.status_code == 409
    assert foreign.json()["businessCode"] == "DEVICE_ALREADY_CLAIMED"

    with factory() as db:
        device = db.get(IotDevice, device_id)
        assert device is not None
        db.add(
            IotDeviceConsent(
                device_id=device_id,
                identity=True,
                profile_goals=True,
                sensitive_health=False,
                recent_tracking=False,
            )
        )
        db.add(
            IotDeviceSession(
                device_id=device_id,
                connection_id="a" * 32,
                connected_at=datetime.now(UTC),
                last_seen_at=datetime.now(UTC),
                lease_expires_at=datetime.now(UTC) + timedelta(seconds=45),
            )
        )
        db.commit()

    # The current owner can reauthenticate; the old live lease is replaced.
    renewed = _login_device(client, device_id=device_id, phone="0912345672")
    assert renewed.status_code == 200
    with factory() as db:
        assert db.get(IotDeviceSession, device_id) is None
        consent = db.get(IotDeviceConsent, device_id)
        assert consent is not None and consent.identity is True

    # An explicit unbind permits the new account to claim it and resets consent.
    unbound = client.delete(f"/api/v1/iot/devices/{device_id}", headers=owner_headers)
    assert unbound.status_code == 200
    rebound = _login_device(client, device_id=device_id, phone="0912345673")
    assert rebound.status_code == 200
    with factory() as db:
        device = db.get(IotDevice, device_id)
        consent = db.get(IotDeviceConsent, device_id)
        assert device is not None and str(device.owner_id) == other_account["user"]["id"]
        assert consent is None


def test_pairing_claim_hashes_token_and_rejects_reuse_or_second_owner(runtime):
    client, factory, _ = runtime
    _, owner_headers = _signup(client, "0912345678")
    _, other_headers = _signup(client, "0912345679")
    device_id = "0123456789abcdef0123456789abcdef"

    pairing = client.post("/api/v1/iot/pairing-sessions", headers=owner_headers)
    assert pairing.status_code == 201
    pair_data = pairing.json()["data"]
    assert pair_data["expires_in"] == 120
    assert len(pair_data["pairing_token"]) >= 32

    claim = client.post(
        "/api/v1/iot/devices/claim",
        json={"device_id": device_id, "pairing_token": pair_data["pairing_token"]},
    )
    assert claim.status_code == 200
    credential = claim.json()["data"]
    assert credential["protocol_version"] == 3
    assert credential["access_expires_in"] == 900
    assert credential["websocket_url"] == "wss://nanobio.s2w.click/api/v1/iot/ws"

    with factory() as db:
        pairing_row = db.scalar(
            select(IotPairingSession).where(
                IotPairingSession.id == UUID(pair_data["pairing_session_id"])
            )
        )
        stored = db.get(IotDeviceCredential, device_id)
        device = db.get(IotDevice, device_id)
        assert pairing_row is not None
        assert (
            pairing_row.token_hash
            == hashlib.sha256(pair_data["pairing_token"].encode()).hexdigest()
        )
        assert stored is not None
        assert (
            stored.access_token_hash
            == hashlib.sha256(credential["access_token"].encode()).hexdigest()
        )
        assert (
            stored.refresh_token_hash
            == hashlib.sha256(credential["refresh_token"].encode()).hexdigest()
        )
        assert device is not None and device.owner_id is not None

    reused = client.post(
        "/api/v1/iot/devices/claim",
        json={
            "device_id": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            "pairing_token": pair_data["pairing_token"],
        },
    )
    assert reused.status_code == 401

    other_pairing = client.post("/api/v1/iot/pairing-sessions", headers=other_headers).json()[
        "data"
    ]
    duplicate = client.post(
        "/api/v1/iot/devices/claim",
        json={"device_id": device_id, "pairing_token": other_pairing["pairing_token"]},
    )
    assert duplicate.status_code == 409

    extra_identity = client.post(
        "/api/v1/iot/devices/claim",
        json={
            "device_id": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
            "pairing_token": other_pairing["pairing_token"],
            "user_id": "owner-selected-by-client",
        },
    )
    assert extra_identity.status_code == 422

    status = client.get(
        f"/api/v1/iot/pairing-sessions/{pair_data['pairing_session_id']}",
        headers=owner_headers,
    )
    assert status.status_code == 200
    assert status.json()["data"]["status"] == "claimed"
    assert "pairing_token" not in status.json()["data"]


def test_expired_pairing_token_cannot_claim(runtime):
    client, factory, _ = runtime
    _, headers = _signup(client, "0912345680")
    pairing = client.post("/api/v1/iot/pairing-sessions", headers=headers).json()["data"]
    with factory() as db:
        row = db.scalar(
            select(IotPairingSession).where(
                IotPairingSession.id == UUID(pairing["pairing_session_id"])
            )
        )
        assert row is not None
        row.expires_at = datetime.now(UTC) - timedelta(seconds=1)
        db.commit()

    response = client.post(
        "/api/v1/iot/devices/claim",
        json={
            "device_id": "cccccccccccccccccccccccccccccccc",
            "pairing_token": pairing["pairing_token"],
        },
    )
    assert response.status_code == 401


def test_same_owner_can_reprovision_without_resetting_consent(runtime):
    client, factory, _ = runtime
    _, headers = _signup(client, "0912345689")
    device_id = "abababababababababababababababab"
    old_access, _, _ = _pair_device(client, headers, device_id=device_id)
    consent = client.put(
        f"/api/v1/iot/devices/{device_id}/consents",
        headers=headers,
        json={
            "identity": True,
            "profile_goals": True,
            "sensitive_health": False,
            "recent_tracking": False,
        },
    )
    assert consent.status_code == 200

    pairing = client.post("/api/v1/iot/pairing-sessions", headers=headers).json()["data"]
    reprovisioned = client.post(
        "/api/v1/iot/devices/claim",
        json={"device_id": device_id, "pairing_token": pairing["pairing_token"]},
    )
    assert reprovisioned.status_code == 200
    assert reprovisioned.json()["data"]["access_token"] != old_access
    listed = client.get("/api/v1/iot/devices", headers=headers).json()["data"]
    assert listed[0]["consent"]["identity"] is True
    assert listed[0]["consent"]["profile_goals"] is True

    with factory() as db:
        credentials = db.get(IotDeviceCredential, device_id)
        assert credentials is not None
        assert credentials.access_token_hash != hashlib.sha256(old_access.encode()).hexdigest()


def test_device_credentials_rotate_and_owner_scoped_operations(runtime):
    client, _, _ = runtime
    _, owner_headers = _signup(client, "0912345681")
    _, other_headers = _signup(client, "0912345682")
    device_id = "dddddddddddddddddddddddddddddddd"
    access, refresh, _ = _pair_device(client, owner_headers, device_id=device_id)

    listed = client.get("/api/v1/iot/devices", headers=owner_headers)
    assert listed.status_code == 200
    assert listed.json()["data"][0]["consent"] == {
        "identity": False,
        "profile_goals": False,
        "sensitive_health": False,
        "recent_tracking": False,
    }
    assert client.get("/api/v1/iot/devices", headers=other_headers).json()["data"] == []

    foreign_rename = client.patch(
        f"/api/v1/iot/devices/{device_id}",
        headers=other_headers,
        json={"name": "Không thuộc tài khoản"},
    )
    assert foreign_rename.status_code == 404
    foreign_unbind = client.delete(f"/api/v1/iot/devices/{device_id}", headers=other_headers)
    assert foreign_unbind.status_code == 404

    consent = client.put(
        f"/api/v1/iot/devices/{device_id}/consents",
        headers=owner_headers,
        json={
            "identity": True,
            "profile_goals": False,
            "sensitive_health": True,
            "recent_tracking": False,
        },
    )
    assert consent.status_code == 200
    assert consent.json()["data"]["sensitive_health"] is True
    assert (
        client.post(
            f"/api/v1/iot/devices/{device_id}/sensitive-unlock",
            headers=owner_headers,
            json={"confirm": True},
        ).status_code
        == 409
    )

    rotation = client.post(
        "/api/v1/iot/devices/credentials/refresh",
        json={"device_id": device_id, "refresh_token": refresh},
    )
    assert rotation.status_code == 200
    rotated = rotation.json()["data"]
    assert rotated["access_token"] != access
    replay = client.post(
        "/api/v1/iot/devices/credentials/refresh",
        json={"device_id": device_id, "refresh_token": refresh},
    )
    assert replay.status_code == 401

    unbound = client.delete(f"/api/v1/iot/devices/{device_id}", headers=owner_headers)
    assert unbound.status_code == 200
    assert unbound.json()["data"]["credentials_revoked"] is True
    assert client.get("/api/v1/iot/devices", headers=owner_headers).json()["data"] == []
    refresh_after_unbind = client.post(
        "/api/v1/iot/devices/credentials/refresh",
        json={"device_id": device_id, "refresh_token": rotated["refresh_token"]},
    )
    assert refresh_after_unbind.status_code == 401


def test_voice_response_is_bounded_at_a_word_boundary():
    from nanobio_backend.modules.iot.voice import (
        MAX_VOICE_RESPONSE_CHARS,
        _bound_voice_response,
    )

    response = "Nabi có thể giải thích chi tiết cho bạn. " * 20
    bounded = _bound_voice_response(response)

    assert len(bounded) <= MAX_VOICE_RESPONSE_CHARS
    assert bounded.endswith("…")
    assert response[len(bounded) - 1] == " "


def test_voice_partial_transcript_matching_ignores_punctuation_but_not_content():
    from nanobio_backend.modules.iot.voice import _take_complete_sentence, _transcripts_match

    assert _transcripts_match("Tôi muốn hỏi về sức khỏe", "Tôi muốn hỏi về sức khỏe.")
    assert not _transcripts_match("Tôi muốn hỏi về sức khỏe", "Tôi muốn hỏi về giấc ngủ")
    assert _take_complete_sentence("Nabi trả lời. Phần tiếp") == ("Nabi trả lời.", "Phần tiếp")


def test_voice_transcript_is_sent_before_tts_failure(runtime, monkeypatch, caplog):
    from nanobio_backend.modules.iot import voice

    client, _, settings = runtime
    _, owner_headers = _signup(client, "0912345684")
    device_id = "ffffffffffffffffffffffffffffffff"
    access, _, _ = _pair_device(client, owner_headers, device_id=device_id)
    client.app.state.settings = settings.model_copy(update={"ollama_enabled": True})

    async def transcribe(_settings, _packets):
        return "Tôi muốn hỏi về sức khỏe."

    async def synthesize(_settings, _text, *, client=None):
        raise voice.SpeechWorkerHTTPError(422)

    class FakeOllamaClient:
        def __init__(self, _settings):
            pass

        def stream(self, _messages, **_kwargs):
            yield "Nabi trả lời."

    monkeypatch.setattr(voice, "transcribe_audio", transcribe)
    monkeypatch.setattr(voice, "synthesize_audio", synthesize)
    monkeypatch.setattr(voice, "OllamaClient", FakeOllamaClient)
    caplog.set_level("INFO", logger="nanobio.iot.voice")

    ws_headers = {"Authorization": f"Bearer {access}", "Protocol-Version": "3"}
    with client.websocket_connect("/api/v1/iot/ws", headers=ws_headers) as websocket:
        hello = json.loads(websocket.receive_text())
        assert hello["type"] == "hello"

        websocket.send_text(json.dumps({"type": "listen", "state": "start", "mode": "manual"}))
        websocket.send_bytes(b"\x00\x00\x00\x03abc")
        websocket.send_text(json.dumps({"type": "listen", "state": "stop"}))

        transcript = json.loads(websocket.receive_text())
        failure = json.loads(websocket.receive_text())

    assert transcript["type"] == "stt"
    assert transcript["text"] == "Tôi muốn hỏi về sức khỏe."
    assert failure["type"] == "alert"
    assert "Tôi muốn hỏi về sức khỏe." not in caplog.text
    assert "voice transcript sent (chars=25)" in caplog.text
    assert "voice synthesis failed (worker_status=422)" in caplog.text


def test_single_websocket_lease_and_voice_exchange_stays_in_memory(runtime, monkeypatch, caplog):
    from nanobio_backend.modules.iot import voice

    client, factory, settings = runtime
    _, owner_headers = _signup(client, "0912345683")
    device_id = "eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee"
    access, _, _ = _pair_device(client, owner_headers, device_id=device_id)
    client.app.state.settings = settings.model_copy(update={"ollama_enabled": True})

    observed_messages: list[dict[str, str]] = []

    async def transcribe(_settings, _packets):
        return "Tôi muốn hỏi về sức khỏe."

    async def synthesize(_settings, text, *, client=None):
        assert text == "Nabi trả lời."
        return [b"\xf8\xff\xfe"]

    class FakeOllamaClient:
        def __init__(self, _settings):
            pass

        def stream(self, messages, **_kwargs):
            observed_messages.extend(messages)
            yield "Nabi trả lời."

    monkeypatch.setattr(voice, "transcribe_audio", transcribe)
    monkeypatch.setattr(voice, "synthesize_audio", synthesize)
    monkeypatch.setattr(voice, "OllamaClient", FakeOllamaClient)

    caplog.set_level("INFO", logger="nanobio.iot.voice")
    ws_headers = {"Authorization": f"Bearer {access}", "Protocol-Version": "3"}
    with client.websocket_connect("/api/v1/iot/ws", headers=ws_headers) as websocket:
        hello = json.loads(websocket.receive_text())
        assert hello["type"] == "hello"
        assert hello["audio_params"]["sample_rate"] == 24_000

        conflict = None
        try:
            with client.websocket_connect("/api/v1/iot/ws", headers=ws_headers):
                pass
        except WebSocketDisconnect as error:
            conflict = error
        assert conflict is not None and conflict.code == 4409

        unlock_missing_confirmation = client.post(
            f"/api/v1/iot/devices/{device_id}/sensitive-unlock",
            headers=owner_headers,
            json={"confirm": False},
        )
        assert unlock_missing_confirmation.status_code == 422

        websocket.send_text(json.dumps({"type": "listen", "state": "start", "mode": "manual"}))
        websocket.send_bytes(b"\x00\x00\x00\x03abc")
        websocket.send_text(json.dumps({"type": "listen", "state": "stop"}))
        stt = json.loads(websocket.receive_text())
        tts_start = json.loads(websocket.receive_text())
        tts_sentence = json.loads(websocket.receive_text())
        audio_frame = websocket.receive_bytes()
        tts_stop = json.loads(websocket.receive_text())

        assert stt["type"] == "stt"
        assert tts_start["state"] == "start"
        assert tts_sentence["text"] == "Nabi trả lời."
        assert audio_frame == b"\x00\x00\x00\x03\xf8\xff\xfe"
        assert tts_stop["state"] == "stop"
        assert all(
            "Tôi muốn hỏi" not in str(item)
            for item in observed_messages
            if item["role"] == "system"
        )
        assert "voice listening stopped (audio_frames=1 audio_bytes=3" in caplog.text
        assert "voice turn response sent (tts_frames=1)" in caplog.text
        assert "Tôi muốn hỏi về sức khỏe." not in caplog.text

        unlock = client.post(
            f"/api/v1/iot/devices/{device_id}/sensitive-unlock",
            headers=owner_headers,
            json={"confirm": True},
        )
        assert unlock.status_code == 200
        assert unlock.json()["data"]["expires_in"] == 300

    with factory() as db:
        assert db.get(IotDeviceSession, device_id) is None
        transcript_rows = [
            row for row in db.scalars(select(CloudSnapshot)) if "Tôi muốn hỏi" in str(row.payload)
        ]
        assert transcript_rows == []


def test_voice_uses_prepared_response_when_final_transcript_matches(runtime, monkeypatch, caplog):
    import threading

    from nanobio_backend.modules.iot import voice

    client, _, settings = runtime
    _, owner_headers = _signup(client, "0912345690")
    device_id = "a1111111111111111111111111111111"
    access, _, _ = _pair_device(client, owner_headers, device_id=device_id)
    client.app.state.settings = settings.model_copy(update={"ollama_enabled": True})
    transcript_calls: list[tuple[str, int]] = []
    streamed_questions: list[str] = []
    first_sentence_synthesized = threading.Event()

    async def transcribe(_settings, packets, *, stage="final"):
        transcript_calls.append((stage, len(packets)))
        return "Bạn hỏi về sức khỏe."

    async def synthesize(_settings, _text, *, client=None):
        if _text == "Nabi trả lời.":
            first_sentence_synthesized.set()
        return [b"\xf8\xff\xfe"]

    class FakeOllamaClient:
        def __init__(self, _settings):
            pass

        def stream(self, messages, **_kwargs):
            streamed_questions.extend(
                item["content"] for item in messages if item["role"] == "user"
            )
            yield "Nabi trả lời. "
            assert first_sentence_synthesized.wait(timeout=2)
            yield "Bạn nên nghỉ ngơi."

    monkeypatch.setattr(voice, "transcribe_audio", transcribe)
    monkeypatch.setattr(voice, "synthesize_audio", synthesize)
    monkeypatch.setattr(voice, "OllamaClient", FakeOllamaClient)
    caplog.set_level("INFO", logger="nanobio.iot.voice")

    headers = {"Authorization": f"Bearer {access}", "Protocol-Version": "3"}
    with client.websocket_connect("/api/v1/iot/ws", headers=headers) as websocket:
        websocket.receive_text()
        websocket.send_text(json.dumps({"type": "listen", "state": "start"}))
        for _ in range(30):
            websocket.send_bytes(b"\x00\x00\x00\x03abc")
        websocket.send_text(json.dumps({"type": "listen", "state": "stop"}))

        assert json.loads(websocket.receive_text())["type"] == "stt"
        assert json.loads(websocket.receive_text())["state"] == "start"
        first_sentence = json.loads(websocket.receive_text())
        websocket.receive_bytes()
        second_sentence = json.loads(websocket.receive_text())
        websocket.receive_bytes()
        assert json.loads(websocket.receive_text())["state"] == "stop"

    assert first_sentence["text"] == "Nabi trả lời."
    assert second_sentence["text"] == "Nabi trả lời. Bạn nên nghỉ ngơi."
    assert [stage for stage, _ in transcript_calls].count("partial") >= 2
    assert streamed_questions == ["Bạn hỏi về sức khỏe."]
    assert "voice partial transcript stable" in caplog.text
    assert "speculative_match=True" in caplog.text


def test_voice_discards_prepared_response_when_final_transcript_changes(runtime, monkeypatch):
    import asyncio

    from nanobio_backend.modules.iot import voice

    client, _, settings = runtime
    _, owner_headers = _signup(client, "0912345691")
    device_id = "a2111111111111111111111111111111"
    access, _, _ = _pair_device(client, owner_headers, device_id=device_id)
    client.app.state.settings = settings.model_copy(update={"ollama_enabled": True})
    streamed_questions: list[str] = []
    spoken_texts: list[str] = []

    async def transcribe(_settings, packets, *, stage="final"):
        if stage == "final":
            await asyncio.sleep(0.05)
        return "Câu hỏi tạm." if stage == "partial" else "Câu hỏi chính xác."

    async def synthesize(_settings, text, *, client=None):
        spoken_texts.append(text)
        return [b"\xf8\xff\xfe"]

    class FakeOllamaClient:
        def __init__(self, _settings):
            pass

        def stream(self, messages, **_kwargs):
            question = next(item["content"] for item in messages if item["role"] == "user")
            streamed_questions.append(question)
            yield "Trả lời tạm." if question == "Câu hỏi tạm." else "Trả lời chính xác."

    monkeypatch.setattr(voice, "transcribe_audio", transcribe)
    monkeypatch.setattr(voice, "synthesize_audio", synthesize)
    monkeypatch.setattr(voice, "OllamaClient", FakeOllamaClient)

    headers = {"Authorization": f"Bearer {access}", "Protocol-Version": "3"}
    with client.websocket_connect("/api/v1/iot/ws", headers=headers) as websocket:
        websocket.receive_text()
        websocket.send_text(json.dumps({"type": "listen", "state": "start"}))
        for _ in range(30):
            websocket.send_bytes(b"\x00\x00\x00\x03abc")
        websocket.send_text(json.dumps({"type": "listen", "state": "stop"}))

        assert json.loads(websocket.receive_text())["type"] == "stt"
        assert json.loads(websocket.receive_text())["state"] == "start"
        final_sentence = json.loads(websocket.receive_text())
        websocket.receive_bytes()
        assert json.loads(websocket.receive_text())["state"] == "stop"

    assert streamed_questions == ["Câu hỏi tạm.", "Câu hỏi chính xác."]
    assert spoken_texts == ["Trả lời tạm.", "Trả lời chính xác."]
    assert final_sentence["text"] == "Trả lời chính xác."


def test_voice_sends_tts_stop_if_later_sentence_synthesis_fails(runtime, monkeypatch):
    from nanobio_backend.modules.iot import voice

    client, _, settings = runtime
    _, owner_headers = _signup(client, "0912345692")
    device_id = "a3111111111111111111111111111111"
    access, _, _ = _pair_device(client, owner_headers, device_id=device_id)
    client.app.state.settings = settings.model_copy(update={"ollama_enabled": True})

    async def transcribe(_settings, _packets):
        return "Tôi có câu hỏi."

    async def synthesize(_settings, text, *, client=None):
        if text == "Câu sau.":
            raise voice.SpeechWorkerHTTPError(503)
        return [b"\xf8\xff\xfe"]

    class FakeOllamaClient:
        def __init__(self, _settings):
            pass

        def stream(self, _messages, **_kwargs):
            yield "Câu đầu. "
            yield "Câu sau."

    monkeypatch.setattr(voice, "transcribe_audio", transcribe)
    monkeypatch.setattr(voice, "synthesize_audio", synthesize)
    monkeypatch.setattr(voice, "OllamaClient", FakeOllamaClient)

    headers = {"Authorization": f"Bearer {access}", "Protocol-Version": "3"}
    with client.websocket_connect("/api/v1/iot/ws", headers=headers) as websocket:
        websocket.receive_text()
        websocket.send_text(json.dumps({"type": "listen", "state": "start"}))
        websocket.send_bytes(b"\x00\x00\x00\x03abc")
        websocket.send_text(json.dumps({"type": "listen", "state": "stop"}))

        assert json.loads(websocket.receive_text())["type"] == "stt"
        assert json.loads(websocket.receive_text())["state"] == "start"
        assert json.loads(websocket.receive_text())["text"] == "Câu đầu."
        websocket.receive_bytes()
        assert json.loads(websocket.receive_text())["state"] == "stop"
        assert json.loads(websocket.receive_text())["type"] == "alert"


def test_personal_context_honors_per_device_consent_unlock_and_owner(runtime):
    from nanobio_backend.modules.iot.view import build_personal_context

    client, factory, _ = runtime
    owner, owner_headers = _signup(client, "0912345684")
    other, _ = _signup(client, "0912345685")
    device_id = "ffffffffffffffffffffffffffffffff"
    _pair_device(client, owner_headers, device_id=device_id)
    client.put(
        f"/api/v1/iot/devices/{device_id}/consents",
        headers=owner_headers,
        json={
            "identity": True,
            "profile_goals": True,
            "sensitive_health": True,
            "recent_tracking": True,
        },
    )

    now = datetime.now(UTC)
    owner_id = UUID(owner["user"]["id"])
    other_id = UUID(other["user"]["id"])
    with factory() as db:
        owner_user = db.get(User, owner_id)
        other_user = db.get(User, other_id)
        assert owner_user is not None and other_user is not None
        owner_user.gender = "female"
        owner_user.birth_year = 1992
        db.add_all(
            [
                CloudSnapshot(
                    user_id=owner_id,
                    snapshot_type="mobile-v1",
                    revision=1,
                    updated_at=now,
                    payload={
                        "user": {},
                        "tables": {
                            "health_goals": [{"goal_name": "Đi bộ đều"}],
                            "health_conditions": [
                                {"condition_name": "Hồ sơ riêng của A", "severity_level": "low"}
                            ],
                            "health_tracking_logs": [{"log_date": "2026-11-02", "weight_kg": 62.0}],
                        },
                    },
                ),
                CloudSnapshot(
                    user_id=other_id,
                    snapshot_type="mobile-v1",
                    revision=1,
                    updated_at=now,
                    payload={
                        "user": {},
                        "tables": {
                            "health_conditions": [{"condition_name": "Không được rò của B"}]
                        },
                    },
                ),
            ]
        )
        db.add(
            IotDeviceSession(
                device_id=device_id,
                connection_id=uuid4().hex,
                connected_at=now,
                last_seen_at=now,
                lease_expires_at=now + timedelta(seconds=45),
                sensitive_unlocked_until=now + timedelta(minutes=5),
            )
        )
        db.commit()
        device = db.get(IotDevice, device_id)
        assert device is not None
        connection_id = db.get(IotDeviceSession, device_id).connection_id
        assert connection_id is not None
        context, limitations = build_personal_context(
            db,
            owner_id=device.owner_id,
            device_id=device_id,
            connection_id=connection_id,
            now=now,
        )
        assert "Hồ sơ riêng của A" in context
        assert "Không được rò của B" not in context
        assert "Đi bộ đều" in context
        assert limitations == []

        consent = db.get(IotDeviceConsent, device_id)
        assert consent is not None
        consent.sensitive_health = False
        db.commit()
        context_without_sensitive_consent, _ = build_personal_context(
            db,
            owner_id=device.owner_id,
            device_id=device_id,
            connection_id=connection_id,
            now=now,
        )
        assert "Hồ sơ riêng của A" not in context_without_sensitive_consent
