p = r"C:\Users\mujica\flame-lab\ci\build_all.py"
s = open(p, encoding="utf-8").read()
old = '''        problems = []
        for k, e in enumerate(p["edits"]):
            rep = [x.strip() for x in e["replace"].split("\\n")] if e["replace"] != "" else []
            runs = [i for i in range(len(block) - len(rep) + 1) if rep and block[i:i + len(rep)] == rep]'''
new = '''        problems = []
        nl = lambda x: re.sub(r":[A-Za-z_0-9]+", ":L", x)          # baksmali renames labels (:p2_off -> :cond_3)
        blockn = [nl(x) for x in block]
        for k, e in enumerate(p["edits"]):
            rep = [nl(x.strip()) for x in e["replace"].split("\\n") if x.strip() and not x.strip().startswith(":")] if e["replace"] != "" else []
            runs = [i for i in range(len(blockn) - len(rep) + 1) if rep and blockn[i:i + len(rep)] == rep]'''
assert old in s; s = s.replace(old, new)
open(p, "w", encoding="utf-8", newline="\n").write(s)
import ast; ast.parse(s); print("ok")
