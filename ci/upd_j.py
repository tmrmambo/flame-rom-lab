d = r"C:\Users\mujica\flame-lab\analysis\DECISIONS.md"
t = open(d, encoding="utf-8").read()
if "Update 2026-12-03 j" not in t:
    t += """

## Update 2026-12-03 j (OWNER)
- vbmeta: OK to flash with verification disabled (bootloader is unlocked). The flash step must say so explicitly.
- Repository stays PUBLIC (owner: the firmware is publicly downloadable anyway). The original APKs still travel as 1-day CI artifacts; do not commit APKs, keys\\ or images.
- Sweep CI job (run 47095230607) was started with a slow regex set (re.I + a leading [a-z0-9.-]+ class: 13x slower than needed, measured locally on HTMLViewer classes3.dex: 3.5 s vs 0.27 s, same 38 matches) and no checkpointing: when the 150-minute job limit hits, everything is lost. Replaced by lower-case-first matching, a skip list for Google apps (analysis\\sweep_skip.txt, 47 dirs), per-250-file flushes, a time budget and an unconditional tar.
"""
    open(d, "w", encoding="utf-8", newline="\n").write(t)
print("ok")
