import collections

files = ["rfds_results.txt", "ablation_results.txt", "risk_results.txt"]
met = collections.defaultdict(lambda: {"a": 0, "b": 0})
tot = collections.defaultdict(lambda: {"a": 0, "b": 0})
rows, policy_runs = [], collections.defaultdict(int)

for f in files:
    pending = []
    for line in open(f):
        p = line.split()
        if not p:
            continue
        if p[0].startswith("j") and "tenant" in p:
            pending.append((p[2], p[-1] == "MET"))
        elif "met=" in line:
            pol = p[0]
            for t, ok in pending:
                tot[pol][t] += 1
                met[pol][t] += ok
            pending = []
            policy_runs[pol] += 1

def jain(x):
    return sum(x) ** 2 / (len(x) * sum(v * v for v in x))

print(f"{'policy':8} {'met':>7} {'rate':>6} {'A':>6} {'B':>6} {'Jain':>6}")
for pol in ["fcfs", "edf", "lst", "rfds", "risk", "nofair", "nofeas"]:
    if pol not in tot:
        continue
    m = sum(met[pol].values()); n = sum(tot[pol].values())
    ra = met[pol]["a"] / tot[pol]["a"]; rb = met[pol]["b"] / tot[pol]["b"]
    print(f"{pol:8} {m:>3}/{n:<3} {m/n:6.2f} {ra:6.2f} {rb:6.2f} {jain([ra, rb]):6.3f}")
