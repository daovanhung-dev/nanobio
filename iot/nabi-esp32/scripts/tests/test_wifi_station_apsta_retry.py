"""Keep cloud setup AP+STA joins from using only immediate retries."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
WIFI_CONNECT = ROOT / "third_party/esp-wifi-connect"


def definition(source: str, signature: str) -> str:
    start = source.index(signature)
    brace = source.index("{", start)
    depth = 1
    end = brace + 1
    while depth:
        depth += (source[end] == "{") - (source[end] == "}")
        end += 1
    return source[start:end]


class ApstaWifiRetryTests(unittest.TestCase):
    def setUp(self):
        self.source = (WIFI_CONNECT / "wifi_station.cc").read_text(encoding="utf-8")

    def test_apsta_join_uses_one_delayed_retry_before_scan_backoff(self):
        handler = definition(self.source, "void WifiStation::WifiEventHandler(")
        disconnect_branch = handler[
            handler.index("} else if (event_id == WIFI_EVENT_STA_DISCONNECTED)") :
        ]

        self.assertIn("APSTA_RETRY_DELAY_US = 3 * 1000 * 1000", self.source)
        self.assertIn("APSTA_RETRY_COUNT = 1", self.source)
        self.assertIn("station_started_with_config_ap_.load()", disconnect_branch)
        self.assertIn("apsta_retry_pending_.load()", disconnect_branch)
        self.assertIn("esp_timer_start_once(this_->apsta_retry_timer_", disconnect_branch)
        self.assertLess(
            disconnect_branch.index("esp_timer_start_once(this_->apsta_retry_timer_"),
            disconnect_branch.index("if (this_->reconnect_count_ < MAX_RECONNECT_COUNT)"),
        )

    def test_apsta_station_limits_immediate_driver_retries(self):
        start_connect = definition(self.source, "void WifiStation::StartConnect()")

        self.assertIn("if (station_started_with_config_ap_.load())", start_connect)
        self.assertIn("wifi_config.sta.failure_retry_cnt = 1", start_connect)

    def test_retry_timer_is_cancelled_when_station_stops(self):
        stop = definition(self.source, "void WifiStation::Stop(bool keep_config_ap)")

        self.assertIn("esp_timer_stop(apsta_retry_timer_)", stop)
        self.assertIn("esp_timer_delete(apsta_retry_timer_)", stop)
        self.assertIn("apsta_retry_pending_.store(false)", stop)


if __name__ == "__main__":
    unittest.main()
