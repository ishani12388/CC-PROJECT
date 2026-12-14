import time
import uuid

from kubernetes import client, config
from kubernetes.client.rest import ApiException

from rfds_integrated import RFDSScheduler

NAMESPACE = "rfds-validation"
MAX_CONCURRENT = 3
POLL_SECONDS = 1
TIMEOUT_SECONDS = 210


def make_jobs():
    jobs = []
    for i in range(6):
        jobs.append({
            "job_id": f"rfds-batch-{i:02d}-{uuid.uuid4().hex[:6]}",
            "tenant": "tenant-A" if i % 2 == 0 else "tenant-B",
            "task_type": 1,
            "instance_num": 1,
            "plan_cpu": 100,
            "plan_mem": 0.39,
            "deadline": 120 + i * 10
        })
    return jobs


def make_k8s_job(job):
    cpu = int(job["plan_cpu"])
    memory_mi = int(round(job["plan_mem"] * 1024))

    container = client.V1Container(
        name="work",
        image="python:3.11-slim",
        image_pull_policy="IfNotPresent",
        command=[
            "python", "-c",
            "import hashlib; x=b'x'; "
            "[(hashlib.sha256(x).digest()) for _ in range(10000)]"
        ],
        resources=client.V1ResourceRequirements(
            requests={"cpu": f"{cpu}m", "memory": f"{memory_mi}Mi"},
            limits={"cpu": f"{cpu}m", "memory": f"{memory_mi}Mi"}
        )
    )

    return client.V1Job(
        metadata=client.V1ObjectMeta(
            name=job["job_id"],
            namespace=NAMESPACE,
            labels={
                "managed-by": "rfds",
                "rfds-tenant": job["tenant"].lower()
            }
        ),
        spec=client.V1JobSpec(
            backoff_limit=0,
            active_deadline_seconds=180,
            template=client.V1PodTemplateSpec(
                metadata=client.V1ObjectMeta(
                    labels={"app": "rfds"}
                ),
                spec=client.V1PodSpec(
                    restart_policy="Never",
                    containers=[container]
                )
            )
        )
    )


def main():
    config.load_kube_config()
    batch = client.BatchV1Api()

    scheduler = RFDSScheduler()
    pending = make_jobs()
    running = {}
    completed = set()
    submitted = set()
    rejected = 0
    deferred = 0
    start = time.time()

    print("Starting RFDS concurrent dispatch")
    print("Workload:", len(pending), "jobs")
    print("Maximum concurrent jobs:", MAX_CONCURRENT)

    try:
        while pending or running:
            now = time.time() - start

            # Monitor submitted jobs and release reservations once.
            for name, job in list(running.items()):
                current = batch.read_namespaced_job(name, NAMESPACE)

                if current.status.succeeded:
                    print(name, "COMPLETE")
                    scheduler.release_usage(
                        job["tenant"], job["plan_cpu"], job["plan_mem"]
                    )
                    completed.add(name)
                    del running[name]

                elif current.status.failed:
                    print(name, "FAILED")
                    scheduler.release_usage(
                        job["tenant"], job["plan_cpu"], job["plan_mem"]
                    )
                    del running[name]

                elif now > TIMEOUT_SECONDS:
                    print(name, "TIMED OUT; deleting this RFDS job")
                    batch.delete_namespaced_job(
                        name, NAMESPACE,
                        propagation_policy="Foreground"
                    )
                    scheduler.release_usage(
                        job["tenant"], job["plan_cpu"], job["plan_mem"]
                    )
                    del running[name]

            # Fill available execution slots.
            while pending and len(running) < MAX_CONCURRENT:
                pending.sort(key=lambda j: (
                    scheduler.fairness_share(j["tenant"]),
                    j["deadline"]
                ))

                job = pending[0]
                results, admitted = scheduler.schedule([job])
                result = results[0]

                if result["decision"] == "DEFER":
                    deferred += 1
                    print(job["job_id"], "DEFER:", result["reason"])
                    break

                pending.pop(0)

                if result["decision"] != "ADMIT":
                    rejected += 1
                    print(job["job_id"], "REJECT:", result["reason"])
                    continue

                try:
                    batch.create_namespaced_job(
                        NAMESPACE, make_k8s_job(job)
                    )
                    running[job["job_id"]] = job
                    submitted.add(job["job_id"])
                    print(
                        job["job_id"], "SUBMITTED",
                        "| tenant:", job["tenant"],
                        "| risk:", result["risk"]
                    )
                except ApiException:
                    scheduler.release_usage(
                        job["tenant"], job["plan_cpu"], job["plan_mem"]
                    )
                    raise

            if pending or running:
                time.sleep(POLL_SECONDS)

    except KeyboardInterrupt:
        print("Interrupted. Releasing tracked reservations.")
        for name, job in list(running.items()):
            try:
                batch.delete_namespaced_job(
                    name, NAMESPACE,
                    propagation_policy="Foreground"
                )
            except ApiException:
                pass
            scheduler.release_usage(
                job["tenant"], job["plan_cpu"], job["plan_mem"]
            )
        raise

    print("\n===== RFDS CONCURRENT RESULTS =====")
    print("Submitted:", len(submitted))
    print("Completed:", len(completed))
    print("Rejected:", rejected)
    print("Deferred:", deferred)
    print("Still running:", len(running))
    print("Tenant usage after completion:", scheduler.tenant_usage)


if __name__ == "__main__":
    main()
