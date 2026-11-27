"""Guard the client/server auto-listen end-of-turn contract."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
APPLICATION = ROOT / "main/application.cc"


def definition(source: str, signature: str) -> str:
    start = source.index(signature)
    brace = source.index("{", start)
    depth = 1
    end = brace + 1
    while depth:
        depth += (source[end] == "{") - (source[end] == "}")
        end += 1
    return source[start:end]


class AutoListenVadStopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = APPLICATION.read_text(encoding="utf-8")

    def test_vad_callback_posts_distinct_speech_and_silence_events(self):
        callback = definition(self.source, "callbacks.on_vad_change =")

        self.assertIn("speaking ? MAIN_EVENT_VAD_SPEECH : MAIN_EVENT_VAD_SILENCE", callback)
        self.assertIn("vad_voice_active_.store(speaking)", callback)

    def test_auto_stop_waits_for_speech_then_stable_silence(self):
        run = definition(self.source, "void Application::Run()")

        self.assertIn("MAIN_EVENT_VAD_SPEECH | MAIN_EVENT_VAD_SILENCE", run)
        self.assertIn("listening_mode_ == kListeningModeAutoStop && auto_listening_speech_seen_", run)
        self.assertIn("kAutoListenSilenceTimeoutUs", run)
        self.assertIn("!vad_voice_active_.load()", run)
        self.assertIn("StopListening();", run)

    def test_auto_listen_without_vad_speech_is_bounded(self):
        run = definition(self.source, "void Application::Run()")

        self.assertIn("kAutoListenNoSpeechTimeoutUs", run)
        self.assertIn("!auto_listening_speech_seen_", run)


if __name__ == "__main__":
    unittest.main()
