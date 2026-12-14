import csv
import json
import re
import subprocess
from pathlib import Path
from datetime import datetime

NS = "rfds-validation"
OUTPUT = Path("validation/kubernetes_cpu_extended.csv")

def run(args, input_text=None):
    return subprocess.run(
        args, input=input_text, check=True,
        capture_output=True, text=True
    ).stdout

fields = [
    "job", "work_units", "repeat",
    "cpu_millicores", "memory_mib",
    "compute_seconds", "container_seconds",
    "node", "started_at", "finished_at"
]

existing = set()
if OUTPUT.exists():
    with OUTPUT.open(newline="") as f:
        existing = {r["job"] for r in csv.DictReader(f)}

with OUTPUT.open("a", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=fields)

    if OUTPUT.stat().st_size == 0:
        writer.writeheader()

    for units in (1_000_000, 3_000_000, 6_000_000):
        for repeat in (1, 2, 3):
            name = f"cpu3-{units}-m750-r{repeat}"

            if name in existing:
                continue

            code = (
                "import hashlib,time\n"
                f"n={units}\n"
                "digest=b'rfds'\n"
                "start=time.perf_counter()\n"
                "for i in range(n):\n"
                " digest=hashlib.sha256(digest+i.to_bytes(4,'little')).digest()\n"
                "print(f'COMPUTE_SECONDS={time.perf_counter()-start:.6f}')\n"
            )

            manifest = {
                "apiVersion": "batch/v1",
                "kind": "Job",
                "metadata": {"name": name, "namespace": NS},
                "spec": {
                    "backoffLimit": 0,
                    "template": {
                        "spec": {
                            "restartPolicy": "Never",
                            "containers": [{
                                "name": "benchmark",
                                "image": "python:3.12-slim",
                                "command": ["python", "-c", code],
                                "resources": {
                                    "requests": {"cpu": "750m", "memory": "128Mi"},
                                    "limits": {"cpu": "750m", "memory": "256Mi"}
                                }
                            }]
                        }
                    }
                }
            }

            print(f"\nRunning {name}...", flush=True)
            run(["kubectl", "apply", "-f", "-"], json.dumps(manifest))

            run([
                "kubectl", "wait", "--for=condition=complete",
                f"job/{name}", "-n", NS, "--timeout=240s"
            ])

            logs = run(["kubectl", "logs", "-n", NS, f"job/{name}"])
            match = re.search(r"COMPUTE_SECONDS=([0-9.]+)", logs)
            if not match:
                raise RuntimeError(f"Missing runtime: {name}")

            pods = json.loads(run([
                "kubectl", "get", "pods", "-n", NS,
                "-l", f"job-name={name}", "-o", "json"
            ]))["items"]

            pod = pods[0]
            terminated = pod["status"]["containerStatuses"][0]["state"]["terminated"]
            started = terminated["startedAt"]
            finished = terminated["finishedAt"]

            start_dt = datetime.fromisoformat(started.replace("Z", "+00:00"))
            finish_dt = datetime.fromisoformat(finished.replace("Z", "+00:00"))

            writer.writerow({
                "job": name,
                "work_units": units,
                "repeat": repeat,
                "cpu_millicores": 750,
                "memory_mib": 128,
                "compute_seconds": float(match.group(1)),
                "container_seconds": (finish_dt - start_dt).total_seconds(),
                "node": pod["spec"].get("nodeName", ""),
                "started_at": started,
                "finished_at": finished
            })
            f.flush()

            print(f"Runtime: {float(match.group(1)):.3f}s", flush=True)

print("\n750m tests completed.")
