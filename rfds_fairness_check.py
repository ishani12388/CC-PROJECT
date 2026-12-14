from collections import Counter

from rfds_integrated import RFDSScheduler

scheduler = RFDSScheduler()

jobs = []
for i in range(12):
    jobs.append({
        "job_id": f"fair-{i:02d}",
        "tenant": "tenant-A" if i % 2 == 0 else "tenant-B",
        "task_type": 1,
        "instance_num": 1,
        "plan_cpu": 100,
        "plan_mem": 0.39,
        "deadline": 120
    })

results, admitted = scheduler.schedule(jobs)

counts = Counter(item["tenant"] for item in admitted)
shares = [counts["tenant-A"], counts["tenant-B"]]

total = sum(shares)
jain = (
    total ** 2 / (len(shares) * sum(x * x for x in shares))
    if sum(x * x for x in shares) else 0
)

print("===== MULTI-TENANT FAIRNESS =====")
print("Total jobs:", len(jobs))
print("Admitted:", len(admitted))
print("Tenant A admitted:", shares[0])
print("Tenant B admitted:", shares[1])
print("Jain fairness index:", round(jain, 4))
print("Decisions:", Counter(r["decision"] for r in results))

for job in admitted:
    scheduler.release_usage(
        job["tenant"],
        100,
        0.39
    )

print("Remaining resource reservations:", scheduler.tenant_usage)
