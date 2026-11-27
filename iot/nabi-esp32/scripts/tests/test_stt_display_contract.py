"""Keep recognized user speech visible without copying it to serial logs."""

import unittest
from pathlib import Path


APPLICATION = Path(__file__).resolve().parents[2] / "main/application.cc"


class SttDisplayContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = APPLICATION.read_text(encoding="utf-8")
        start = cls.source.index('strcmp(type->valuestring, "stt") == 0')
        end = cls.source.index('strcmp(type->valuestring, "llm") == 0', start)
        cls.handler = cls.source[start:end]

    def test_stt_handler_displays_the_user_message(self):
        self.assertIn('display->SetChatMessage("user", message.c_str())', self.handler)

    def test_stt_handler_does_not_log_transcript_content(self):
        self.assertNotIn('ESP_LOGI(TAG, ">> %s"', self.handler)


if __name__ == "__main__":
    unittest.main()
