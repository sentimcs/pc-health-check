"""Core health checks shared by the CLI, the Tkinter UI and the Streamlit app."""

import html
import json
import platform
import subprocess
import time
from datetime import datetime

import psutil

GB = 1024 ** 3
MB = 1024 ** 2

# Thresholds (percent) above which a recommendation is generated.
DEFAULT_THRESHOLDS = {
    "cpu": 80,
    "memory": 80,
    "swap": 80,
    "disk": 90,
}

# Filesystems that are always full or not real disks; listing them is noise.
_IGNORED_FSTYPES = {"squashfs", "tmpfs", "devtmpfs", "overlay", "iso9660", "udf"}

_DATE_FMT = "%Y-%m-%d %H:%M:%S"

NO_ISSUES_MESSAGE = "No major issues detected based on the current metrics."


def _is_windows():
    return platform.system() == "Windows"


def _format_duration(seconds):
    seconds = int(seconds)
    days, rem = divmod(seconds, 86400)
    hours, rem = divmod(rem, 3600)
    minutes = rem // 60
    parts = []
    if days:
        parts.append(f"{days}d")
    if days or hours:
        parts.append(f"{hours}h")
    parts.append(f"{minutes}m")
    return " ".join(parts)


def _run_powershell(script, timeout):
    """Run a PowerShell snippet and return its stdout, or raise RuntimeError."""
    kwargs = {}
    if hasattr(subprocess, "CREATE_NO_WINDOW"):
        # Don't flash a console window when called from a GUI on Windows.
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command",
             "[Console]::OutputEncoding = [Text.Encoding]::UTF8; " + script],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            **kwargs,
        )
    except FileNotFoundError:
        raise RuntimeError("PowerShell was not found on this system.")
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"PowerShell query timed out after {timeout}s.")
    if result.returncode != 0:
        err = (result.stderr or "").strip().splitlines()
        raise RuntimeError(err[0] if err else f"PowerShell exited with code {result.returncode}.")
    return result.stdout.strip()


def _ps_json(script, timeout):
    """Run PowerShell that emits JSON and always return a list of dicts."""
    out = _run_powershell(script, timeout)
    if not out:
        return []
    data = json.loads(out)
    # ConvertTo-Json returns an object for one item and an array for many.
    return [data] if isinstance(data, dict) else list(data)


def _ps_date(value):
    """Convert PowerShell JSON dates ("/Date(1700000000000)/" or a dict) to text."""
    if isinstance(value, dict):
        value = value.get("DateTime") or value.get("value")
    if isinstance(value, str) and value.startswith("/Date(") and value.endswith(")/"):
        try:
            millis = int(value[6:-2].split("+")[0].split("-")[0])
            return datetime.fromtimestamp(millis / 1000).strftime(_DATE_FMT)
        except ValueError:
            pass
    return "" if value is None else str(value)


class HealthChecker:
    def __init__(self, thresholds=None, include_windows_checks=True):
        self.thresholds = dict(DEFAULT_THRESHOLDS)
        if thresholds:
            self.thresholds.update(thresholds)
        self.include_windows_checks = include_windows_checks

    # ---------- Cross-platform checks ----------

    def get_system_info(self):
        boot = psutil.boot_time()
        return {
            "timestamp": datetime.now().strftime(_DATE_FMT),
            "system": platform.system(),
            "node_name": platform.node(),
            "release": platform.release(),
            "version": platform.version(),
            "machine": platform.machine(),
            "processor": platform.processor() or platform.machine(),
            "python_version": platform.python_version(),
            "boot_time": datetime.fromtimestamp(boot).strftime(_DATE_FMT),
            "uptime": _format_duration(time.time() - boot),
        }

    def get_cpu_info(self, interval=0.5):
        info = {
            "physical_cores": psutil.cpu_count(logical=False),
            "total_cores": psutil.cpu_count(logical=True),
            "cpu_usage_percent": psutil.cpu_percent(interval=interval),
            "frequency_mhz": None,
            "load_average": None,
        }
        try:
            freq = psutil.cpu_freq()
            if freq and freq.current:
                info["frequency_mhz"] = round(freq.current)
        except (OSError, NotImplementedError, AttributeError):
            pass
        if hasattr(psutil, "getloadavg") and not _is_windows():
            try:
                info["load_average"] = [round(x, 2) for x in psutil.getloadavg()]
            except OSError:
                pass
        return info

    def get_memory_info(self):
        vm = psutil.virtual_memory()
        swap = psutil.swap_memory()
        return {
            "total_gb": round(vm.total / GB, 2),
            "available_gb": round(vm.available / GB, 2),
            "used_gb": round(vm.used / GB, 2),
            "percent": vm.percent,
            "swap_total_gb": round(swap.total / GB, 2),
            "swap_used_gb": round(swap.used / GB, 2),
            "swap_percent": swap.percent,
        }

    def get_disk_info(self):
        partitions_info = []
        seen = set()
        for partition in psutil.disk_partitions(all=False):
            if partition.fstype.lower() in _IGNORED_FSTYPES:
                continue
            if partition.device.startswith("/dev/loop"):
                continue
            # Empty CD/card-reader drives on Windows have no filesystem.
            if _is_windows() and ("cdrom" in partition.opts or not partition.fstype):
                continue
            try:
                usage = psutil.disk_usage(partition.mountpoint)
            except (PermissionError, OSError):
                continue
            # The same device can be mounted several times (bind mounts).
            key = (partition.device, usage.total)
            if key in seen:
                continue
            seen.add(key)
            partitions_info.append(
                {
                    "device": partition.device,
                    "mountpoint": partition.mountpoint,
                    "fstype": partition.fstype,
                    "total_gb": round(usage.total / GB, 2),
                    "used_gb": round(usage.used / GB, 2),
                    "free_gb": round(usage.free / GB, 2),
                    "percent": usage.percent,
                }
            )
        return partitions_info

    def get_battery_info(self):
        try:
            battery = psutil.sensors_battery()
        except (AttributeError, NotImplementedError, OSError):
            battery = None
        if battery is None:
            return {"present": False}
        secs = battery.secsleft
        if battery.power_plugged or secs in (psutil.POWER_TIME_UNLIMITED, psutil.POWER_TIME_UNKNOWN):
            time_left = None
        else:
            time_left = _format_duration(secs)
        return {
            "present": True,
            "percent": round(battery.percent, 1),
            "plugged_in": bool(battery.power_plugged),
            "time_left": time_left,
        }

    def get_top_processes(self, limit=5):
        """Top processes by memory use (memory is stable; CPU needs two samples)."""
        procs = []
        for p in psutil.process_iter(["pid", "name", "memory_info"]):
            try:
                mem = p.info["memory_info"]
                if mem is None:
                    continue
                procs.append(
                    {
                        "pid": p.info["pid"],
                        "name": p.info["name"] or "?",
                        "memory_mb": round(mem.rss / MB, 1),
                    }
                )
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue
        procs.sort(key=lambda x: x["memory_mb"], reverse=True)
        return procs[:limit]

    # ---------- Windows-only checks ----------

    def get_gpu_info(self):
        if not _is_windows():
            return {
                "supported": False,
                "message": "GPU details are only available on Windows.",
            }
        try:
            data = _ps_json(
                "Get-CimInstance Win32_VideoController | "
                "Select-Object Name, DriverVersion, AdapterRAM | ConvertTo-Json",
                timeout=30,
            )
        except Exception as e:  # noqa: BLE001 - report any failure to the user
            return {"supported": False, "message": f"Error while querying GPU info: {e}"}

        gpus = []
        for gpu in data:
            mem_bytes = gpu.get("AdapterRAM") or 0
            gpus.append(
                {
                    "name": gpu.get("Name"),
                    "driver_version": gpu.get("DriverVersion"),
                    # AdapterRAM is a 32-bit field, so it caps at 4 GB.
                    "memory_mb": int(mem_bytes / MB) if mem_bytes > 0 else None,
                }
            )
        return {"supported": True, "gpus": gpus}

    def get_windows_update_info(self):
        if not _is_windows():
            return {
                "supported": False,
                "message": "Windows Update info is only available on Windows.",
            }

        pending_updates = None
        last_update = None
        notes = []

        try:
            out = _run_powershell(
                "(New-Object -ComObject Microsoft.Update.Session)"
                ".CreateUpdateSearcher()"
                ".Search('IsInstalled=0 and IsHidden=0').Updates.Count",
                timeout=90,
            )
            try:
                pending_updates = int(out) if out else 0
            except ValueError:
                notes.append(f"Unable to parse pending updates count: {out}")
        except Exception as e:  # noqa: BLE001
            notes.append(f"Could not query pending updates: {e}")

        try:
            hotfixes = _ps_json(
                "Get-HotFix | Where-Object { $_.InstalledOn } | "
                "Sort-Object InstalledOn -Descending | Select-Object -First 1 "
                "HotFixID, Description, "
                "@{n='InstalledOn';e={$_.InstalledOn.ToString('yyyy-MM-dd')}} | "
                "ConvertTo-Json",
                timeout=60,
            )
            if hotfixes:
                hotfix = hotfixes[0]
                last_update = {
                    "id": hotfix.get("HotFixID"),
                    "description": hotfix.get("Description"),
                    "installed_on": _ps_date(hotfix.get("InstalledOn")),
                }
            else:
                notes.append("No hotfix info returned from Get-HotFix.")
        except Exception as e:  # noqa: BLE001
            notes.append(f"Could not query installed updates: {e}")

        return {
            "supported": True,
            "pending_updates": pending_updates,
            "last_installed_update": last_update,
            "notes": notes,
        }

    def get_recent_critical_errors(self, days=1, max_events=20):
        if not _is_windows():
            return {
                "supported": False,
                "message": "Event log scanning is only available on Windows.",
            }

        days = int(days)
        max_events = int(max_events)
        script = (
            f"$start = (Get-Date).AddDays(-{days}); "
            "$filter = @{LogName='System'; Level=@(1,2); StartTime=$start}; "
            # "No events found" is an error in Get-WinEvent; treat only that as
            # an empty result so real failures (e.g. access denied) are reported.
            f"try {{ $events = Get-WinEvent -FilterHashtable $filter -MaxEvents {max_events} -ErrorAction Stop }} "
            "catch { if ($_.FullyQualifiedErrorId -like 'NoMatchingEventsFound*') { $events = @() } "
            "else { [Console]::Error.WriteLine($_.Exception.Message); exit 1 } }; "
            "$events | Select-Object "
            "@{n='TimeCreated';e={$_.TimeCreated.ToString('yyyy-MM-dd HH:mm:ss')}}, "
            "Id, LevelDisplayName, ProviderName, Message | "
            "ConvertTo-Json -Depth 3"
        )
        try:
            data = _ps_json(script, timeout=60)
        except Exception as e:  # noqa: BLE001
            return {"supported": False, "message": f"Error while querying Event Logs: {e}"}

        events = []
        for ev in data:
            message = (ev.get("Message") or "").strip()
            # Keep only the first line: full event messages can be very long.
            first_line = message.splitlines()[0] if message else ""
            events.append(
                {
                    "time_created": _ps_date(ev.get("TimeCreated")),
                    "event_id": ev.get("Id"),
                    "level": ev.get("LevelDisplayName"),
                    "source": ev.get("ProviderName"),
                    "message": first_line,
                }
            )
        return {"supported": True, "days": days, "events": events}

    # ---------- Recommendations ----------

    def get_recommendations(self, data):
        t = self.thresholds
        recs = []

        cpu = data["cpu_info"]["cpu_usage_percent"]
        if cpu > t["cpu"]:
            recs.append(
                f"High CPU usage detected ({cpu}%). Consider closing heavy applications "
                "or checking for background processes."
            )

        mem = data["memory_info"]
        if mem["percent"] > t["memory"]:
            recs.append(
                f"High memory usage detected ({mem['percent']}%). Consider closing unused "
                "apps or upgrading RAM if this is frequent."
            )
        if mem.get("swap_total_gb") and mem.get("swap_percent", 0) > t["swap"]:
            recs.append(
                f"Swap/page file usage is high ({mem['swap_percent']}%). The system may be "
                "short on RAM, which slows everything down."
            )

        for p in data["disk_info"]:
            if p["percent"] > t["disk"]:
                recs.append(
                    f"Disk usage on {p['device']} ({p['mountpoint']}) is {p['percent']}% "
                    f"({p['free_gb']} GB free). Consider cleaning up files or extending the volume."
                )

        battery = data.get("battery_info") or {}
        if battery.get("present") and not battery.get("plugged_in") and battery.get("percent", 100) < 20:
            recs.append(f"Battery is low ({battery['percent']}%). Plug in the charger.")

        wu = data.get("windows_update") or {}
        if wu.get("supported") and wu.get("pending_updates"):
            recs.append(
                f"{wu['pending_updates']} Windows update(s) are pending. Install them to stay secure."
            )

        ev = data.get("event_logs") or {}
        if ev.get("supported") and ev.get("events"):
            recs.append(
                f"{len(ev['events'])} critical/error event(s) were logged recently. "
                "Review the Event Logs section for recurring problems."
            )

        if not recs:
            recs.append(NO_ISSUES_MESSAGE)
        return recs

    # ---------- Aggregate ----------

    def run_check(self):
        data = {
            "system_info": self.get_system_info(),
            "cpu_info": self.get_cpu_info(),
            "memory_info": self.get_memory_info(),
            "disk_info": self.get_disk_info(),
            "battery_info": self.get_battery_info(),
            "top_processes": self.get_top_processes(),
        }
        if self.include_windows_checks:
            data["gpu_info"] = self.get_gpu_info()
            data["windows_update"] = self.get_windows_update_info()
            data["event_logs"] = self.get_recent_critical_errors()
        data["recommendations"] = self.get_recommendations(data)
        data["issues_found"] = data["recommendations"] != [NO_ISSUES_MESSAGE]
        return data


# ---------- Report builders shared by every front end ----------

def build_text_report(data):
    """Plain-text report used by the CLI, the .txt export and the Tkinter UI."""
    lines = []
    add = lines.append
    si = data["system_info"]
    ci = data["cpu_info"]
    mi = data["memory_info"]

    add("=" * 60)
    add(" PC HEALTH CHECK REPORT")
    add("=" * 60)
    add(f"Generated: {si['timestamp']}")
    add("")

    add("[System Info]")
    add(f"  System      : {si['system']}")
    add(f"  Node Name   : {si['node_name']}")
    add(f"  Release     : {si['release']}")
    add(f"  Version     : {si['version']}")
    add(f"  Machine     : {si['machine']}")
    add(f"  Processor   : {si['processor']}")
    add(f"  Boot Time   : {si['boot_time']}")
    if si.get("uptime"):
        add(f"  Uptime      : {si['uptime']}")
    add("")

    add("[CPU Info]")
    add(f"  Physical Cores : {ci['physical_cores']}")
    add(f"  Total Cores    : {ci['total_cores']}")
    add(f"  CPU Usage      : {ci['cpu_usage_percent']}%")
    if ci.get("frequency_mhz"):
        add(f"  Frequency      : {ci['frequency_mhz']} MHz")
    if ci.get("load_average"):
        add(f"  Load Average   : {', '.join(str(x) for x in ci['load_average'])}")
    add("")

    add("[Memory Info]")
    add(f"  Total     : {mi['total_gb']} GB")
    add(f"  Available : {mi['available_gb']} GB")
    add(f"  Used      : {mi['used_gb']} GB")
    add(f"  Usage     : {mi['percent']}%")
    if mi.get("swap_total_gb"):
        add(f"  Swap      : {mi['swap_used_gb']} / {mi['swap_total_gb']} GB ({mi['swap_percent']}%)")
    add("")

    add("[Disk Info]")
    if not data["disk_info"]:
        add("  No accessible disks found.")
        add("")
    for p in data["disk_info"]:
        add(f"  Device    : {p['device']}")
        add(f"    Mount   : {p['mountpoint']}")
        add(f"    Type    : {p['fstype']}")
        add(f"    Total   : {p['total_gb']} GB")
        add(f"    Used    : {p['used_gb']} GB")
        add(f"    Free    : {p['free_gb']} GB")
        add(f"    Usage   : {p['percent']}%")
        add("")

    battery = data.get("battery_info")
    if battery and battery.get("present"):
        add("[Battery]")
        add(f"  Charge    : {battery['percent']}%")
        add(f"  Plugged In: {'Yes' if battery['plugged_in'] else 'No'}")
        if battery.get("time_left"):
            add(f"  Time Left : {battery['time_left']}")
        add("")

    procs = data.get("top_processes")
    if procs:
        add("[Top Processes by Memory]")
        for p in procs:
            add(f"  {p['memory_mb']:>9} MB  {p['name']} (PID {p['pid']})")
        add("")

    if "gpu_info" in data:
        gpu_info = data["gpu_info"]
        add("[GPU / Graphics]")
        if gpu_info.get("supported"):
            gpus = gpu_info.get("gpus", [])
            if not gpus:
                add("  No GPU info returned.")
            for idx, g in enumerate(gpus, start=1):
                add(f"  GPU #{idx}")
                add(f"    Name           : {g.get('name')}")
                add(f"    Driver Version : {g.get('driver_version')}")
                if g.get("memory_mb"):
                    add(f"    Memory         : {g['memory_mb']} MB")
        else:
            add(f"  {gpu_info.get('message', 'GPU info not available.')}")
        add("")

    if "windows_update" in data:
        wu = data["windows_update"]
        add("[Windows Update]")
        if wu.get("supported"):
            pending = wu.get("pending_updates")
            add(f"  Pending Updates : {pending if pending is not None else '(unable to determine)'}")
            last = wu.get("last_installed_update")
            if last:
                add("  Last Installed Update:")
                add(f"    ID          : {last.get('id')}")
                add(f"    Description : {last.get('description')}")
                add(f"    Installed On: {last.get('installed_on')}")
            else:
                add("  Last Installed Update: (no data)")
            for n in wu.get("notes") or []:
                add(f"  Note: {n}")
        else:
            add(f"  {wu.get('message', 'Windows Update info not available.')}")
        add("")

    if "event_logs" in data:
        ev = data["event_logs"]
        add("[Recent Critical / Error Events (System Log)]")
        if ev.get("supported"):
            events = ev.get("events", [])
            if not events:
                add("  No critical/error events found in the last 24 hours.")
            for e in events:
                add(f"  {e.get('time_created')}  ID {e.get('event_id')} ({e.get('level')})  {e.get('source')}")
                if e.get("message"):
                    add(f"    {e['message']}")
        else:
            add(f"  {ev.get('message', 'Event log info not available.')}")
        add("")

    add("[Recommendations]")
    for rec in data["recommendations"]:
        add(f"  - {rec}")
    add("")
    return "\n".join(lines)


def build_html_report(data):
    si = data["system_info"]
    ci = data["cpu_info"]
    mi = data["memory_info"]

    def esc(s):
        return "" if s is None else html.escape(str(s))

    def kv_table(rows):
        out = ["<table class='kv'>"]
        for label, value in rows:
            out.append(f"<tr><th>{esc(label)}</th><td>{esc(value)}</td></tr>")
        out.append("</table>")
        return "".join(out)

    def grid(headers, rows):
        out = ["<table><tr>"]
        out.extend(f"<th>{esc(h)}</th>" for h in headers)
        out.append("</tr>")
        for row in rows:
            out.append("<tr>" + "".join(f"<td>{esc(c)}</td>" for c in row) + "</tr>")
        out.append("</table>")
        return "".join(out)

    def bar(percent, warn):
        cls = "bad" if percent > warn else "ok"
        return (
            f"<div class='bar'><div class='fill {cls}' style='width:{min(float(percent), 100):.0f}%'></div></div>"
        )

    parts = [
        "<!DOCTYPE html><html lang='en'><head><meta charset='utf-8' />",
        "<meta name='viewport' content='width=device-width, initial-scale=1' />",
        f"<title>PC Health Check Report - {esc(si['node_name'])}</title>",
        "<style>",
        "body{font-family:'Segoe UI',Arial,sans-serif;background:#0d1117;color:#e1e4e8;padding:20px;max-width:1100px;margin:auto}",
        "h1,h2{color:#4f8cff}section{margin-bottom:24px}",
        "table{border-collapse:collapse;width:100%}",
        "th,td{border:1px solid #30363d;padding:6px 8px;font-size:14px;text-align:left;vertical-align:top}",
        "th{background:#21262d}table.kv th{width:200px}",
        ".bar{background:#21262d;border-radius:4px;height:10px;margin:6px 0 12px}",
        ".fill{height:100%;border-radius:4px}.ok{background:#3fb950}.bad{background:#f85149}",
        "li{margin-bottom:4px}",
        "</style></head><body>",
        "<h1>PC Health Check Report</h1>",
        f"<p>Generated: {esc(si['timestamp'])}</p>",
        "<section><h2>Recommendations</h2><ul>",
    ]
    parts.extend(f"<li>{esc(rec)}</li>" for rec in data["recommendations"])
    parts.append("</ul></section>")

    parts.append("<section><h2>System Info</h2>")
    parts.append(kv_table([
        ("System", si["system"]),
        ("Node", si["node_name"]),
        ("Release", si["release"]),
        ("Version", si["version"]),
        ("Machine", si["machine"]),
        ("Processor", si["processor"]),
        ("Boot Time", si["boot_time"]),
        ("Uptime", si.get("uptime")),
    ]))
    parts.append("</section>")

    parts.append("<section><h2>CPU</h2>")
    parts.append(bar(ci["cpu_usage_percent"], 80))
    rows = [
        ("Usage", f"{ci['cpu_usage_percent']}%"),
        ("Physical Cores", ci["physical_cores"]),
        ("Total Cores", ci["total_cores"]),
    ]
    if ci.get("frequency_mhz"):
        rows.append(("Frequency", f"{ci['frequency_mhz']} MHz"))
    if ci.get("load_average"):
        rows.append(("Load Average", ", ".join(str(x) for x in ci["load_average"])))
    parts.append(kv_table(rows))
    parts.append("</section>")

    parts.append("<section><h2>Memory</h2>")
    parts.append(bar(mi["percent"], 80))
    rows = [
        ("Usage", f"{mi['percent']}%"),
        ("Total", f"{mi['total_gb']} GB"),
        ("Used", f"{mi['used_gb']} GB"),
        ("Available", f"{mi['available_gb']} GB"),
    ]
    if mi.get("swap_total_gb"):
        rows.append(("Swap", f"{mi['swap_used_gb']} / {mi['swap_total_gb']} GB ({mi['swap_percent']}%)"))
    parts.append(kv_table(rows))
    parts.append("</section>")

    parts.append("<section><h2>Disks</h2>")
    parts.append(grid(
        ["Device", "Mount", "Type", "Total (GB)", "Used (GB)", "Free (GB)", "Usage %"],
        [[p["device"], p["mountpoint"], p["fstype"], p["total_gb"], p["used_gb"], p["free_gb"], p["percent"]]
         for p in data["disk_info"]],
    ))
    parts.append("</section>")

    battery = data.get("battery_info")
    if battery and battery.get("present"):
        parts.append("<section><h2>Battery</h2>")
        parts.append(kv_table([
            ("Charge", f"{battery['percent']}%"),
            ("Plugged In", "Yes" if battery["plugged_in"] else "No"),
            ("Time Left", battery.get("time_left") or "-"),
        ]))
        parts.append("</section>")

    procs = data.get("top_processes")
    if procs:
        parts.append("<section><h2>Top Processes by Memory</h2>")
        parts.append(grid(["Name", "PID", "Memory (MB)"], [[p["name"], p["pid"], p["memory_mb"]] for p in procs]))
        parts.append("</section>")

    if "gpu_info" in data:
        gpu_info = data["gpu_info"]
        parts.append("<section><h2>GPU / Graphics</h2>")
        if gpu_info.get("supported") and gpu_info.get("gpus"):
            parts.append(grid(
                ["#", "Name", "Driver Version", "Memory (MB)"],
                [[i, g.get("name"), g.get("driver_version"), g.get("memory_mb")]
                 for i, g in enumerate(gpu_info["gpus"], start=1)],
            ))
        elif gpu_info.get("supported"):
            parts.append("<p>No GPU info returned.</p>")
        else:
            parts.append(f"<p>{esc(gpu_info.get('message'))}</p>")
        parts.append("</section>")

    if "windows_update" in data:
        wu = data["windows_update"]
        parts.append("<section><h2>Windows Update</h2>")
        if wu.get("supported"):
            pending = wu.get("pending_updates")
            last = wu.get("last_installed_update") or {}
            parts.append(kv_table([
                ("Pending Updates", pending if pending is not None else "(unable to determine)"),
                ("Last Update ID", last.get("id") or "(no data)"),
                ("Description", last.get("description")),
                ("Installed On", last.get("installed_on")),
            ]))
            notes = wu.get("notes") or []
            if notes:
                parts.append("<ul>" + "".join(f"<li>{esc(n)}</li>" for n in notes) + "</ul>")
        else:
            parts.append(f"<p>{esc(wu.get('message'))}</p>")
        parts.append("</section>")

    if "event_logs" in data:
        ev = data["event_logs"]
        parts.append("<section><h2>Recent Critical / Error Events (System Log)</h2>")
        if ev.get("supported") and ev.get("events"):
            parts.append(grid(
                ["Time", "ID", "Level", "Source", "Message"],
                [[e.get("time_created"), e.get("event_id"), e.get("level"), e.get("source"), e.get("message")]
                 for e in ev["events"]],
            ))
        elif ev.get("supported"):
            parts.append("<p>No critical/error events found in the last 24 hours.</p>")
        else:
            parts.append(f"<p>{esc(ev.get('message'))}</p>")
        parts.append("</section>")

    parts.append("</body></html>")
    return "".join(parts)
