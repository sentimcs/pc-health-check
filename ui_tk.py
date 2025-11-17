import tkinter as tk
from tkinter import scrolledtext, filedialog
from .checks import HealthChecker, build_html_report


class HealthCheckUI:
    BG_COLOR = "#23272f"
    HEADER_BG = "#2d333b"
    FOOTER_BG = "#2d333b"
    ACCENT = "#4f8cff"
    TEXT_COLOR = "#e1e4e8"
    FONT = ("Segoe UI", 11)
    HEADER_FONT = ("Segoe UI", 16, "bold")
    FOOTER_FONT = ("Segoe UI", 9)

    def __init__(self, root):
        self.root = root
        self.root.title("PC Health Check")
        self.root.geometry("750x800")
        self.root.configure(bg=self.BG_COLOR)
        self.checker = HealthChecker()
        self.latest_data = None
        self.create_widgets()

    def create_widgets(self):
        # Header
        self.header = tk.Label(
            self.root,
            text="PC Health Check",
            font=self.HEADER_FONT,
            bg=self.HEADER_BG,
            fg=self.ACCENT,
            pady=12,
        )
        self.header.pack(fill=tk.X)

        # Buttons row
        btn_frame = tk.Frame(self.root, bg=self.BG_COLOR)
        btn_frame.pack(pady=12)

        self.run_btn = tk.Button(
            btn_frame,
            text="Run Health Check",
            font=self.FONT,
            bg=self.ACCENT,
            fg="white",
            relief=tk.FLAT,
            command=self.run_health_check,
        )
        self.run_btn.pack(side=tk.LEFT, padx=5)

        self.copy_btn = tk.Button(
            btn_frame,
            text="Copy Report",
            font=self.FONT,
            bg=self.HEADER_BG,
            fg=self.TEXT_COLOR,
            relief=tk.FLAT,
            command=self.copy_report_to_clipboard,
        )
        self.copy_btn.pack(side=tk.LEFT, padx=5)

        self.export_html_btn = tk.Button(
            btn_frame,
            text="Export as HTML",
            font=self.FONT,
            bg=self.HEADER_BG,
            fg=self.TEXT_COLOR,
            relief=tk.FLAT,
            command=self.export_html_report,
        )
        self.export_html_btn.pack(side=tk.LEFT, padx=5)

        # Report area
        self.report_frame = tk.Frame(self.root, bg=self.BG_COLOR)
        self.report_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)

        self.report_text = scrolledtext.ScrolledText(
            self.report_frame,
            font=self.FONT,
            bg=self.BG_COLOR,
            fg=self.TEXT_COLOR,
            wrap=tk.WORD,
            height=30,
            borderwidth=0,
        )
        self.report_text.pack(fill=tk.BOTH, expand=True)
        self.report_text.config(state=tk.DISABLED)

        # Footer
        self.footer = tk.Label(
            self.root,
            text="Created by sentimcs",
            font=self.FOOTER_FONT,
            bg=self.FOOTER_BG,
            fg="#888888",
            pady=8,
        )
        self.footer.pack(fill=tk.X, side=tk.BOTTOM)

    def run_health_check(self):
        data = self.checker.run_check()
        self.latest_data = data
        self.display_report(data)

    def display_report(self, data):
        self.report_text.config(state=tk.NORMAL)
        self.report_text.delete(1.0, tk.END)

        si = data["system_info"]
        ci = data["cpu_info"]
        mi = data["memory_info"]

        self.report_text.insert(tk.END, "System Info\n")
        self.report_text.insert(tk.END, f"  Timestamp   : {si['timestamp']}\n")
        self.report_text.insert(tk.END, f"  System      : {si['system']}\n")
        self.report_text.insert(tk.END, f"  Node Name   : {si['node_name']}\n")
        self.report_text.insert(tk.END, f"  Release     : {si['release']}\n")
        self.report_text.insert(tk.END, f"  Version     : {si['version']}\n")
        self.report_text.insert(tk.END, f"  Machine     : {si['machine']}\n")
        self.report_text.insert(tk.END, f"  Processor   : {si['processor']}\n")
        self.report_text.insert(tk.END, f"  Boot Time   : {si['boot_time']}\n\n")

        self.report_text.insert(tk.END, "CPU Info\n")
        self.report_text.insert(tk.END, f"  Physical Cores : {ci['physical_cores']}\n")
        self.report_text.insert(tk.END, f"  Total Cores    : {ci['total_cores']}\n")
        self.report_text.insert(tk.END, f"  CPU Usage      : {ci['cpu_usage_percent']}%\n\n")

        self.report_text.insert(tk.END, "Memory Info\n")
        self.report_text.insert(tk.END, f"  Total     : {mi['total_gb']} GB\n")
        self.report_text.insert(tk.END, f"  Available : {mi['available_gb']} GB\n")
        self.report_text.insert(tk.END, f"  Used      : {mi['used_gb']} GB\n")
        self.report_text.insert(tk.END, f"  Usage     : {mi['percent']}%\n\n")

        self.report_text.insert(tk.END, "Disk Info\n")
        for p in data["disk_info"]:
            self.report_text.insert(tk.END, f"  Device    : {p['device']}\n")
            self.report_text.insert(tk.END, f"    Mount   : {p['mountpoint']}\n")
            self.report_text.insert(tk.END, f"    Type    : {p['fstype']}\n")
            self.report_text.insert(tk.END, f"    Total   : {p['total_gb']} GB\n")
            self.report_text.insert(tk.END, f"    Used    : {p['used_gb']} GB\n")
            self.report_text.insert(tk.END, f"    Free    : {p['free_gb']} GB\n")
            self.report_text.insert(tk.END, f"    Usage   : {p['percent']}%\n\n")

        # GPU
        self.report_text.insert(tk.END, "GPU / Graphics Info\n")
        gpu_info = data.get("gpu_info", {})
        if gpu_info.get("supported"):
            gpus = gpu_info.get("gpus", [])
            if not gpus:
                self.report_text.insert(tk.END, "  No GPU info returned.\n\n")
            else:
                for idx, g in enumerate(gpus, start=1):
                    self.report_text.insert(tk.END, f"  GPU #{idx}\n")
                    self.report_text.insert(tk.END, f"    Name           : {g.get('name')}\n")
                    self.report_text.insert(tk.END, f"    Driver Version : {g.get('driver_version')}\n")
                    mem = g.get("memory_mb")
                    if mem:
                        self.report_text.insert(tk.END, f"    Memory         : {mem} MB\n")
                    self.report_text.insert(tk.END, "\n")
        else:
            self.report_text.insert(
                tk.END,
                f"  {gpu_info.get('message', 'GPU info not available.')}\n\n",
            )

        # Windows Update
        self.report_text.insert(tk.END, "Windows Update Status\n")
        wu = data.get("windows_update", {})
        if wu.get("supported"):
            pending = wu.get("pending_updates")
            if pending is not None:
                self.report_text.insert(tk.END, f"  Pending Updates : {pending}\n")
            else:
                self.report_text.insert(
                    tk.END, "  Pending Updates : (unable to determine)\n"
                )
            last = wu.get("last_installed_update")
            if last:
                self.report_text.insert(
                    tk.END,
                    "  Last Installed Update:\n"
                    f"    ID          : {last.get('id')}\n"
                    f"    Description : {last.get('description')}\n"
                    f"    InstalledOn : {last.get('installed_on')}\n",
                )
            else:
                self.report_text.insert(
                    tk.END, "  Last Installed Update: (no data)\n"
                )
            notes = wu.get("notes") or []
            if notes:
                self.report_text.insert(tk.END, "\n  Notes:\n")
                for n in notes:
                    self.report_text.insert(tk.END, f"    - {n}\n")
        else:
            self.report_text.insert(
                tk.END,
                f"  {wu.get('message', 'Windows Update info not available.')}\n",
            )
        self.report_text.insert(tk.END, "\n")

        # Event logs
        self.report_text.insert(
            tk.END, "Recent Critical / Error Events (System Log)\n"
        )
        ev = data.get("event_logs", {})
        if ev.get("supported"):
            events = ev.get("events", [])
            if not events:
                self.report_text.insert(
                    tk.END,
                    "  No critical/error events found in the last 24 hours.\n\n",
                )
            else:
                for e in events:
                    self.report_text.insert(
                        tk.END,
                        f"  Time   : {e.get('time_created')}\n"
                        f"  ID     : {e.get('event_id')} ({e.get('level')})\n"
                        f"  Source : {e.get('source')}\n"
                        f"  Msg    : {e.get('message')}\n\n",
                    )
        else:
            self.report_text.insert(
                tk.END, f"  {ev.get('message', 'Event log info not available.')}\n\n"
            )

        self.report_text.insert(tk.END, "Recommendations\n")
        for rec in data["recommendations"]:
            self.report_text.insert(tk.END, f"  - {rec}\n")

        self.report_text.config(state=tk.DISABLED)

    def copy_report_to_clipboard(self):
        text = self.report_text.get("1.0", tk.END)
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.root.update()

    def export_html_report(self):
        if not self.latest_data:
            return

        file_path = filedialog.asksaveasfilename(
            defaultextension=".html",
            filetypes=[("HTML files", "*.html"), ("All files", "*.*")],
            title="Save HTML Report",
        )
        if not file_path:
            return

        html = build_html_report(self.latest_data)
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(html)
        except Exception as e:
            print(f"Error saving HTML report: {e}")


def main():
    root = tk.Tk()
    app = HealthCheckUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
