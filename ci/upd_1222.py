p = r"C:\Users\mujica\flame-lab\analysis\DECISIONS.md"
t = open(p, encoding="utf-8").read()
if "Update 2026-12-22" not in t:
    t += """

## Update 2026-12-22 (owner: merge O01, fix "Install via USB")
- com.miui.securitycenter.json: O01 (AdbInstallVerifyActivity.onCreate -> the 'eea' region local-approve path) merged into the MAIN spec. Now 34 patches total. Rebuilt + signed: out\\build\\com.miui.securitycenter.apk, sha256 d2f2416ba990b12b611f9a55f056b6a0fee71b735679f33fb3185085e1708107, 98,845,481 bytes. Re-verified: all 34 patches present in the output, dex class counts unchanged. com.miui.securitycenter.optional.json is now redundant (kept for the record only; do not apply twice).
- Effect: "Install via USB" (Developer options) can be turned on offline, without a Xiaomi account/server. Still not touched: AdbInstallActivity (parse) and guardprovider's install verification.
- Still not run: ART bytecode verification, any phone test, any image write-back for this package (it lives on an EROFS partition, unlike the htmlviewer pilot).
"""
    open(p, "w", encoding="utf-8", newline="\n").write(t)
print("ok")
