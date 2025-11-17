import json
import subprocess
from datetime import datetime
import platform
import psutil


class HealthChecker:
    # ---------- Core existing checks ----------

    def get_system_info(self):
        return {
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "system": platform.system(),
            "node_name": platform.node(),
            "release": platform.release(),
            "version": platform.version(),
            "machine": platform.machine(),
            "processor": platform.processor(),
            "boot_time": datetime.fromtimestamp(psutil.boot_time()).strftime(
                "%Y-%m-%d %H:%M:%S"
            ),
        }

    def get_cpu_info(self):
        # use a short interval so UI doesn't freeze
        return {
            "physical_cores": psutil.cpu_count(logical=False),
            "total_cores": psutil.cpu_count(logical=True),
            "cpu_usage_percent": psutil.cpu_percent(interval=0.1),
        }

    def get_memory_info(self):
        svmem = psutil.virtual_memory()
        return {
            "total_gb": round(svmem.total / (1024**3), 2),
            "available_gb": round(svmem.available / (1024**3), 2),
            "used_gb": round(svmem.used / (1024**3), 2),
            "percent": svmem.percent,
        }

    def get_disk_info(self):
        partitions_info = []
        partitions = psutil.disk_partitions()
        for partition in partitions:
            try:
                usage = psutil.disk_usage(partition.mountpoint)
                partitions_info.append(
                    {
                        "device": partition.device,
                        "mountpoint": partition.mountpoint,
                        "fstype": partition.fstype,
                        "total_gb": round(usage.total / (1024**3), 2),
                        "used_gb": round(usage.used / (1024**3), 2),
                        "free_gb": round(usage.free / (1024**3), 2),
                        "percent": usage.percent,
                    }
                )
            except PermissionError:
                continue
        return partitions_info

    # ---------- GPU / Driver info (Windows) ----------

    def get_gpu_info(self):
        if platform.system() != "Windows":
            return {
                "supported": False,
                "message": "GPU details are only available on Windows in this build.",
            }

        ps_script = (
            "Get-CimInstance Win32_VideoController | "
            "Select-Object Name, DriverVersion, AdapterRAM | ConvertTo-Json"
        )

        try:
            result = subprocess.run(
                ["powershell", "-NoProfile", "-Command", ps_script],
                capture_output=True,
                text=True,
                timeout=30,
            )

            if result.returncode != 0 or not result.stdout.strip():
                return {
                    "supported": False,
                    "message": "Failed to query GPU via PowerShell / CIM.",
                }

            data = json.loads(result.stdout)

            # PowerShell returns an object when there's one item, or a list for many
            if isinstance(data, dict):
                data = [data]

            gpus = []
            for gpu in data:
                mem_bytes = gpu.get("AdapterRAM") or 0
                gpus.append(
                    {
                        "name": gpu.get("Name"),
                        "driver_version": gpu.get("DriverVersion"),
                        "memory_mb": round(mem_bytes / (1024**2), 0)
                        if mem_bytes
                        else None,
                    }
                )

            return {"supported": True, "gpus": gpus}

        except Exception as e:
            return {
                "supported": False,
                "message": f"Error while querying GPU info: {e}",
            }

    # ---------- Windows Update status ----------

    def get_windows_update_info(self):
        if platform.system() != "Windows":
            return {
                "supported": False,
                "message": "Windows Update info only available on Windows.",
            }

        pending_updates = None
        last_update = None
        notes = []

        # Pending updates via COM object
        try:
            pending_script = (
                "(New-Object -ComObject Microsoft.Update.Session)"
                ".CreateUpdateSearcher()"
                ".Search('IsInstalled=0 and IsHidden=0').Updates.Count"
            )
            result = subprocess.run(
                ["powershell", "-NoProfile", "-Command", pending_script],
                capture_output=True,
                text=True,
                timeout=60,
            )

            if result.returncode == 0:
                out = result.stdout.strip()
                if out:
                    try:
                        pending_updates = int(out)
                    except ValueError:
                        notes.append(f"Unable to parse pending updates count: {out}")
                else:
                    pending_updates = 0
            else:
                notes.append("Failed to query pending updates via COM.")
        except Exception as e:
            notes.append(f"Error querying pending updates: {e}")

        # Last installed update via Get-HotFix
        try:
            hotfix_script = (
                "Get-HotFix | Sort-Object InstalledOn -Descending | "
                "Select-Object -First 1 | ConvertTo-Json"
            )
            result = subprocess.run(
                ["powershell", "-NoProfile", "-Command", hotfix_script],
                capture_output=True,
                text=True,
                timeout=60,
            )

            if result.returncode == 0 and result.stdout.strip():
                hotfix = json.loads(result.stdout)
                last_update = {
                    "id": hotfix.get("HotFixID"),
                    "description": hotfix.get("Description"),
                    "installed_on": str(hotfix.get("InstalledOn")),
                }
            else:
                notes.append("No hotfix info returned from Get-HotFix.")

        except Exception as e:
            notes.append(f"Error querying hotfix info: {e}")

        return {
            "supported": True,
            "pending_updates": pending_updates,
            "last_installed_update": last_update,
            "notes": notes,
        }

    # ---------- Recent critical errors from Event Logs ----------

    def get_recent_critical_errors(self, days=1, max_events=20):
        if platform.system() != "Windows":
            return {
                "supported": False,
                "message": "Event log scanning only implemented on Windows.",
            }

        ps_script = (
            f"$start = (Get-Date).AddDays(-{days}); "
            "$filter = @{LogName='System'; Level=@(1,2); StartTime=$start}; "
            "Get-WinEvent -FilterHashtable $filter | "
            f"Select-Object -First {max_events} TimeCreated, Id, "
            "LevelDisplayName, ProviderName, Message | "
            "ConvertTo-Json -Depth 4"
        )

        try:
            result = subprocess.run(
                ["powershell", "-NoProfile", "-Command", ps_script],
                capture_output=True,
                text=True,
                timeout=60,
            )

            if result.returncode != 0 or not result.stdout.strip():
                return {
                    "supported": False,
                    "message": "Failed to query Windows Event Log via PowerShell.",
                }

            data = json.loads(result.stdout)
            if isinstance(data, dict):
                data = [data]

            events = []
            for ev in data:
                events.append(
                    {
                        "time_created": str(ev.get("TimeCreated")),
                        "event_id": ev.get("Id"),
                        "level": ev.get("LevelDisplayName"),
                        "source": ev.get("ProviderName"),
                        "message": ev.get("Message"),
                    }
                )

            return {"supported": True, "events": events}

        except Exception as e:
            return {
                "supported": False,
                "message": f"Error while querying Event Logs: {e}",
            }

    # ---------- Recommendations ----------

    def get_recommendations(self, data):
        recs = []
        cpu = data["cpu_info"]["cpu_usage_percent"]
        mem_percent = data["memory_info"]["percent"]

        if cpu > 80:
            recs.append(
                f"High CPU usage detected ({cpu}%). Consider closing heavy applications "
                f"or checking for background processes."
            )

        if mem_percent > 80:
            recs.append(
                f"High memory usage detected ({mem_percent}%). Consider closing unused "
                f"apps or upgrading RAM if this is frequent."
            )

        for p in data["disk_info"]:
            if p["percent"] > 90:
                recs.append(
                    f"Disk usage on {p['device']} ({p['mountpoint']}) "
                    f"is {p['percent']}%. Consider cleaning up files or extending the volume."
                )

        if not recs:
            recs.append("No major issues detected based on the current metrics.")
        return recs

    # ---------- Aggregate ----------

    def run_check(self):
        data = {
            "system_info": self.get_system_info(),
            "cpu_info": self.get_cpu_info(),
            "memory_info": self.get_memory_info(),
            "disk_info": self.get_disk_info(),
            "gpu_info": self.get_gpu_info(),
            "windows_update": self.get_windows_update_info(),
            "event_logs": self.get_recent_critical_errors(),
        }
        data["recommendations"] = self.get_recommendations(data)
        return data


# ---------- HTML builder that both Tkinter & Streamlit can use ----------

def build_html_report(data):
    si = data["system_info"]
    ci = data["cpu_info"]
    mi = data["memory_info"]
    gpu_info = data.get("gpu_info", {})
    wu = data.get("windows_update", {})
    ev = data.get("event_logs", {})

    def esc(s):
        if s is None:
            return ""
        return (
            str(s)
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
        )

    html_parts = [
        "<!DOCTYPE html>",
        "<html>",
        "<head>",
        "<meta charset='utf-8' />",
        "<title>PC Health Check Report</title>",
        "<style>",
        "body { font-family: Segoe UI, Arial, sans-serif; background: #0d1117; color: #e1e4e8; padding: 20px; }",
        "h1, h2 { color: #4f8cff; }",
        "pre { background: #161b22; padding: 10px; border-radius: 6px; }",
        "section { margin-bottom: 24px; }",
        "table { border-collapse: collapse; width: 100%; }",
        "th, td { border: 1px solid #30363d; padding: 6px 8px; font-size: 14px; }",
        "th { background: #21262d; }",
        "</style>",
        "</head>",
        "<body>",
        "<h1>PC Health Check Report</h1>",
        f"<p>Generated: {esc(si['timestamp'])}</p>",
        "<section><h2>System Info</h2><pre>",
        f"System   : {esc(si['system'])}\n",
        f"Node     : {esc(si['node_name'])}\n",
        f"Release  : {esc(si['release'])}\n",
        f"Version  : {esc(si['version'])}\n",
        f"Machine  : {esc(si['machine'])}\n",
        f"Processor: {esc(si['processor'])}\n",
        f"Boot Time: {esc(si['boot_time'])}\n",
        "</pre></section>",
        "<section><h2>CPU Info</h2><pre>",
        f"Physical Cores: {esc(ci['physical_cores'])}\n",
        f"Total Cores   : {esc(ci['total_cores'])}\n",
        f"CPU Usage     : {esc(ci['cpu_usage_percent'])}%\n",
        "</pre></section>",
        "<section><h2>Memory Info</h2><pre>",
        f"Total    : {esc(mi['total_gb'])} GB\n",
        f"Available: {esc(mi['available_gb'])} GB\n",
        f"Used     : {esc(mi['used_gb'])} GB\n",
        f"Usage    : {esc(mi['percent'])}%\n",
        "</pre></section>",
        "<section><h2>Disk Info</h2>",
        "<table><tr><th>Device</th><th>Mount</th><th>Type</th><th>Total (GB)</th><th>Used (GB)</th><th>Free (GB)</th><th>Usage %</th></tr>",
    ]

    for p in data["disk_info"]:
        html_parts.append(
            "<tr>"
            f"<td>{esc(p['device'])}</td>"
            f"<td>{esc(p['mountpoint'])}</td>"
            f"<td>{esc(p['fstype'])}</td>"
            f"<td>{esc(p['total_gb'])}</td>"
            f"<td>{esc(p['used_gb'])}</td>"
            f"<td>{esc(p['free_gb'])}</td>"
            f"<td>{esc(p['percent'])}</td>"
            "</tr>"
        )
    html_parts.append("</table></section>")

    # GPU
    html_parts.append("<section><h2>GPU / Graphics Info</h2>")
    if gpu_info.get("supported"):
        gpus = gpu_info.get("gpus", [])
        if not gpus:
            html_parts.append("<p>No GPU info returned.</p>")
        else:
            html_parts.append(
                "<table><tr><th>#</th><th>Name</th><th>Driver Version</th><th>Memory (MB)</th></tr>"
            )
            for idx, g in enumerate(gpus, start=1):
                html_parts.append(
                    "<tr>"
                    f"<td>{idx}</td>"
                    f"<td>{esc(g.get('name'))}</td>"
                    f"<td>{esc(g.get('driver_version'))}</td>"
                    f"<td>{esc(g.get('memory_mb'))}</td>"
                    "</tr>"
                )
            html_parts.append("</table>")
    else:
        html_parts.append(f"<p>{esc(gpu_info.get('message'))}</p>")
    html_parts.append("</section>")

    # Windows Update
    html_parts.append("<section><h2>Windows Update Status</h2>")
    if wu.get("supported"):
        html_parts.append("<pre>")
        pending = wu.get("pending_updates")
        if pending is not None:
            html_parts.append(f"Pending Updates : {esc(pending)}\n")
        else:
            html_parts.append("Pending Updates : (unable to determine)\n")
        last = wu.get("last_installed_update")
        if last:
            html_parts.append(
                "Last Installed Update:\n"
                f"  ID          : {esc(last.get('id'))}\n"
                f"  Description : {esc(last.get('description'))}\n"
                f"  InstalledOn : {esc(last.get('installed_on'))}\n"
            )
        else:
            html_parts.append("Last Installed Update: (no data)\n")
        notes = wu.get("notes") or []
        if notes:
            html_parts.append("\nNotes:\n")
            for n in notes:
                html_parts.append(f"  - {esc(n)}\n")
        html_parts.append("</pre>")
    else:
        html_parts.append(f"<p>{esc(wu.get('message'))}</p>")
    html_parts.append("</section>")

    # Event Logs
    html_parts.append("<section><h2>Recent Critical / Error Events (System Log)</h2>")
    if ev.get("supported"):
        events = ev.get("events", [])
        if not events:
            html_parts.append(
                "<p>No critical/error events found in the last 24 hours.</p>"
            )
        else:
            html_parts.append(
                "<table><tr><th>Time</th><th>ID</th><th>Level</th><th>Source</th><th>Message</th></tr>"
            )
            for e in events:
                html_parts.append(
                    "<tr>"
                    f"<td>{esc(e.get('time_created'))}</td>"
                    f"<td>{esc(e.get('event_id'))}</td>"
                    f"<td>{esc(e.get('level'))}</td>"
                    f"<td>{esc(e.get('source'))}</td>"
                    f"<td>{esc(e.get('message'))}</td>"
                    "</tr>"
                )
            html_parts.append("</table>")
    else:
        html_parts.append(f"<p>{esc(ev.get('message'))}</p>")
    html_parts.append("</section>")

    # Recommendations
    html_parts.append("<section><h2>Recommendations</h2><ul>")
    for rec in data["recommendations"]:
        html_parts.append(f"<li>{esc(rec)}</li>")
    html_parts.append("</ul></section>")

    html_parts.append("</body></html>")
    return "".join(html_parts)
