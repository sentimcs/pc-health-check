import json
import streamlit as st
from .checks import HealthChecker, build_html_report

st.set_page_config(page_title="PC Health Check", layout="wide")

if "data" not in st.session_state:
    st.session_state["data"] = None

st.title("🖥️ PC Health Check")

st.markdown(
    "Run a health check on this machine and view system, CPU, memory, disk, GPU, "
    "Windows Update status and recent critical Event Log entries."
)

checker = HealthChecker()

# --- Controls ---
col1, col2 = st.columns([1, 3])
with col1:
    if st.button("Run Health Check", type="primary"):
        st.session_state["data"] = checker.run_check()

data = st.session_state["data"]

if not data:
    st.info("Click **Run Health Check** to generate a report.")
    st.stop()

# --- Top summary / download buttons ---
st.success("✅ Health check completed.")

json_bytes = json.dumps(data, indent=2).encode("utf-8")
html_bytes = build_html_report(data).encode("utf-8")

c1, c2 = st.columns(2)
with c1:
    st.download_button(
        label="⬇️ Download JSON report",
        data=json_bytes,
        file_name="pc-health-report.json",
        mime="application/json",
    )
with c2:
    st.download_button(
        label="⬇️ Download HTML report",
        data=html_bytes,
        file_name="pc-health-report.html",
        mime="text/html",
    )

# --- Layout sections ---
sys_tab, cpu_tab, mem_tab, disk_tab, gpu_tab, wu_tab, ev_tab, rec_tab = st.tabs(
    [
        "System",
        "CPU",
        "Memory",
        "Disk",
        "GPU",
        "Windows Update",
        "Event Logs",
        "Recommendations",
    ]
)

with sys_tab:
    si = data["system_info"]
    st.subheader("System Info")
    st.json(si)

with cpu_tab:
    ci = data["cpu_info"]
    st.subheader("CPU Info")
    st.metric("CPU Usage", f"{ci['cpu_usage_percent']}%")
    st.write(
        f"**Physical cores:** {ci['physical_cores']}  |  "
        f"**Total cores:** {ci['total_cores']}"
    )

with mem_tab:
    mi = data["memory_info"]
    st.subheader("Memory Info")
    st.metric("Usage", f"{mi['percent']}%")
    st.write(
        f"**Total:** {mi['total_gb']} GB  |  "
        f"**Used:** {mi['used_gb']} GB  |  "
        f"**Available:** {mi['available_gb']} GB"
    )

with disk_tab:
    st.subheader("Disk Info")
    st.table(data["disk_info"])

with gpu_tab:
    st.subheader("GPU / Graphics")
    gpu_info = data.get("gpu_info", {})
    if gpu_info.get("supported"):
        gpus = gpu_info.get("gpus", [])
        if gpus:
            st.table(gpus)
        else:
            st.info("No GPU info returned.")
    else:
        st.warning(gpu_info.get("message", "GPU info not available."))

with wu_tab:
    st.subheader("Windows Update Status")
    wu = data.get("windows_update", {})
    if wu.get("supported"):
        pending = wu.get("pending_updates")
        st.write(f"**Pending updates:** {pending if pending is not None else 'Unknown'}")

        last = wu.get("last_installed_update")
        if last:
            st.write("**Last installed update:**")
            st.json(last)
        else:
            st.info("No last update information available.")

        notes = wu.get("notes") or []
        if notes:
            st.write("**Notes:**")
            for n in notes:
                st.write(f"- {n}")
    else:
        st.warning(wu.get("message", "Windows Update info not available."))

with ev_tab:
    st.subheader("Recent Critical / Error Events (System)")
    ev = data.get("event_logs", {})
    if ev.get("supported"):
        events = ev.get("events", [])
        if events:
            st.table(events)
        else:
            st.info("No critical/error events found in the last 24 hours.")
    else:
        st.warning(ev.get("message", "Event log info not available."))

with rec_tab:
    st.subheader("Recommendations")
    for rec in data["recommendations"]:
        st.write(f"- {rec}")
