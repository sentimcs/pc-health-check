"""PC Health Check - Streamlit web UI.  Run with:  streamlit run streamlit_app.py"""

import json

import streamlit as st

from checks import DEFAULT_THRESHOLDS, HealthChecker, build_html_report, build_text_report

st.set_page_config(page_title="PC Health Check", page_icon="🖥️", layout="wide")

if "data" not in st.session_state:
    st.session_state["data"] = None

st.title("🖥️ PC Health Check")
st.markdown(
    "Run a health check on **the machine this app runs on** and view system, CPU, memory, "
    "disk, battery and process details, plus GPU, Windows Update status and recent "
    "critical Event Log entries on Windows."
)

# --- Settings ---
with st.sidebar:
    st.header("Settings")
    quick = st.checkbox(
        "Quick mode",
        help="Skip the slow Windows checks (GPU, Windows Update, Event Log).",
    )
    st.subheader("Warning thresholds (%)")
    thresholds = {
        key: st.slider(key.capitalize(), 50, 100, int(value))
        for key, value in DEFAULT_THRESHOLDS.items()
    }

if st.button("Run Health Check", type="primary"):
    with st.spinner("Collecting system information, this can take up to a minute..."):
        checker = HealthChecker(thresholds=thresholds, include_windows_checks=not quick)
        st.session_state["data"] = checker.run_check()

data = st.session_state["data"]
if not data:
    st.info("Click **Run Health Check** to generate a report.")
    st.stop()

si = data["system_info"]
ci = data["cpu_info"]
mi = data["memory_info"]

# --- Summary ---
if data.get("issues_found"):
    st.warning(f"Health check completed at {si['timestamp']}: some issues need attention.")
else:
    st.success(f"✅ Health check completed at {si['timestamp']}: no major issues.")

m1, m2, m3, m4 = st.columns(4)
m1.metric("CPU", f"{ci['cpu_usage_percent']}%")
m2.metric("Memory", f"{mi['percent']}%", help=f"{mi['used_gb']} / {mi['total_gb']} GB")
if data["disk_info"]:
    fullest = max(data["disk_info"], key=lambda p: p["percent"])
    m3.metric("Fullest disk", f"{fullest['percent']}%", help=fullest["mountpoint"])
m4.metric("Uptime", si.get("uptime", "-"))

c1, c2, c3 = st.columns(3)
c1.download_button(
    "⬇️ Download JSON", json.dumps(data, indent=2).encode("utf-8"),
    file_name="pc-health-report.json", mime="application/json",
)
c2.download_button(
    "⬇️ Download HTML", build_html_report(data).encode("utf-8"),
    file_name="pc-health-report.html", mime="text/html",
)
c3.download_button(
    "⬇️ Download text", build_text_report(data).encode("utf-8"),
    file_name="pc-health-report.txt", mime="text/plain",
)

# --- Detail tabs ---
tab_names = ["Recommendations", "System", "CPU", "Memory", "Disk", "Processes"]
if data.get("battery_info", {}).get("present"):
    tab_names.append("Battery")
windows_tabs = [name for key, name in
                (("gpu_info", "GPU"), ("windows_update", "Windows Update"), ("event_logs", "Event Logs"))
                if key in data]
tabs = dict(zip(tab_names + windows_tabs, st.tabs(tab_names + windows_tabs)))

with tabs["Recommendations"]:
    for rec in data["recommendations"]:
        st.write(f"- {rec}")

with tabs["System"]:
    st.table([{"Property": k.replace("_", " ").title(), "Value": str(v)} for k, v in si.items()])

with tabs["CPU"]:
    st.metric("CPU Usage", f"{ci['cpu_usage_percent']}%")
    st.progress(min(ci["cpu_usage_percent"] / 100, 1.0))
    details = f"**Physical cores:** {ci['physical_cores']}  |  **Total cores:** {ci['total_cores']}"
    if ci.get("frequency_mhz"):
        details += f"  |  **Frequency:** {ci['frequency_mhz']} MHz"
    if ci.get("load_average"):
        details += f"  |  **Load average:** {', '.join(map(str, ci['load_average']))}"
    st.write(details)

with tabs["Memory"]:
    st.metric("Usage", f"{mi['percent']}%")
    st.progress(min(mi["percent"] / 100, 1.0))
    st.write(
        f"**Total:** {mi['total_gb']} GB  |  **Used:** {mi['used_gb']} GB  |  "
        f"**Available:** {mi['available_gb']} GB"
    )
    if mi.get("swap_total_gb"):
        st.write(f"**Swap:** {mi['swap_used_gb']} / {mi['swap_total_gb']} GB ({mi['swap_percent']}%)")

with tabs["Disk"]:
    if data["disk_info"]:
        for p in data["disk_info"]:
            st.write(f"**{p['mountpoint']}** ({p['device']}, {p['fstype']}): "
                     f"{p['used_gb']} / {p['total_gb']} GB used, {p['free_gb']} GB free")
            st.progress(min(p["percent"] / 100, 1.0))
    else:
        st.info("No accessible disks found.")

with tabs["Processes"]:
    st.caption("Top processes by memory use")
    if data.get("top_processes"):
        st.table(data["top_processes"])
    else:
        st.info("No process information available.")

if "Battery" in tabs:
    with tabs["Battery"]:
        b = data["battery_info"]
        st.metric("Charge", f"{b['percent']}%")
        st.write(f"**Plugged in:** {'Yes' if b['plugged_in'] else 'No'}")
        if b.get("time_left"):
            st.write(f"**Time left:** {b['time_left']}")

if "GPU" in tabs:
    with tabs["GPU"]:
        gpu_info = data["gpu_info"]
        if gpu_info.get("supported"):
            if gpu_info.get("gpus"):
                st.table(gpu_info["gpus"])
            else:
                st.info("No GPU info returned.")
        else:
            st.warning(gpu_info.get("message", "GPU info not available."))

if "Windows Update" in tabs:
    with tabs["Windows Update"]:
        wu = data["windows_update"]
        if wu.get("supported"):
            pending = wu.get("pending_updates")
            st.write(f"**Pending updates:** {pending if pending is not None else 'Unknown'}")
            last = wu.get("last_installed_update")
            if last:
                st.write("**Last installed update:**")
                st.json(last)
            else:
                st.info("No last update information available.")
            for n in wu.get("notes") or []:
                st.caption(n)
        else:
            st.warning(wu.get("message", "Windows Update info not available."))

if "Event Logs" in tabs:
    with tabs["Event Logs"]:
        ev = data["event_logs"]
        if ev.get("supported"):
            if ev.get("events"):
                st.dataframe(ev["events"])
            else:
                st.info("No critical/error events found in the last 24 hours.")
        else:
            st.warning(ev.get("message", "Event log info not available."))
