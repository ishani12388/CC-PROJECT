c = open("rfds.py").read()
c = c.replace('}[policy]', ',\n       "risk": lambda j: (now + j["est"] * q > j["due"], used[j["tenant"]], j["due"])}[policy]')
c = c.replace('used = {"a": 0, "b": 0}\n', 'used = {"a": 0, "b": 0}\nh = random.Random(999)\nq = sorted(h.uniform(0.6, 1.6) for _ in range(200))[159]\n')
open("risk.py", "w").write(c)
