import json, random, subprocess, sys, time

policy, seed = sys.argv[1], int(sys.argv[2])
rng = random.Random(seed)

jobs, arrival = [], 0
for i in range(12):
    est = rng.choice([20, 30, 40])
    jobs.append(dict(name=f"j{i:02}", tenant=rng.choice("ab"), arrival=arrival,
                     est=est, actual=round(est * rng.uniform(0.6, 1.6)),
                     due=arrival + round(est * rng.uniform(1.2, 2.5))))
    arrival += rng.randint(3, 9)

key = {"fcfs": lambda j: j["arrival"],
       "edf":  lambda j: j["due"],
       "lst":  lambda j: j["due"] - j["est"],
       "rfds": lambda j: (now + j["est"] > j["due"], used[j["tenant"]], j["due"]),
       "risk": lambda j: (now + j["est"] * q > j["due"], used[j["tenant"]], j["due"])}[policy]

def kubectl(*args, data=None):
    return subprocess.run(["kubectl", *args], input=data, text=True,
                          capture_output=True, check=True).stdout

def submit(j):
    container = {"name": "work", "image": "busybox:1.36",
                 "command": ["sleep", str(j["actual"])],
                 "resources": {"requests": {"cpu": "600m", "memory": "256Mi"}}}
    kubectl("apply", "-f", "-", data=json.dumps({
        "apiVersion": "batch/v1", "kind": "Job",
        "metadata": {"name": j["name"]},
        "spec": {"template": {"spec": {"restartPolicy": "Never",
                                       "containers": [container]}}}}))

kubectl("delete", "jobs", "--all", "--cascade=foreground")
start, pending, queue, running, met = time.time(), jobs[:], [], {}, 0
used = {"a": 0, "b": 0}
h = random.Random(999)
q = sorted(h.uniform(0.6, 1.6) for _ in range(200))[159]

while pending or queue or running:
    now = time.time() - start
    while pending and pending[0]["arrival"] <= now:
        queue.append(pending.pop(0))
    for item in json.loads(kubectl("get", "jobs", "-o", "json"))["items"]:
        name = item["metadata"]["name"]
        if name in running and item["status"].get("succeeded"):
            j = running.pop(name)
            ok = now <= j["due"]
            met += ok
            print(name, "tenant", j["tenant"], "finished", round(now),
                  "due", j["due"], "MET" if ok else "MISSED", flush=True)
    while queue and len(running) < 3:
        j = min(queue, key=key)
        queue.remove(j)
        used[j["tenant"]] += j["est"]
        submit(j)
        running[j["name"]] = j
    time.sleep(1)

print(f"{policy} seed={seed} met={met}/12")
