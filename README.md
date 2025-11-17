# 🖥️ PC Health Check

[![Python version](https://img.shields.io/badge/python-3.8%2B-blue)](https://www.python.org/)
![License](https://img.shields.io/github/license/sentimcs/pc-health-check)
![Last commit](https://img.shields.io/github/last-commit/sentimcs/pc-health-check)
![Issues](https://img.shields.io/github/issues/sentimcs/pc-health-check)

A simple Python tool that collects basic system information (CPU, memory, disk, OS) and generates a health report in your terminal.  
It can also save the report as **text** or **JSON**, and optionally log runs to a logfile.

---

## 🚀 Features

- 🔎 System info (OS, hostname, version, processor)
- 🧠 CPU cores & current usage
- 🧬 Memory usage (total, used, free, %)
- 💽 Disk partitions & usage
- 🩺 Simple “health” recommendations (high CPU, low disk, etc.)
- 📝 Optional:
  - Save report as `pc_health_report.txt`
  - Save report as `pc_health_report.json`
  - Log runs to `pc_health_check.log`

---

## 📦 Requirements

- Python **3.8+**
- `psutil` package

Install dependencies:

```bash
pip install -r requirements.txt
