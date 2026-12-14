import streamlit as st
import pandas as pd
from rfds_integrated import RFDSScheduler

st.set_page_config(page_title="RFDS Dashboard", page_icon="⚡", layout="wide")

st.title("⚡ RFDS Scheduler Dashboard")
st.caption("Resource Fairness and Deadline-aware Scheduling")

if "scheduler" not in st.session_state:
    st.session_state.scheduler = RFDSScheduler()

if "history" not in st.session_state:
    st.session_state.history = []

scheduler = st.session_state.scheduler

st.sidebar.title("System Status")
st.sidebar.success("RFDS Scheduler Ready")
st.sidebar.write("CPU capacity: 4000m")
st.sidebar.write("Memory capacity: 5.32 GiB")
st.sidebar.write("Kubernetes: rfds-validation")

st.subheader("Submit New Job")

with st.form("job"):
    col1, col2 = st.columns(2)

    with col1:
        job_id = st.text_input("Job ID", "DEMO-001")
        tenant = st.selectbox("Tenant", ["tenant-A", "tenant-B"])
        task_type = st.number_input("Task type", min_value=0, value=1)
        instances = st.number_input("Instances", min_value=1, value=10)

    with col2:
        deadline = st.number_input("Deadline (seconds)", min_value=1, value=300)
        cpu = st.number_input("CPU (millicores)", min_value=1, value=100)
        memory = st.number_input("Memory (GiB)", min_value=0.01, value=0.39)

    submit = st.form_submit_button("Schedule Job")

if submit:
    job = {
        "job_id": job_id,
        "tenant": tenant,
        "task_type": task_type,
        "instance_num": int(instances),
        "plan_cpu": float(cpu),
        "plan_mem": float(memory),
        "deadline": float(deadline)
    }

    try:
        results, admitted = scheduler.schedule([job], now=0)
        result = results[0]
        st.session_state.history.insert(0, result)

        st.subheader("Scheduling Decision")
        if result["decision"] == "ADMIT":
            st.success("ADMITTED")
        elif result["decision"] == "DEFER":
            st.warning("DEFERRED")
        else:
            st.error("REJECTED")

        st.write(result["reason"])

        a, b, c = st.columns(3)
        a.metric("P50 Runtime", f'{result["p50"]:.2f} sec')
        b.metric("P80 Runtime", f'{result["p80"]:.2f} sec')
        c.metric("P90 Runtime", f'{result["p90"]:.2f} sec')

        a, b, c = st.columns(3)
        a.metric("Risk", result["risk"])
        b.metric("Deadline Slack", f'{result["slack"]:.1f} sec')
        c.metric("Fairness Share", f'{result["fairness"]:.3f}')

    except Exception as e:
        st.error(f"Scheduling error: {e}")

st.divider()
st.subheader("Scheduling History")

if st.session_state.history:
    st.dataframe(pd.DataFrame(st.session_state.history), use_container_width=True)
else:
    st.info("No jobs submitted yet.")

if st.button("Reset Demo"):
    st.session_state.scheduler = RFDSScheduler()
    st.session_state.history = []
    st.rerun()

st.divider()
st.subheader("Live Kubernetes Cluster")

try:
    from kubernetes import client, config
    config.load_kube_config()

    core = client.CoreV1Api()
    batch = client.BatchV1Api()

    nodes = core.list_node().items
    pods = core.list_namespaced_pod("rfds-validation").items
    jobs = batch.list_namespaced_job("rfds-validation").items

    ready = sum(
        any(c.type == "Ready" and c.status == "True"
            for c in (n.status.conditions or []))
        for n in nodes
    )

    running = sum(p.status.phase == "Running" for p in pods)
    completed = sum((j.status.succeeded or 0) > 0 for j in jobs)
    failed = sum((j.status.failed or 0) > 0 for j in jobs)

    a, b, c, d = st.columns(4)
    a.metric("Ready Nodes", f"{ready}/{len(nodes)}")
    b.metric("Running Pods", running)
    c.metric("Completed Jobs", completed)
    d.metric("Failed Jobs", failed)

    with st.expander("Kubernetes Job Details"):
        st.dataframe([{
            "Job": j.metadata.name,
            "Completed": j.status.succeeded or 0,
            "Failed": j.status.failed or 0,
            "Active": j.status.active or 0
        } for j in jobs], use_container_width=True)

except Exception as e:
    st.warning(f"Kubernetes connection unavailable: {e}")

st.caption("RFDS | Machine Learning | Admission Control | Fairness | Kubernetes")
