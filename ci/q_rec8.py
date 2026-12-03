import os, re
base = r"C:\Users\mujica\flame-lab\jadx_src\com.android.incallui\sources\com\android\incallui"
rg = re.compile(r"IS_INTERNATIONAL|isSupport|supportsCallRecording|global_call_recorder|unsupport|soundrecorder|AiRecord|isAiRecord|http|bindService|getExternalFilesDir|MIUI/sound_recorder|Environment\.|setOutputFile|\.mp3|OneTrack|track\(|Analytics|Stat", re.I)
for f in ("recorder\\CallRecorderManager.java", "recorder\\CallRecorder.java", "recorder\\AiRecorderWrapper.java", "recorder\\CallRecorderService.java"):
    p = os.path.join(base, f)
    print("=====", f)
    lines = open(p, encoding="utf-8", errors="replace").read().split("\n")
    n = 0
    for i, l in enumerate(lines):
        if rg.search(l) and "import " not in l:
            print(f"  {i+1}: {l.strip()[:190]}"); n += 1
            if n >= 22: break
