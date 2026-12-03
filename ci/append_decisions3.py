p = r"C:\Users\mujica\flame-lab\analysis\DECISIONS.md"
t = open(p, encoding="utf-8").read()
if "Selection principles (owner 2026-12-03" not in t:
    t += """

## Selection principles (owner 2026-12-03, authoritative; supersede 'no one depends on it' as a reason to delete)
A component is removed / silenced only if it meets at least one of:
 P1 CLOUD / REMOTE CONTROL: lets the vendor remotely control or reconfigure the device (not only performance cloud control) and cannot be uninstalled by the user.
 P2 ADS: system-embedded advertising components.
 P3 MONITORING: components that watch the user or the device and report it (examples named by owner: installer that force-uploads package names, audio monitoring).
 P4 SENSITIVE REPORTING: private vendor components that send device / user data home.
NEUTRAL components (network-capable but not dependent on vendor system components and not reporting sensitive data) are KEPT in the daily build.
HARD CONSTRAINT: never remove or break the system permission manager (com.lbe.security.miui and the Security Center parts that serve app-permission control, plus guardprovider's install verification). Security Center components are silenced, not deleted.
TWO BUILDS: (1) DAILY = remove only what meets P1-P4; keep functional apps. (2) MINIMAL = DAILY plus the tier-B/C functional apps and other non-essential vendor apps.
Per-package classification to use from now on: REMOTE-CONTROL / ADS / MONITOR / SENSITIVE-REPORT / NEUTRAL-NET / OFFLINE, with the evidence for the class.
"""
    open(p, "w", encoding="utf-8", newline="\n").write(t)
print("ok")
