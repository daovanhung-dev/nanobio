"""Guard AP+STA startup against callback re-entry while WifiManager is locked."""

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


class ApstaStartupLockingTests(unittest.TestCase):
    def test_scan_event_is_notified_after_station_start_releases_manager_mutex(self):
        source = (WIFI_CONNECT / "wifi_manager.cc").read_text(encoding="utf-8")
        start_station = definition(source, "void WifiManager::StartStation(bool keep_config_ap)")

        station_start = start_station.index("station_->Start(keep_config_ap_active);")
        mark_active = start_station.index("station_active_ = true;", station_start)
        unlock = start_station.index("lock.unlock();", mark_active)
        notify_scan = start_station.index("NotifyEvent(WifiEvent::Scanning);", unlock)

        self.assertLess(station_start, mark_active)
        self.assertLess(mark_active, unlock)
        self.assertLess(unlock, notify_scan)

    def test_apsta_start_does_not_call_manager_callback_synchronously(self):
        station_source = (WIFI_CONNECT / "wifi_station.cc").read_text(encoding="utf-8")
        start = definition(station_source, "void WifiStation::Start(bool keep_config_ap)")
        apsta_branch = start[start.index("if (keep_config_ap)") :]

        self.assertIn("StartScan();", apsta_branch)
        self.assertNotIn("on_scan_begin_();", apsta_branch)

    def test_apsta_sta_start_event_does_not_start_a_second_scan(self):
        station_source = (WIFI_CONNECT / "wifi_station.cc").read_text(encoding="utf-8")
        handler = definition(station_source, "void WifiStation::WifiEventHandler(")
        guard = handler.index("station_started_with_config_ap_.load()")
        start_scan = handler.index("this_->StartScan();", guard)
        self.assertLess(guard, start_scan)


if __name__ == "__main__":
    unittest.main()
