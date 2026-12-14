c = open("rfds.py").read()
c = c.replace('}[policy]', ',\n       "nofair": lambda j: (now + j["est"] > j["due"], j["due"]),\n       "nofeas": lambda j: (used[j["tenant"]], j["due"])}[policy]')
open("ablation.py", "w").write(c)
