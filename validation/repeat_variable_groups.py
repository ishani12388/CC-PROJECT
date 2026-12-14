import csv
import json
import re
import subprocess
from datetime import datetime

NS = "rfds-validation"
OUTPUT = "validation/kubernetes_cpu_extended.csv"

def run(args, input_text=None):
    p = subprocess.run(
        args, input=input_text, capture_output=True, text=True
    )
    if p.returncode:
        print(p.stdout)
        print(p.stderr)
        raise RuntimeError(f"Command failed: {args}")
    return p.stdout

# The ten configurations whose initial CV exceeded 5%.
groups = [
    (250, 500_000),
    (250, 2_000_000),
    (250, 8_000_000),
    (250, 12_000_000),
    (500, 500_000),
    (750, 500_000),
    (750, 2_000_000),
    (750, 4_000_000),
    (750, 8_000_000),
    (750, 12_000_000),
]

fields = [
    "job", "work_units", "repeat", "cpu_millicores",
    "memory_mib", "compute_seconds", "container_seconds",
    "node", "started_at", "finished_at"
]

with open(OUTPUT, newline="") as f:
    existing = {r["job"] for r in csv.DictReader(f)}

with open(OUTPUT, "a", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=fields)

    for cpu, units in groups:
        for repeat in (4, 5, 6):
            name = f"cpu5-{units}-m{cpu}-r{repeat}"

            if name in existing:
                print(f"Already saved, skipping {name}")
                continue

            code = (
                "import hashlib,time\n"
                f"n={units}\n"
                "digest=b'rfds'\n"
                "start=time.perf_counter()\n"
                "for i in range(n):\n"
                "    digest=hashlib.sha256("
                "digest+i.to_bytes(4,'little')).digest()\n"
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
                                    "requests": {
                                        "cpu": f"{cpu}m",
                                        "memory": "128Mi"
                                    },
                                    "limits": {
                                        "cpu": f"{cpu}m",
                                        "memory": "256Mi"
                                    }
                                }
                            }]
                        }
                    }
                }
            }

            print(f"\nRunning {name}...", flush=True)

            run([
                "kubectl", "delete", "job", name,
                "-n", NS, "--ignore-not-found"
            ])

            run(
                ["kubectl", "apply", "-f", "-"],
                json.dumps(manifest)
            )

            run([
                "kubectl", "wait", "--for=condition=complete",
                f"job/{name}", "-n", NS, "--timeout=300s"
            ])

            logs = run([
                "kubectl", "logs", "-n", NS, f"job/{name}"
            ])

            match = re.search(r"COMPUTE_SECONDS=([0-9.]+)", logs)
            if not match:
                raise RuntimeError(f"Missing measurement: {name}")

            pods = json.loads(run([
                "kubectl", "get", "pods", "-n", NS,
                "-l", f"job-name={name}", "-o", "json"
            ]))["items"]

            pod = pods[0]
            terminated = pod["status"]["containerStatuses"][0][
                "state"
            ]["terminated"]

            started = terminated["startedAt"]
            finished = terminated["finishedAt"]

            start_dt = datetime.fromisoformat(
                started.replace("Z", "+00:00")
            )
            finish_dt = datetime.fromisoformat(
                finished.replace("Z", "+00:00")
            )

            value = float(match.group(1))

            writer.writerow({
                "job": name,
                "work_units": units,
                "repeat": repeat,
                "cpu_millicores": cpu,
                "memory_mib": 128,
                "compute_seconds": value,
                "container_seconds": (finish_dt - start_dt).total_seconds(),
                "node": pod["spec"].get("nodeName", ""),
                "started_at": started,
                "finished_at": finished
            })
            f.flush()

            print(f"Runtime: {value:.3f}s", flush=True)

print("\nAdditional repetitions completed.")
