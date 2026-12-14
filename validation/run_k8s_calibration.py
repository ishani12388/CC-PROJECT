import csv
import json
import re
import subprocess
from datetime import datetime
from pathlib import Path

NAMESPACE = "rfds-validation"
OUTPUT = Path("validation/kubernetes_cpu_calibration.csv")

def run(command, **kwargs):
    return subprocess.run(
        command, check=True, capture_output=True,
        text=True, **kwargs
    ).stdout

with OUTPUT.open("w", newline="") as f:
    fields = [
        "job", "work_units", "repeat",
        "compute_seconds", "container_seconds",
        "cpu_request", "memory_request",
        "node", "started_at", "finished_at"
    ]
    writer = csv.DictWriter(f, fieldnames=fields)
    writer.writeheader()

    for units in (1_000_000, 3_000_000, 6_000_000):
        for repeat in (1, 2):
            name = f"sha256-{units}-r{repeat}"

            code = (
                "import hashlib,time\n"
                f"n={units}\n"
                "digest=b'rfds'\n"
                "start=time.perf_counter()\n"
                "for i in range(n):\n"
                "    digest=hashlib.sha256("
                "digest+i.to_bytes(4,'little')).digest()\n"
                "elapsed=time.perf_counter()-start\n"
                "print(f'WORK_UNITS={n}')\n"
                "print(f'COMPUTE_SECONDS={elapsed:.6f}')\n"
                "print(f'CHECKSUM={digest.hex()}')\n"
            )

            manifest = f"""
apiVersion: batch/v1
kind: Job
metadata:
  name: {name}
  namespace: {NAMESPACE}
spec:
  backoffLimit: 0
  template:
    metadata:
      labels:
        app: rfds-k8s-benchmark
    spec:
      restartPolicy: Never
      containers:
      - name: benchmark
        image: python:3.12-slim
        imagePullPolicy: IfNotPresent
        command: {json.dumps(["python", "-c", code])}
        resources:
          requests:
            cpu: 500m
            memory: 128Mi
          limits:
            cpu: 500m
            memory: 256Mi
"""

            print(f"\nRunning {name}...", flush=True)
            run(
                ["kubectl", "apply", "-f", "-"],
                input=manifest
            )

            run([
                "kubectl", "wait",
                "--for=condition=complete",
                f"job/{name}",
                "-n", NAMESPACE,
                "--timeout=180s"
            ])

            logs = run([
                "kubectl", "logs",
                "-n", NAMESPACE,
                f"job/{name}"
            ])

            match = re.search(
                r"COMPUTE_SECONDS=([0-9.]+)", logs
            )
            if not match:
                raise RuntimeError(f"Missing computation time: {name}")

            compute_seconds = float(match.group(1))

            pods = json.loads(run([
                "kubectl", "get", "pods",
                "-n", NAMESPACE,
                "-l", f"job-name={name}",
                "-o", "json"
            ]))["items"]

            if not pods:
                raise RuntimeError(f"No Pod found: {name}")

            pod = pods[0]
            statuses = pod["status"].get("containerStatuses", [])
            terminated = statuses[0]["state"].get("terminated", {})

            started = terminated.get("startedAt")
            finished = terminated.get("finishedAt")

            if not started or not finished:
                raise RuntimeError(f"Missing timestamps: {name}")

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
                "compute_seconds": compute_seconds,
                "container_seconds": (
                    finish_dt - start_dt
                ).total_seconds(),
                "cpu_request": "500m",
                "memory_request": "128Mi",
                "node": pod["spec"].get("nodeName", ""),
                "started_at": started,
                "finished_at": finished
            }

            writer.writerow(row)
            f.flush()

            print(
                f'Work={units:,} | '
                f'Compute={compute_seconds:.3f}s | '
                f'Container={row["container_seconds"]:.3f}s',
                flush=True
            )

print(f"\nCalibration completed. Saved: {OUTPUT}")
