import os, sys, zipfile, tempfile, importlib.util
R = r"C:\Users\mujica\flame-lab"
sys.argv = ["x", R, os.path.join(R, "tmp_sweep_test")]
spec = importlib.util.spec_from_file_location("sw", os.path.join(R, "ci", "sweep_scan.py")); sw = importlib.util.module_from_spec(spec); spec.loader.exec_module(sw)
d = tempfile.mkdtemp(dir=R)
# fake apk: dex with ascii keywords, arsc with utf-16 chinese + ascii, manifest-ish
z = zipfile.ZipFile(os.path.join(d, "t.apk"), "w")
z.writestr("classes.dex", b"dex\n035\x00junk com.tencent.mm.opensdk and AntiFraudManager and http://x.gov.cn/ and silent_install and " + "反诈".encode("utf-8") + b" end")
z.writestr("resources.arsc", "国家反诈中心 实名认证".encode("utf-16le") + b"\x00\x00" + "a n t i f r a u d".replace(" ", "\x00").encode("latin1"))
z.writestr("res/raw/x.json", b'{"u":"https://www.cac.gov.cn/a","k":"cloudcontrol"}')
z.writestr("res/drawable/a.png", b"anti_fraud should be skipped")
z.close()
open(os.path.join(d, "r.rc"), "w").write("service foo /vendor/bin/foo\n  user root\n  class main\n  disabled\n")
for f in ("t.apk", "r.rc"):
    p, res = sw.process(os.path.join(d, f))
    print(f, res["kind"], res["members"])
    for h in res["hits"]: print("   ", h[0], h[1], h[2], h[3], "|", h[4][:60])
import shutil; shutil.rmtree(d)
