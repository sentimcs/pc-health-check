import json
import platform

import pytest

import checks
from checks import NO_ISSUES_MESSAGE, HealthChecker, build_html_report, build_text_report


def sample_data(**overrides):
    data = {
        "system_info": {
            "timestamp": "2026-01-01 12:00:00", "system": "Linux", "node_name": "box",
            "release": "6.0", "version": "#1", "machine": "x86_64", "processor": "x86_64",
            "python_version": "3.12.0", "boot_time": "2026-01-01 08:00:00", "uptime": "4h 0m",
        },
        "cpu_info": {"physical_cores": 4, "total_cores": 8, "cpu_usage_percent": 10.0,
                     "frequency_mhz": 3000, "load_average": [0.5, 0.4, 0.3]},
        "memory_info": {"total_gb": 16.0, "available_gb": 10.0, "used_gb": 6.0, "percent": 37.5,
                        "swap_total_gb": 2.0, "swap_used_gb": 0.1, "swap_percent": 5.0},
        "disk_info": [{"device": "/dev/sda1", "mountpoint": "/", "fstype": "ext4",
                       "total_gb": 100.0, "used_gb": 50.0, "free_gb": 50.0, "percent": 50.0}],
        "battery_info": {"present": False},
        "top_processes": [{"pid": 1, "name": "init", "memory_mb": 12.5}],
    }
    for key, value in overrides.items():
        data[key] = value
    return data


def test_healthy_system_has_no_issues():
    assert HealthChecker().get_recommendations(sample_data()) == [NO_ISSUES_MESSAGE]


def test_high_usage_generates_recommendations():
    data = sample_data()
    data["cpu_info"]["cpu_usage_percent"] = 95.0
    data["memory_info"]["percent"] = 91.0
    data["memory_info"]["swap_percent"] = 85.0
    data["disk_info"][0]["percent"] = 97.0
    data["battery_info"] = {"present": True, "percent": 10, "plugged_in": False, "time_left": "0h 20m"}
    data["windows_update"] = {"supported": True, "pending_updates": 3}
    data["event_logs"] = {"supported": True, "events": [{"event_id": 41}]}
    text = " ".join(HealthChecker().get_recommendations(data))
    for needle in ("CPU", "memory", "Swap", "/dev/sda1", "Battery", "3 Windows update", "1 critical"):
        assert needle in text


def test_custom_thresholds():
    data = sample_data()
    data["cpu_info"]["cpu_usage_percent"] = 50.0
    recs = HealthChecker(thresholds={"cpu": 40}).get_recommendations(data)
    assert "CPU" in recs[0]


def test_reports_render_and_escape_html():
    data = sample_data(recommendations=["<script>alert(1)</script>"])
    data["system_info"]["node_name"] = "a&b"
    html = build_html_report(data)
    assert "<script>alert" not in html
    assert "&lt;script&gt;" in html and "a&amp;b" in html
    text = build_text_report(data)
    assert "PC HEALTH CHECK REPORT" in text and "/dev/sda1" in text


def test_reports_handle_windows_sections():
    data = sample_data(recommendations=[NO_ISSUES_MESSAGE])
    data["gpu_info"] = {"supported": True, "gpus": [{"name": "GPU X", "driver_version": "1.0", "memory_mb": 4096}]}
    data["windows_update"] = {"supported": True, "pending_updates": None, "last_installed_update": None,
                              "notes": ["note"]}
    data["event_logs"] = {"supported": True, "events": []}
    for report in (build_text_report(data), build_html_report(data)):
        assert "GPU X" in report and "unable to determine" in report


def test_run_check_on_this_machine():
    data = HealthChecker(include_windows_checks=False).run_check()
    assert data["cpu_info"]["total_cores"] >= 1
    assert data["memory_info"]["total_gb"] > 0
    assert isinstance(data["issues_found"], bool)
    assert "gpu_info" not in data
    json.dumps(data)  # must be serialisable
    build_text_report(data)
    build_html_report(data)


@pytest.mark.skipif(platform.system() == "Windows", reason="non-Windows behaviour")
def test_windows_checks_report_unsupported_elsewhere():
    checker = HealthChecker()
    for result in (checker.get_gpu_info(), checker.get_windows_update_info(),
                   checker.get_recent_critical_errors()):
        assert result["supported"] is False and result["message"]


def test_powershell_date_parsing():
    assert checks._ps_date("2026-01-01") == "2026-01-01"
    assert checks._ps_date(None) == ""
    assert checks._ps_date("/Date(0)/").startswith("19")


def test_format_duration():
    assert checks._format_duration(59) == "0m"
    assert checks._format_duration(3 * 3600 + 120) == "3h 2m"
    assert checks._format_duration(2 * 86400 + 60) == "2d 0h 1m"
