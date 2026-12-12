"""PC Health Check - Tkinter desktop UI."""

import json
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext

from checks import HealthChecker, build_html_report, build_text_report


class HealthCheckUI:
    BG_COLOR = "#23272f"
    HEADER_BG = "#2d333b"
    FOOTER_BG = "#2d333b"
    ACCENT = "#4f8cff"
    TEXT_COLOR = "#e1e4e8"
    FONT = ("Segoe UI", 11)
    MONO_FONT = ("Consolas", 10)
    HEADER_FONT = ("Segoe UI", 16, "bold")
    FOOTER_FONT = ("Segoe UI", 9)

    def __init__(self, root):
        self.root = root
        self.root.title("PC Health Check")
        self.root.geometry("800x800")
        self.root.minsize(500, 400)
        self.root.configure(bg=self.BG_COLOR)
        self.checker = HealthChecker()
        self.latest_data = None
        self._results = queue.Queue()
        self.create_widgets()
        self.set_report_text("Click \"Run Health Check\" to generate a report.")

    def _button(self, parent, text, command, primary=False):
        btn = tk.Button(
            parent,
            text=text,
            font=self.FONT,
            bg=self.ACCENT if primary else self.HEADER_BG,
            fg="white" if primary else self.TEXT_COLOR,
            activebackground=self.ACCENT,
            activeforeground="white",
            relief=tk.FLAT,
            padx=10,
            command=command,
        )
        btn.pack(side=tk.LEFT, padx=5)
        return btn

    def create_widgets(self):
        tk.Label(
            self.root,
            text="PC Health Check",
            font=self.HEADER_FONT,
            bg=self.HEADER_BG,
            fg=self.ACCENT,
            pady=12,
        ).pack(fill=tk.X)

        btn_frame = tk.Frame(self.root, bg=self.BG_COLOR)
        btn_frame.pack(pady=12)
        self.run_btn = self._button(btn_frame, "Run Health Check", self.run_health_check, primary=True)
        self.copy_btn = self._button(btn_frame, "Copy Report", self.copy_report_to_clipboard)
        self.export_html_btn = self._button(btn_frame, "Export HTML", self.export_html_report)
        self.export_json_btn = self._button(btn_frame, "Export JSON", self.export_json_report)
        self._set_export_state(tk.DISABLED)

        self.status = tk.Label(self.root, text="", font=self.FOOTER_FONT, bg=self.BG_COLOR, fg="#8b949e")
        self.status.pack()

        report_frame = tk.Frame(self.root, bg=self.BG_COLOR)
        report_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)
        self.report_text = scrolledtext.ScrolledText(
            report_frame,
            font=self.MONO_FONT,
            bg=self.BG_COLOR,
            fg=self.TEXT_COLOR,
            insertbackground=self.TEXT_COLOR,
            wrap=tk.WORD,
            borderwidth=0,
        )
        self.report_text.pack(fill=tk.BOTH, expand=True)

        tk.Label(
            self.root,
            text="Created by sentimcs",
            font=self.FOOTER_FONT,
            bg=self.FOOTER_BG,
            fg="#888888",
            pady=8,
        ).pack(fill=tk.X, side=tk.BOTTOM)

    def _set_export_state(self, state):
        for btn in (self.copy_btn, self.export_html_btn, self.export_json_btn):
            btn.config(state=state)

    def set_report_text(self, text):
        self.report_text.config(state=tk.NORMAL)
        self.report_text.delete("1.0", tk.END)
        self.report_text.insert(tk.END, text)
        self.report_text.config(state=tk.DISABLED)

    # The Windows checks can take a minute, so run them off the UI thread
    # and poll for the result instead of freezing the window.
    def run_health_check(self):
        self.run_btn.config(state=tk.DISABLED, text="Running...")
        self.status.config(text="Collecting system information, this can take up to a minute...")
        threading.Thread(target=self._worker, daemon=True).start()
        self.root.after(100, self._poll)

    def _worker(self):
        try:
            self._results.put(("ok", self.checker.run_check()))
        except Exception as e:  # noqa: BLE001 - shown to the user
            self._results.put(("error", e))

    def _poll(self):
        try:
            kind, payload = self._results.get_nowait()
        except queue.Empty:
            self.root.after(100, self._poll)
            return
        self.run_btn.config(state=tk.NORMAL, text="Run Health Check")
        if kind == "error":
            self.status.config(text="Health check failed.")
            messagebox.showerror("PC Health Check", f"The health check failed:\n{payload}")
            return
        self.latest_data = payload
        self.set_report_text(build_text_report(payload))
        self._set_export_state(tk.NORMAL)
        self.status.config(text=f"Last run: {payload['system_info']['timestamp']}")

    def copy_report_to_clipboard(self):
        self.root.clipboard_clear()
        self.root.clipboard_append(self.report_text.get("1.0", tk.END))
        self.status.config(text="Report copied to clipboard.")

    def _export(self, extension, label, content_fn):
        if not self.latest_data:
            return
        file_path = filedialog.asksaveasfilename(
            defaultextension=extension,
            initialfile=f"pc_health_report{extension}",
            filetypes=[(f"{label} files", f"*{extension}"), ("All files", "*.*")],
            title=f"Save {label} Report",
        )
        if not file_path:
            return
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(content_fn(self.latest_data))
        except OSError as e:
            messagebox.showerror("PC Health Check", f"Could not save the report:\n{e}")
            return
        self.status.config(text=f"Saved {file_path}")

    def export_html_report(self):
        self._export(".html", "HTML", build_html_report)

    def export_json_report(self):
        self._export(".json", "JSON", lambda d: json.dumps(d, indent=2))


def main():
    root = tk.Tk()
    HealthCheckUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
