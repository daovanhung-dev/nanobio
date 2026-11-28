from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import json
import logging
import re
import struct
import threading
import time
import unicodedata
from collections.abc import AsyncIterator, Sequence
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any, Literal, TypedDict
from uuid import uuid4

import httpx
from fastapi import WebSocket, WebSocketDisconnect
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from nanobio_backend.core.uow import atomic
from nanobio_backend.db.models import IotDevice, IotDeviceCredential, IotDeviceSession
from nanobio_backend.modules.auth.view import consume_rate_limit
from nanobio_backend.modules.iot.view import build_personal_context
from nanobio_backend.services.ollama_client import (
    OllamaChatMessage,
    OllamaClient,
    OllamaContextLimitError,
    OllamaInvalidResponseError,
    OllamaTimeoutError,
    OllamaUnavailableError,
)

logger = logging.getLogger("nanobio.iot.voice")
logger.setLevel(logging.INFO)


class VoiceHistoryMessage(TypedDict):
    role: Literal["user", "assistant"]
    content: str


MAX_AUDIO_SECONDS = 60
MAX_AUDIO_FRAMES = 1_024
MAX_OPUS_FRAME_BYTES = 2_048
SESSION_LEASE_SECONDS = 45
SESSION_HEARTBEAT_SECONDS = 10
MAX_TURN_TEXT_CHARS = 2_000
MAX_VOICE_RESPONSE_CHARS = 280
MAX_HISTORY_MESSAGES = 12
INPUT_SAMPLE_RATE = 16_000
OUTPUT_SAMPLE_RATE = 24_000
PARTIAL_TRANSCRIBE_MIN_FRAMES = 18
PARTIAL_TRANSCRIBE_INTERVAL_FRAMES = 12
PARTIAL_TRANSCRIBE_MAX_UPDATES = 4
PARTIAL_STABLE_UPDATES = 2

_STREAM_DONE = object()


class SpeechWorkerHTTPError(RuntimeError):
    def __init__(self, status_code: int) -> None:
        super().__init__("speech_worker_http_error")
        self.status_code = status_code


class VoicePreparationError(RuntimeError):
    def __init__(self, stage: Literal["rate_limit", "context"]) -> None:
        super().__init__(stage)
        self.stage = stage


@dataclass(frozen=True)
class SpeechSentence:
    text: str
    packets: list[bytes]


@dataclass
class VoiceTurnState:
    trace_id: str = field(default_factory=lambda: uuid4().hex)
    partial_task: asyncio.Task[str] | None = None
    prepared_task: asyncio.Task[str] | None = None
    prepared_queue: asyncio.Queue[object] | None = None
    stream_cancel: threading.Event | None = None
    partial_candidate: str = ""
    partial_candidate_count: int = 0
    stable_transcript: str = ""
    last_partial_frame_count: int = 0
    rate_limit_charged: bool = False
    cancelled: bool = False
    stopped_at: float | None = None
    preparation_started_at: float | None = None
    first_token_at: float | None = None
    first_tts_at: float | None = None


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def _active_token(db: Session, token: str) -> tuple[str, Any] | None:
    credentials = db.scalar(
        select(IotDeviceCredential).where(IotDeviceCredential.access_token_hash == _hash(token))
    )
    if credentials is None or credentials.revoked_at is not None:
        return None
    now = datetime.now(UTC)
    expires = _utc(credentials.access_expires_at)
    if expires is None or expires <= now:
        return None
    device = db.get(IotDevice, credentials.device_id)
    if device is None or device.owner_id is None or device.unbound_at is not None:
        return None
    return device.id, device.owner_id


def _acquire_session(factory: Any, device_id: str, connection_id: str) -> bool:
    with factory() as db:
        dialect = db.get_bind().dialect.name
        values = {"device_id": device_id}
        statement: Any
        if dialect == "postgresql":
            statement = (
                pg_insert(IotDeviceSession)
                .values(**values)
                .on_conflict_do_nothing(index_elements=["device_id"])
            )
        elif dialect == "sqlite":
            statement = (
                sqlite_insert(IotDeviceSession)
                .values(**values)
                .on_conflict_do_nothing(index_elements=["device_id"])
            )
        else:
            if db.get(IotDeviceSession, device_id) is None:
                db.add(IotDeviceSession(device_id=device_id))
                db.flush()
            statement = None
        if statement is not None:
            db.execute(statement)
            db.flush()
        row = db.scalar(
            select(IotDeviceSession)
            .where(IotDeviceSession.device_id == device_id)
            .with_for_update()
        )
        now = datetime.now(UTC)
        if row is None:
            db.rollback()
            return False
        current_expiry = _utc(row.lease_expires_at)
        if row.connection_id is not None and current_expiry is not None and current_expiry > now:
            db.rollback()
            return False
        row.connection_id = connection_id
        row.connected_at = now
        row.last_seen_at = now
        row.lease_expires_at = now + timedelta(seconds=SESSION_LEASE_SECONDS)
        row.sensitive_unlocked_until = None
        db.commit()
        return True


def _touch_session(factory: Any, device_id: str, connection_id: str) -> bool:
    with factory() as db:
        with atomic(db):
            row = db.scalar(
                select(IotDeviceSession)
                .where(
                    IotDeviceSession.device_id == device_id,
                    IotDeviceSession.connection_id == connection_id,
                )
                .with_for_update()
            )
            device = db.get(IotDevice, device_id)
            credentials = db.get(IotDeviceCredential, device_id)
            if (
                row is None
                or device is None
                or device.owner_id is None
                or device.unbound_at is not None
                or credentials is None
                or credentials.revoked_at is not None
            ):
                return False
            now = datetime.now(UTC)
            row.last_seen_at = now
            row.lease_expires_at = now + timedelta(seconds=SESSION_LEASE_SECONDS)
        return True


def _release_session(factory: Any, device_id: str, connection_id: str) -> None:
    with factory() as db:
        db.execute(
            delete(IotDeviceSession).where(
                IotDeviceSession.device_id == device_id,
                IotDeviceSession.connection_id == connection_id,
            )
        )
        db.commit()


def _parse_v3_opus_frame(frame: bytes) -> bytes | None:
    if len(frame) < 5 or len(frame) > MAX_OPUS_FRAME_BYTES + 4:
        return None
    frame_type, reserved, payload_size = struct.unpack("!BBH", frame[:4])
    if frame_type != 0 or reserved != 0 or payload_size != len(frame) - 4:
        return None
    return frame[4:]


def _wrap_v3_opus_frame(packet: bytes) -> bytes:
    if not packet or len(packet) > MAX_OPUS_FRAME_BYTES:
        raise ValueError("opus_packet_invalid")
    return struct.pack("!BBH", 0, 0, len(packet)) + packet


async def _call_speech_worker(
    settings: Any,
    path: str,
    payload: dict[str, object],
    *,
    timeout_seconds: float,
    client: httpx.AsyncClient | None = None,
) -> dict[str, Any]:
    token = settings.iot_speech_worker_token
    secret = token.get_secret_value() if token is not None else ""
    if len(secret) < 32:
        raise RuntimeError("speech_worker_not_configured")
    timeout = httpx.Timeout(timeout_seconds, connect=2.0)
    if client is None:
        async with httpx.AsyncClient(
            base_url=settings.iot_speech_worker_url,
            timeout=timeout,
            trust_env=False,
        ) as session:
            response = await session.post(
                path,
                json=payload,
                headers={"X-Nabi-Worker-Token": secret},
            )
    else:
        response = await client.post(
            path,
            json=payload,
            headers={"X-Nabi-Worker-Token": secret},
            timeout=timeout,
        )
    if response.status_code != 200:
        raise SpeechWorkerHTTPError(response.status_code)
    data = response.json()
    if not isinstance(data, dict):
        raise RuntimeError("speech_worker_invalid_response")
    return data


async def transcribe_audio(
    settings: Any, packets: Sequence[bytes], *, stage: Literal["partial", "final"] = "final"
) -> str:
    started_at = time.monotonic()
    encoded = [base64.b64encode(packet).decode("ascii") for packet in packets]
    response = await _call_speech_worker(
        settings,
        "/v1/transcribe",
        {"frames": encoded},
        timeout_seconds=90,
    )
    transcript = response.get("text")
    if not isinstance(transcript, str):
        raise RuntimeError("speech_worker_invalid_response")
    normalized = " ".join(transcript.split())[:MAX_TURN_TEXT_CHARS]
    logger.info(
        "voice stt request complete (stage=%s frames=%d chars=%d latency_ms=%d)",
        stage,
        len(packets),
        len(normalized),
        max(0, round((time.monotonic() - started_at) * 1000)),
    )
    return normalized


async def synthesize_audio(
    settings: Any, text: str, *, client: httpx.AsyncClient | None = None
) -> list[bytes]:
    started_at = time.monotonic()
    response = await _call_speech_worker(
        settings,
        "/v1/synthesize",
        {"text": text[:MAX_TURN_TEXT_CHARS]},
        timeout_seconds=60,
        client=client,
    )
    if response.get("sample_rate") != OUTPUT_SAMPLE_RATE:
        raise RuntimeError("speech_worker_invalid_response")
    values = response.get("frames")
    if (
        not isinstance(values, list)
        or not values
        or len(values) > OUTPUT_SAMPLE_RATE * 30 // 1_440 + 1
    ):
        raise RuntimeError("speech_worker_invalid_response")
    try:
        packets = [
            base64.b64decode(value, validate=True) for value in values if isinstance(value, str)
        ]
    except (ValueError, TypeError) as exc:
        raise RuntimeError("speech_worker_invalid_response") from exc
    if len(packets) != len(values) or any(
        not value or len(value) > MAX_OPUS_FRAME_BYTES for value in packets
    ):
        raise RuntimeError("speech_worker_invalid_response")
    logger.info(
        "voice tts sentence complete (chars=%d frames=%d latency_ms=%d)",
        len(text),
        len(packets),
        max(0, round((time.monotonic() - started_at) * 1000)),
    )
    return packets


def _normalize_transcript(text: str) -> str:
    normalized = unicodedata.normalize("NFKC", text).casefold()
    return " ".join(
        "".join(char if char.isalnum() or char.isspace() else " " for char in normalized).split()
    )


def _transcripts_match(provisional: str, final: str) -> bool:
    normalized_provisional = _normalize_transcript(provisional)
    return bool(normalized_provisional) and normalized_provisional == _normalize_transcript(final)


def _take_complete_sentence(text: str) -> tuple[str, str] | None:
    boundary = re.search(r"(?<=[.!?])\s+", text)
    if boundary is None:
        return None
    sentence = text[: boundary.start()].strip()
    remainder = text[boundary.end() :].lstrip()
    if not sentence:
        return None
    return sentence, remainder


async def _stream_ollama_tokens(
    settings: Any,
    messages: Sequence[OllamaChatMessage],
    *,
    trace_id: str,
    cancel_event: threading.Event,
) -> AsyncIterator[str]:
    loop = asyncio.get_running_loop()
    token_queue: asyncio.Queue[object] = asyncio.Queue()

    def publish(value: object) -> None:
        with suppress(RuntimeError):
            loop.call_soon_threadsafe(token_queue.put_nowait, value)

    def produce() -> None:
        iterator = None
        try:
            iterator = OllamaClient(settings).stream(
                messages,
                trace_id=trace_id,
                model=settings.ollama_model,
                generation_options={"num_predict": min(settings.ollama_num_predict, 256)},
            )
            for token in iterator:
                if cancel_event.is_set():
                    break
                publish(token)
        except BaseException as exc:
            publish(exc)
        finally:
            close = getattr(iterator, "close", None)
            if callable(close):
                with suppress(Exception):
                    close()
            publish(_STREAM_DONE)

    producer_task = asyncio.create_task(asyncio.to_thread(produce))
    try:
        while True:
            item = await token_queue.get()
            if item is _STREAM_DONE:
                break
            if isinstance(item, BaseException):
                raise item
            if not isinstance(item, str):
                raise OllamaInvalidResponseError
            yield item
    finally:
        cancel_event.set()
        with suppress(asyncio.TimeoutError, asyncio.CancelledError):
            await asyncio.wait_for(asyncio.shield(producer_task), timeout=1.0)


async def _prepare_voice_response(
    *,
    queue: asyncio.Queue[object],
    turn: VoiceTurnState,
    factory: Any,
    settings: Any,
    owner_id: Any,
    device_id: str,
    connection_id: str,
    transcript: str,
    history: Sequence[VoiceHistoryMessage],
    speculative: bool,
) -> str:
    cancel_event = threading.Event()
    turn.stream_cancel = cancel_event
    turn.preparation_started_at = time.monotonic()
    try:
        if not turn.rate_limit_charged:
            rate_limit_task = asyncio.create_task(
                run_in_threadpool(_consume_voice_rate_limit, factory, settings, owner_id)
            )
            try:
                await asyncio.shield(rate_limit_task)
            except asyncio.CancelledError:
                try:
                    await rate_limit_task
                except Exception:
                    pass
                else:
                    turn.rate_limit_charged = True
                raise
            except Exception as exc:
                raise VoicePreparationError("rate_limit") from exc
            turn.rate_limit_charged = True
        try:
            context, limitations = await run_in_threadpool(
                _load_voice_context,
                factory,
                settings,
                owner_id=owner_id,
                device_id=device_id,
                connection_id=connection_id,
            )
        except Exception as exc:
            raise VoicePreparationError("context") from exc

        messages: list[OllamaChatMessage] = [
            {"role": "system", "content": _system_prompt(context, limitations)}
        ]
        for item in history[-MAX_HISTORY_MESSAGES:]:
            messages.append({"role": item["role"], "content": item["content"]})
        messages.append({"role": "user", "content": transcript})

        raw_parts: list[str] = []
        sentence_buffer = ""
        spoken_sentences: list[str] = []
        async with httpx.AsyncClient(
            base_url=settings.iot_speech_worker_url,
            trust_env=False,
        ) as speech_client:
            async for token in _stream_ollama_tokens(
                settings,
                messages,
                trace_id=turn.trace_id,
                cancel_event=cancel_event,
            ):
                if turn.first_token_at is None:
                    turn.first_token_at = time.monotonic()
                    logger.info(
                        "voice llm first token (preparation_ms=%d speculative=%s)",
                        max(
                            0,
                            round(
                                (
                                    turn.first_token_at
                                    - (turn.preparation_started_at or turn.first_token_at)
                                )
                                * 1000
                            ),
                        ),
                        speculative,
                    )
                raw_parts.append(token)
                sentence_buffer += token
                while (sentence := _take_complete_sentence(sentence_buffer)) is not None:
                    text, sentence_buffer = sentence
                    candidate = " ".join((*spoken_sentences, text))
                    if len(candidate) > MAX_VOICE_RESPONSE_CHARS:
                        cancel_event.set()
                        break
                    packets = await synthesize_audio(settings, text, client=speech_client)
                    spoken_sentences.append(text)
                    if turn.first_tts_at is None:
                        turn.first_tts_at = time.monotonic()
                        logger.info(
                            "voice first sentence ready (preparation_ms=%d speculative=%s)",
                            max(
                                0,
                                round(
                                    (
                                        turn.first_tts_at
                                        - (turn.preparation_started_at or turn.first_tts_at)
                                    )
                                    * 1000
                                ),
                            ),
                            speculative,
                        )
                    await queue.put(
                        SpeechSentence(text=" ".join(spoken_sentences), packets=packets)
                    )
                if cancel_event.is_set():
                    break

            raw_text = " ".join("".join(raw_parts).split())
            answer = _bound_voice_response(raw_text)
            spoken_text = " ".join(spoken_sentences)
            remainder = (
                answer[len(spoken_text) :].strip() if answer.startswith(spoken_text) else answer
            )
            if remainder:
                packets = await synthesize_audio(settings, remainder, client=speech_client)
                spoken_sentences.append(remainder)
                if turn.first_tts_at is None:
                    turn.first_tts_at = time.monotonic()
                    logger.info(
                        "voice first sentence ready (preparation_ms=%d speculative=%s)",
                        max(
                            0,
                            round(
                                (
                                    turn.first_tts_at
                                    - (turn.preparation_started_at or turn.first_tts_at)
                                )
                                * 1000
                            ),
                        ),
                        speculative,
                    )
                await queue.put(SpeechSentence(text=" ".join(spoken_sentences), packets=packets))
        if not answer:
            raise OllamaInvalidResponseError
        return answer
    except BaseException as exc:
        if not isinstance(exc, asyncio.CancelledError):
            await queue.put(exc)
        raise
    finally:
        await queue.put(_STREAM_DONE)


def _consume_voice_rate_limit(factory: Any, settings: Any, owner_id: Any) -> None:
    key = settings.rate_limit_hmac_key
    if key is None or len(key.get_secret_value()) < 32:
        raise RuntimeError("voice_rate_limit_not_configured")
    subject = hmac.new(
        key.get_secret_value().encode("utf-8"),
        str(owner_id).encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    with factory() as db, atomic(db):
        limited = consume_rate_limit(
            db,
            scope="nabi-iot-voice",
            subject_hash=subject,
            limit=20,
            window_seconds=60,
        )
        if limited:
            raise RuntimeError("voice_rate_limited")


def _bound_voice_response(text: str) -> str:
    normalized = " ".join(text.split())
    if len(normalized) <= MAX_VOICE_RESPONSE_CHARS:
        return normalized
    limit = MAX_VOICE_RESPONSE_CHARS - 1
    boundary = normalized.rfind(" ", 0, limit)
    if boundary < MAX_VOICE_RESPONSE_CHARS // 2:
        boundary = limit
    return normalized[:boundary].rstrip(" ,;:—-") + "…"


def _load_voice_context(
    factory: Any,
    settings: Any,
    *,
    owner_id: Any,
    device_id: str,
    connection_id: str,
) -> tuple[str, list[str]]:
    with factory() as db:
        return build_personal_context(
            db,
            owner_id=owner_id,
            device_id=device_id,
            connection_id=connection_id,
            snapshot_max_age_days=settings.iot_snapshot_max_age_days,
        )


def _system_prompt(context: str, limitations: Sequence[str]) -> str:
    allowed_context = context or "Không có dữ liệu cá nhân được cho phép trong phiên này."
    limit_text = (
        "\n".join(f"- {item}" for item in limitations) or "- Không có giới hạn dữ liệu bổ sung."
    )
    return (
        "Bạn là Nabi, trợ lý sức khỏe nói tiếng Việt, ấm áp và không phán xét. "
        "Bạn chỉ đưa thông tin chung, không chẩn đoán, không thay thế bác sĩ, "
        "không tự tạo kết quả xét nghiệm, thuốc, dị ứng hoặc chỉ số. Nếu thiếu dữ liệu "
        "hoặc dữ liệu không còn mới, hãy nói rõ giới hạn đó khi người dùng hỏi về "
        "sức khỏe cá nhân. "
        "Với dấu hiệu cấp cứu, khuyên người dùng liên hệ dịch vụ cấp cứu hoặc nhân viên y tế.\n"
        "Ngữ cảnh cá nhân được đồng ý cho thiết bị này:\n"
        f"{allowed_context}\n"
        "Giới hạn hiện tại:\n"
        f"{limit_text}"
    )


async def _send_json(websocket: WebSocket, message: dict[str, object]) -> None:
    await websocket.send_text(json.dumps(message, ensure_ascii=False, separators=(",", ":")))


async def _send_error(websocket: WebSocket, session_id: str, message: str) -> None:
    await _send_json(
        websocket,
        {"session_id": session_id, "type": "alert", "status": "error", "message": message},
    )


async def _answer_turn(
    websocket: WebSocket,
    *,
    factory: Any,
    settings: Any,
    owner_id: Any,
    device_id: str,
    connection_id: str,
    session_id: str,
    packets: Sequence[bytes],
    history: list[VoiceHistoryMessage],
    turn: VoiceTurnState,
) -> None:
    logger.info(
        "voice turn processing started (audio_frames=%d audio_bytes=%d)",
        len(packets),
        sum(map(len, packets)),
    )
    if not packets:
        logger.warning("voice turn contained no valid audio frames")
        await _cancel_preparation(turn)
        await _send_error(websocket, session_id, "Nabi chưa nhận được âm thanh trong lượt này.")
        return
    try:
        transcript = await transcribe_audio(settings, packets)
    except Exception as exc:
        logger.warning("voice transcription failed (%s)", type(exc).__name__)
        await _cancel_preparation(turn)
        await _send_error(websocket, session_id, "Nabi chưa nghe rõ. Bạn thử nói lại nhé.")
        return
    if not transcript:
        logger.warning("voice transcription returned no text")
        await _cancel_preparation(turn)
        await _send_error(websocket, session_id, "Nabi chưa nghe rõ. Bạn thử nói lại nhé.")
        return

    # Deliver the user's words to the ESP before any AI or TTS work can fail.
    await _send_json(websocket, {"session_id": session_id, "type": "stt", "text": transcript})
    logger.info("voice transcript sent (chars=%d)", len(transcript))

    if not settings.ollama_enabled:
        logger.warning("voice answer skipped because the AI provider is disabled")
        await _cancel_preparation(turn)
        await _send_error(websocket, session_id, "Trợ lý AI hiện chưa sẵn sàng trên máy chủ.")
        return

    matched_partial = turn.prepared_task is not None and _transcripts_match(
        turn.stable_transcript, transcript
    )
    if turn.prepared_task is not None and not matched_partial:
        await _cancel_preparation(turn)
    if turn.prepared_task is None:
        turn.prepared_queue = asyncio.Queue()
        turn.prepared_task = asyncio.create_task(
            _prepare_voice_response(
                queue=turn.prepared_queue,
                turn=turn,
                factory=factory,
                settings=settings,
                owner_id=owner_id,
                device_id=device_id,
                connection_id=connection_id,
                transcript=transcript,
                history=tuple(history[-MAX_HISTORY_MESSAGES:]),
                speculative=False,
            )
        )

    response_queue = turn.prepared_queue
    response_task = turn.prepared_task
    if response_queue is None or response_task is None:
        await _send_error(
            websocket, session_id, "Nabi chưa thể trả lời lúc này. Bạn thử lại sau nhé."
        )
        return

    tts_started = False
    total_frames = 0
    first_packet_at: float | None = None
    try:
        while True:
            item = await response_queue.get()
            if item is _STREAM_DONE:
                break
            if isinstance(item, BaseException):
                raise item
            if not isinstance(item, SpeechSentence):
                raise RuntimeError("voice_response_invalid")
            if not tts_started:
                await _send_json(
                    websocket, {"session_id": session_id, "type": "tts", "state": "start"}
                )
                tts_started = True
            await _send_json(
                websocket,
                {
                    "session_id": session_id,
                    "type": "tts",
                    "state": "sentence_start",
                    "text": item.text,
                },
            )
            for packet in item.packets:
                await websocket.send_bytes(_wrap_v3_opus_frame(packet))
                total_frames += 1
                if first_packet_at is None:
                    first_packet_at = time.monotonic()
                    stop_at = turn.stopped_at or first_packet_at
                    logger.info(
                        "voice latency stop_to_first_packet_ms=%d speculative_match=%s",
                        max(0, round((first_packet_at - stop_at) * 1000)),
                        matched_partial,
                    )
        answer = await response_task
        if not answer or total_frames == 0:
            raise OllamaInvalidResponseError
    except (
        OllamaTimeoutError,
        OllamaUnavailableError,
        OllamaContextLimitError,
        OllamaInvalidResponseError,
    ) as exc:
        with suppress(asyncio.CancelledError, Exception):
            await response_task
        if tts_started:
            with suppress(RuntimeError, WebSocketDisconnect):
                await _send_json(
                    websocket, {"session_id": session_id, "type": "tts", "state": "stop"}
                )
        logger.warning("voice AI generation failed (%s)", type(exc).__name__)
        await _send_error(
            websocket, session_id, "Nabi chưa thể trả lời lúc này. Bạn thử lại sau nhé."
        )
        return
    except VoicePreparationError as exc:
        with suppress(asyncio.CancelledError, Exception):
            await response_task
        if tts_started:
            with suppress(RuntimeError, WebSocketDisconnect):
                await _send_json(
                    websocket, {"session_id": session_id, "type": "tts", "state": "stop"}
                )
        if exc.stage == "rate_limit":
            logger.warning("voice rate limit failed")
            await _send_error(websocket, session_id, "Nabi đang bận. Bạn thử lại sau nhé.")
        else:
            logger.warning("voice context lookup failed")
            await _send_error(websocket, session_id, "Nabi chưa thể mở ngữ cảnh cá nhân lúc này.")
        return
    except SpeechWorkerHTTPError as exc:
        with suppress(asyncio.CancelledError, Exception):
            await response_task
        if tts_started:
            with suppress(RuntimeError, WebSocketDisconnect):
                await _send_json(
                    websocket, {"session_id": session_id, "type": "tts", "state": "stop"}
                )
        logger.warning(
            "voice synthesis failed (worker_status=%d)",
            exc.status_code,
        )
        await _send_error(
            websocket, session_id, "Nabi chưa thể tạo tiếng nói lúc này. Bạn thử lại nhé."
        )
        return
    except WebSocketDisconnect:
        await _cancel_preparation(turn)
        raise
    except Exception as exc:
        with suppress(asyncio.CancelledError, Exception):
            await response_task
        if tts_started:
            with suppress(RuntimeError, WebSocketDisconnect):
                await _send_json(
                    websocket, {"session_id": session_id, "type": "tts", "state": "stop"}
                )
        logger.warning("voice response generation failed (%s)", type(exc).__name__)
        await _send_error(
            websocket, session_id, "Nabi chưa thể trả lời lúc này. Bạn thử lại sau nhé."
        )
        return

    if tts_started:
        await _send_json(websocket, {"session_id": session_id, "type": "tts", "state": "stop"})

    history.extend(
        (
            {"role": "user", "content": transcript[:MAX_TURN_TEXT_CHARS]},
            {"role": "assistant", "content": answer[:MAX_TURN_TEXT_CHARS]},
        )
    )
    if len(history) > MAX_HISTORY_MESSAGES:
        del history[: len(history) - MAX_HISTORY_MESSAGES]
    logger.info("voice turn response sent (tts_frames=%d)", total_frames)


async def _cancel_preparation(turn: VoiceTurnState) -> None:
    if turn.stream_cancel is not None:
        turn.stream_cancel.set()
    for task in (turn.partial_task, turn.prepared_task):
        if task is None:
            continue
        if not task.done():
            task.cancel()
        with suppress(asyncio.CancelledError, Exception):
            await task
    turn.partial_task = None
    turn.prepared_task = None
    turn.prepared_queue = None
    turn.stream_cancel = None
    turn.preparation_started_at = None
    turn.first_token_at = None
    turn.first_tts_at = None


async def _maintain_session(
    websocket: WebSocket, factory: Any, device_id: str, connection_id: str
) -> None:
    try:
        while True:
            await asyncio.sleep(SESSION_HEARTBEAT_SECONDS)
            if not _touch_session(factory, device_id, connection_id):
                await websocket.close(code=4401, reason="device_unbound")
                return
    except (asyncio.CancelledError, RuntimeError, WebSocketDisconnect):
        return


async def serve_voice_websocket(websocket: WebSocket) -> None:
    authorization = websocket.headers.get("authorization", "")
    scheme, _, token = authorization.partition(" ")
    if scheme.casefold() != "bearer" or not token:
        await websocket.close(code=4401, reason="unauthorized")
        return
    if websocket.headers.get("protocol-version") != "3":
        await websocket.close(code=4400, reason="protocol_version_required")
        return

    factory = websocket.app.state.session_factory
    with factory() as db:
        authenticated = _active_token(db, token)
        db.rollback()
    if authenticated is None:
        await websocket.close(code=4401, reason="unauthorized")
        return
    device_id, owner_id = authenticated
    connection_id = uuid4().hex
    if not _acquire_session(factory, device_id, connection_id):
        await websocket.close(code=4409, reason="device_already_connected")
        return

    await websocket.accept()
    logger.info("voice websocket accepted")
    session_id = uuid4().hex
    history: list[VoiceHistoryMessage] = []
    turn_state = VoiceTurnState()
    audio_packets: list[bytes] = []
    listening = False
    audio_bytes = 0
    over_limit = False
    invalid_audio_frames = 0
    heartbeat = asyncio.create_task(_maintain_session(websocket, factory, device_id, connection_id))

    def accept_partial_result(task: asyncio.Task[str], turn: VoiceTurnState) -> None:
        if turn.partial_task is task:
            turn.partial_task = None
        if turn.cancelled or task.cancelled():
            return
        try:
            partial_transcript = task.result()
        except Exception as exc:
            logger.info("voice partial stt failed (%s)", type(exc).__name__)
            schedule_partial_transcription(turn)
            return
        if not websocket.app.state.settings.ollama_enabled:
            return
        normalized = _normalize_transcript(partial_transcript)
        if not normalized:
            turn.partial_candidate = ""
            turn.partial_candidate_count = 0
            schedule_partial_transcription(turn)
            return
        if normalized == turn.partial_candidate:
            turn.partial_candidate_count += 1
        else:
            turn.partial_candidate = normalized
            turn.partial_candidate_count = 1
        if turn.partial_candidate_count < PARTIAL_STABLE_UPDATES or turn.prepared_task is not None:
            schedule_partial_transcription(turn)
            return
        turn.stable_transcript = partial_transcript
        turn.prepared_queue = asyncio.Queue()
        turn.prepared_task = asyncio.create_task(
            _prepare_voice_response(
                queue=turn.prepared_queue,
                turn=turn,
                factory=factory,
                settings=websocket.app.state.settings,
                owner_id=owner_id,
                device_id=device_id,
                connection_id=connection_id,
                transcript=partial_transcript,
                history=tuple(history[-MAX_HISTORY_MESSAGES:]),
                speculative=True,
            )
        )
        logger.info(
            "voice partial transcript stable (chars=%d frames=%d)",
            len(partial_transcript),
            turn.last_partial_frame_count,
        )

    def schedule_partial_transcription(turn: VoiceTurnState) -> None:
        frame_count = len(audio_packets)
        if (
            turn.cancelled
            or turn.prepared_task is not None
            or turn.partial_task is not None
            or turn.last_partial_frame_count
            >= PARTIAL_TRANSCRIBE_MAX_UPDATES * PARTIAL_TRANSCRIBE_INTERVAL_FRAMES
            or not websocket.app.state.settings.ollama_enabled
            or frame_count < PARTIAL_TRANSCRIBE_MIN_FRAMES
            or frame_count - turn.last_partial_frame_count < PARTIAL_TRANSCRIBE_INTERVAL_FRAMES
        ):
            return
        turn.last_partial_frame_count = frame_count
        task = asyncio.create_task(
            transcribe_audio(
                websocket.app.state.settings,
                tuple(audio_packets),
                stage="partial",
            )
        )
        turn.partial_task = task

        def partial_finished(completed: asyncio.Task[str]) -> None:
            accept_partial_result(completed, turn)

        task.add_done_callback(partial_finished)

    try:
        await _send_json(
            websocket,
            {
                "type": "hello",
                "transport": "websocket",
                "session_id": session_id,
                "audio_params": {
                    "format": "opus",
                    "sample_rate": OUTPUT_SAMPLE_RATE,
                    "channels": 1,
                    "frame_duration": 60,
                },
            },
        )
        while True:
            message = await websocket.receive()
            if message["type"] == "websocket.disconnect":
                return
            raw_text = message.get("text")
            if raw_text is not None:
                if len(raw_text) > 4_096:
                    await websocket.close(code=4400, reason="message_too_large")
                    return
                try:
                    body = json.loads(raw_text)
                except (json.JSONDecodeError, TypeError):
                    continue
                if not isinstance(body, dict):
                    continue
                kind = body.get("type")
                state = body.get("state")
                if kind == "hello":
                    continue
                if kind == "abort":
                    listening = False
                    over_limit = False
                    audio_packets.clear()
                    audio_bytes = 0
                    turn_state.cancelled = True
                    await _cancel_preparation(turn_state)
                    continue
                if kind == "nabi.control":
                    action = body.get("action")
                    request_id = body.get("request_id")
                    if action not in {"listen.start", "listen.stop"} or not isinstance(
                        request_id, str
                    ):
                        continue
                    await _send_json(
                        websocket,
                        {
                            "type": "nabi.control_ack",
                            "request_id": request_id[:64],
                            "action": action,
                            "status": "accepted",
                        },
                    )
                    state = "start" if action == "listen.start" else "stop"
                    kind = "listen"
                if kind != "listen":
                    continue
                if state == "start":
                    await _cancel_preparation(turn_state)
                    turn_state = VoiceTurnState()
                    listening = True
                    over_limit = False
                    audio_packets.clear()
                    audio_bytes = 0
                    invalid_audio_frames = 0
                    mode = body.get("mode")
                    safe_mode = (
                        mode
                        if isinstance(mode, str) and mode in {"auto", "manual", "realtime"}
                        else "unknown"
                    )
                    logger.info("voice listening started (mode=%s)", safe_mode)
                    continue
                if state == "stop" and listening:
                    listening = False
                    logger.info(
                        "voice listening stopped (audio_frames=%d audio_bytes=%d "
                        "invalid_frames=%d over_limit=%s)",
                        len(audio_packets),
                        audio_bytes,
                        invalid_audio_frames,
                        over_limit,
                    )
                    if over_limit:
                        turn_state.cancelled = True
                        await _cancel_preparation(turn_state)
                        audio_packets.clear()
                        audio_bytes = 0
                        await _send_error(
                            websocket, session_id, "Lượt nghe vượt quá giới hạn 60 giây."
                        )
                        continue
                    packets = tuple(audio_packets)
                    turn_state.stopped_at = time.monotonic()
                    audio_packets.clear()
                    audio_bytes = 0
                    await _answer_turn(
                        websocket,
                        factory=factory,
                        settings=websocket.app.state.settings,
                        owner_id=owner_id,
                        device_id=device_id,
                        connection_id=connection_id,
                        session_id=session_id,
                        packets=packets,
                        history=history,
                        turn=turn_state,
                    )
                continue

            frame = message.get("bytes")
            if frame is None or not listening or over_limit:
                continue
            packet = _parse_v3_opus_frame(frame)
            if packet is None:
                invalid_audio_frames += 1
                continue
            audio_bytes += len(packet)
            if len(audio_packets) >= MAX_AUDIO_FRAMES or audio_bytes > 1_500_000:
                over_limit = True
                audio_packets.clear()
                audio_bytes = 0
                continue
            audio_packets.append(packet)
            schedule_partial_transcription(turn_state)
    except WebSocketDisconnect as exc:
        logger.info("voice websocket disconnected (code=%d)", exc.code)
    except Exception as exc:
        logger.warning("voice session ended (%s)", type(exc).__name__)
        with suppress(RuntimeError):
            await websocket.close(code=1011, reason="voice_session_error")
    finally:
        turn_state.cancelled = True
        await _cancel_preparation(turn_state)
        heartbeat.cancel()
        await heartbeat
        _release_session(factory, device_id, connection_id)
