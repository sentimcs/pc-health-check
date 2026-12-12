# 🖥️ PC Health Check

[![Tests](https://github.com/sentimcs/pc-health-check/actions/workflows/tests.yml/badge.svg)](https://github.com/sentimcs/pc-health-check/actions/workflows/tests.yml)
[![Python version](https://img.shields.io/badge/python-3.9%2B-blue)](https://www.python.org/)
![License](https://img.shields.io/github/license/sentimcs/pc-health-check)
![Last commit](https://img.shields.io/github/last-commit/sentimcs/pc-health-check)
![Issues](https://img.shields.io/github/issues/sentimcs/pc-health-check)

A Python tool that checks the health of your computer and gives simple recommendations.
Use it from the **terminal**, a **desktop window** (Tkinter) or a **web page** (Streamlit).
Reports can be saved as **text**, **JSON** or **HTML**.

---

## 🚀 Features

**On every system (Windows, macOS, Linux)**
- 🔎 System info: OS, hostname, version, processor, boot time, uptime
- 🧠 CPU: cores, current usage, frequency, load average
- 🧬 Memory: total, used, available, swap / page file
- 💽 Disks: usage for every real partition (skips snap/loop/tmpfs noise)
- 🔋 Battery: charge, plugged in, time left (laptops)
- 📋 Top 5 processes by memory use

**On Windows only**
- 🎮 GPU names, driver versions and memory
- 🔄 Windows Update: pending updates and the last installed update
- ⚠️ Critical and error events from the System event log (last 24 hours)

**Recommendations** for high CPU, memory, swap or disk use, low battery, pending
updates and recent critical events. Warning thresholds can be changed.

---

## 📦 Install

Requires Python **3.9+**.

```bash
pip install -r requirements.txt
```

`psutil` is the only requirement for the terminal and desktop versions;
`streamlit` is needed only for the web version. The Tkinter desktop window needs
Python's `tkinter` module, which comes with Python on Windows and macOS (on Linux,
install your distribution's `python3-tk` package).

Or install it as a package, which adds the `pc-health-check` and
`pc-health-check-gui` commands:

```bash
pip install .
```

---

## ▶️ Usage

### Terminal

```bash
python pc_health_check.py
```

After the report it asks whether to save it as text. To choose up front:

```bash
python pc_health_check.py --save-txt --save-json --save-html -o reports
```

| Option | What it does |
| --- | --- |
| `--save-txt`, `--save-json`, `--save-html` | Save the report in that format |
| `-o DIR`, `--output-dir DIR` | Folder for saved reports (default: current folder) |
| `--json` | Print the report as JSON instead of text |
| `--quick` | Skip the slow Windows checks (GPU, Windows Update, Event Log) |
| `--no-prompt` | Never ask whether to save |
| `--log [FILE]` | Append log messages to a file (default `pc_health_check.log`) |
| `-v`, `--verbose` | Print log messages to the terminal |
| `--cpu-threshold`, `--memory-threshold`, `--swap-threshold`, `--disk-threshold` | Change when a warning is raised (percent) |
| `--fail-on-issues` | Exit with status 1 if any issue is found (for scripts and scheduled tasks) |
| `--version` | Show the version |

The Windows checks can take up to a minute, mostly for Windows Update.

### Desktop window

```bash
python ui_tk.py
```

Click **Run Health Check**. The window stays responsive while the check runs.
You can copy the report or export it as HTML or JSON.

### Web page

```bash
streamlit run streamlit_app.py
```

The sidebar has quick mode and threshold settings. Reports can be downloaded as
JSON, HTML or text. The checks run on the machine where Streamlit is running.

---

## 🗂️ Project layout

| File | Purpose |
| --- | --- |
| `checks.py` | All checks, recommendations and the text/HTML report builders |
| `pc_health_check.py` | Command-line interface |
| `ui_tk.py` | Tkinter desktop window |
| `streamlit_app.py` | Streamlit web page |
| `tests/` | Tests (`python -m pytest`) |

---

## 🧪 Development

```bash
pip install psutil pytest
python -m pytest
```

Tests run on GitHub Actions on Windows, macOS and Linux for every push and pull
request to `main`.

---

## 📄 License

GPL-3.0. See [LICENSE](LICENSE).
