
---

## 2️⃣ Upgraded `pc_health_check.py` (logs, JSON, recommendations)

Here’s an improved version of your script:

- Adds **CLI flags** with `argparse`
- Adds **JSON export**
- Adds basic **health recommendations**
- Adds optional **logging** to `pc_health_check.log`

Replace your current `pc_health_check.py` with this:

```python
import argparse
import json
import logging
from datetime import datetime
from pathlib import Path
import platform

import psutil


# ---------- Data collection ----------

def get_system_info():
    return {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "system": platform.system(),
        "node_name": platform.node(),
        "release": platform.release(),
        "version": platform.version(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "boot_time": datetime.fromtimestamp(psutil.boot_time()).strftime("%Y-%m-%d %H:%M:%S"),
    }


def get_cpu_info():
    return {
        "physical_cores": psutil.cpu_count(logical=False),
        "total_cores": psutil.cpu_count(logical=True),
        "cpu_usage_percent": psutil.cpu_percent(interval=1),
    }


def get_memory_info():
    svmem = psutil.virtual_memory()
    return {
        "total_gb": round(svmem.total / (1024 ** 3), 2),
        "available_gb": round(svmem.available / (1024 ** 3), 2),
        "used_gb": round(svmem.used / (1024 ** 3), 2),
        "percent": svmem.percent,
    }


def get_disk_info():
    partitions_info = []
    partitions = psutil.disk_partitions()
    for partition in partitions:
        try:
            usage = psutil.disk_usage(partition.mountpoint)
            partitions_info.append({
                "device": partition.device,
                "mountpoint": partition.mountpoint,
                "fstype": partition.fstype,
                "total_gb": round(usage.total / (1024 ** 3), 2),
                "used_gb": round(usage.used / (1024 ** 3), 2),
                "free_gb": round(usage.free / (1024 ** 3), 2),
                "percent": usage.percent,
            })
        except PermissionError:
            # Skip system-reserved partitions we can't access
            continue

    return partitions_info


# ---------- Simple health recommendations ----------

def get_recommendations(data):
    recs = []

    cpu = data["cpu_info"]["cpu_usage_percent"]
    mem_percent = data["memory_info"]["percent"]

    if cpu > 80:
        recs.append(
            f"High CPU usage detected ({cpu}%). "
            "Consider closing heavy applications or checking for background processes."
        )

    if mem_percent > 80:
        recs.append(
            f"High memory usage detected ({mem_percent}%). "
            "Consider closing unused apps or upgrading RAM if this is frequent."
        )

    for p in data["disk_info"]:
        if p["percent"] > 90:
            recs.append(
                f"Disk usage on {p['device']} ({p['mountpoint']}) is {p['percent']}%. "
                "Consider cleaning up files or extending the volume."
            )

    if not recs:
        recs.append("No major issues detected based on the current metrics.")

    return recs


# ---------- Output functions ----------

def print_report(data):
    print("=" * 60)
    print(" PC HEALTH CHECK REPORT")
    print("=" * 60)
    print(f"Timestamp: {data['system_info']['timestamp']}\n")

    si = data["system_info"]
    print("[System Info]")
    print(f"  System      : {si['system']}")
    print(f"  Node Name   : {si['node_name']}")
    print(f"  Release     : {si['release']}")
    print(f"  Version     : {si['version']}")
    print(f"  Machine     : {si['machine']}")
    print(f"  Processor   : {si['processor']}")
    print(f"  Boot Time   : {si['boot_time']}\n")

    ci = data["cpu_info"]
    print("[CPU Info]")
    print(f"  Physical Cores : {ci['physical_cores']}")
    print(f"  Total Cores    : {ci['total_cores']}")
    print(f"  CPU Usage      : {ci['cpu_usage_percent']}%\n")

    mi = data["memory_info"]
    print("[Memory Info]")
    print(f"  Total     : {mi['total_gb']} GB")
    print(f"  Available : {mi['available_gb']} GB")
    print(f"  Used      : {mi['used_gb']} GB")
    print(f"  Usage     : {mi['percent']}%\n")

    print("[Disk Info]")
    for p in data["disk_info"]:
        print(f"  Device    : {p['device']}")
        print(f"    Mount   : {p['mountpoint']}")
        print(f"    Type    : {p['fstype']}")
        print(f"    Total   : {p['total_gb']} GB")
        print(f"    Used    : {p['used_gb']} GB")
        print(f"    Free    : {p['free_gb']} GB")
        print(f"    Usage   : {p['percent']}%\n")

    print("[Recommendations]")
    for rec in data["recommendations"]:
        print(f"  - {rec}")
    print()


def save_report_to_txt(data, filename="pc_health_report.txt"):
    with open(filename, "w", encoding="utf-8") as f:
        f.write("PC HEALTH CHECK REPORT\n")
        f.write("=" * 60 + "\n")
        f.write(f"Timestamp: {data['system_info']['timestamp']}\n\n")

        si = data["system_info"]
        f.write("[System Info]\n")
        f.write(f"  System      : {si['system']}\n")
        f.write(f"  Node Name   : {si['node_name']}\n")
        f.write(f"  Release     : {si['release']}\n")
        f.write(f"  Version     : {si['version']}\n")
        f.write(f"  Machine     : {si['machine']}\n")
        f.write(f"  Processor   : {si['processor']}\n")
        f.write(f"  Boot Time   : {si['boot_time']}\n\n")

        ci = data["cpu_info"]
        f.write("[CPU Info]\n")
        f.write(f"  Physical Cores : {ci['physical_cores']}\n")
        f.write(f"  Total Cores    : {ci['total_cores']}\n")
        f.write(f"  CPU Usage      : {ci['cpu_usage_percent']}%\n\n")

        mi = data["memory_info"]
        f.write("[Memory Info]\n")
        f.write(f"  Total     : {mi['total_gb']} GB\n")
        f.write(f"  Available : {mi['available_gb']} GB\n")
        f.write(f"  Used      : {mi['used_gb']} GB\n")
        f.write(f"  Usage     : {mi['percent']}%\n\n")

        f.write("[Disk Info]\n")
        for p in data["disk_info"]:
            f.write(f"  Device    : {p['device']}\n")
            f.write(f"    Mount   : {p['mountpoint']}\n")
            f.write(f"    Type    : {p['fstype']}\n")
            f.write(f"    Total   : {p['total_gb']} GB\n")
            f.write(f"    Used    : {p['used_gb']} GB\n")
            f.write(f"    Free    : {p['free_gb']} GB\n")
            f.write(f"    Usage   : {p['percent']}%\n\n")

        f.write("[Recommendations]\n")
        for rec in data["recommendations"]:
            f.write(f"  - {rec}\n")

    logging.info("Text report saved to %s", filename)
    print(f"Report saved to {filename}")


def save_report_to_json(data, filename="pc_health_report.json"):
    # Convert datetimes to strings if needed; our current data is already string-safe
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    logging.info("JSON report saved to %s", filename)
    print(f"JSON report saved to {filename}")


# ---------- CLI & logging ----------

def setup_logging(enable_file_logging: bool):
    log_level = logging.INFO
    handlers = [logging.StreamHandler()]

    if enable_file_logging:
        log_file = Path("pc_health_check.log")
        handlers.append(logging.FileHandler(log_file, encoding="utf-8"))

    logging.basicConfig(
        level=log_level,
        format="%(asctime)s - %(levelname)s - %(message)s",
        handlers=handlers,
    )


def parse_args():
    parser = argparse.ArgumentParser(description="PC Health Check - System diagnostics tool")
    parser.add_argument("--save-txt", action="store_true", help="Save report to pc_health_report.txt")
    parser.add_argument("--save-json", action="store_true", help="Save report to pc_health_report.json")
    parser.add_argument("--log", action="store_true", help="Enable logging to pc_health_check.log")
    return parser.parse_args()


def main():
    args = parse_args()
    setup_logging(enable_file_logging=args.log)

    logging.info("Starting PC health check")

    data = {
        "system_info": get_system_info(),
        "cpu_info": get_cpu_info(),
        "memory_info": get_memory_info(),
        "disk_info": get_disk_info(),
    }
    data["recommendations"] = get_recommendations(data)

    print_report(data)

    # Handle saving
    if args.save_txt:
        save_report_to_txt(data)

    if args.save_json:
        save_report_to_json(data)

    # Fallback to interactive prompt if no flags were provided
    if not args.save_txt and not args.save_json:
        choice = input("Save text report to file? (y/n): ").strip().lower()
        if choice == "y":
            save_report_to_txt(data)

    logging.info("PC health check completed")


if __name__ == "__main__":
    main()
