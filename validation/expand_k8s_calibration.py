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

with OUTPUT.open("w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=fields)
    writer.writeheader()

    for cpu in (250, 500, 1000):
        for units in (1_000_000, 3_000_000, 6_000_000):
            for repeat in (1, 2, 3):
                name = f"cpu2-{units}-m{cpu}-r{repeat}"

                code = (
                    "import hashlib,time\n"
                    f"n={units}\n"
                    "digest=b'rfds'\n"
                    "start=time.perf_counter()\n"
                    "for i in range(n):\n"
                    "    digest=hashlib.sha256("
                    "digest+i.to_bytes(4,'little')).digest()\n"
                    "elapsed=time.perf_counter()-start\n"
                    "print(f'COMPUTE_SECONDS={elapsed:.6f}')\n"
                    "print(f'CHECKSUM={digest.hex()}')\n"
                )

                manifest = {
                    "apiVersion": "batch/v1",
                    "kind": "Job",
                    "metadata": {
                        "name": name,
                        "namespace": NS
                    },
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

                print(f"Running {name}...", flush=True)

                run(["kubectl", "delete", "job", name,
                     "-n", NS, "--ignore-not-found"])

                run(["kubectl", "apply", "-f", "-"],
                    json.dumps(manifest))

                run([
                    "kubectl", "wait",
                    "--for=condition=complete",
                    f"job/{name}", "-n", NS,
                    "--timeout=240s"
                ])

                logs = run([
                    "kubectl", "logs", "-n", NS, f"job/{name}"
                ])

                match = re.search(
                    r"COMPUTE_SECONDS=([0-9.]+)", logs
                )
                if not match:
                    raise RuntimeError(f"No runtime measurement: {name}")

                compute = float(match.group(1))

                pods = json.loads(run([
                    "kubectl", "get", "pods", "-n", NS,
                    "-l", f"job-name={name}", "-o", "json"
                ]))["items"]

                pod = pods[0]
                status = pod["status"]["containerStatuses"][0]
                terminated = status["state"]["terminated"]

                started = terminated["startedAt"]
                finished = terminated["finishedAt"]

                start_dt = datetime.fromisoformat(
                    started.replace("Z", "+00:00")
                )
                finish_dt = datetime.fromisoformat(
                    finished.replace("Z", "+00:00")
                )

                row = {
                    "job": name,
                    "work_units": units,
                    "repeat": repeat,
                    "cpu_millicores": cpu,
                    "memory_mib": 128,
                    "compute_seconds": compute,
                    "container_seconds": (
                        finish_dt - start_dt
                    ).total_seconds(),
                    "node": pod["spec"].get("nodeName", ""),
                    "started_at": started,
                    "finished_at": finished
                }

                writer.writerow(row)
                f.flush()

                print(
                    f"CPU={cpu}m | Work={units:,} | "
                    f"Runtime={compute:.3f}s",
                    flush=True
                )

print(f"\nCompleted. Dataset saved to {OUTPUT}")
