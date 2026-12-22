#!/usr/bin/env python3
"""只读防御检测：检查设备上是否存在无障碍/覆盖层滥用特征（adb 只读查询）。"""
import subprocess, sys

def sh(dev, *args):
    try:
        return subprocess.run(["adb", "-s", dev, "shell", *args], capture_output=True, text=True, timeout=15).stdout
    except Exception as e:
        return ""

def main(dev):
    print("== enabled_accessibility_services ==")
    print(sh(dev, "settings", "get", "secure", "enabled_accessibility_services").strip())
    print("== accessibility_enabled ==")
    print(sh(dev, "settings", "get", "secure", "accessibility_enabled").strip())
    print("== SAW/overlay windows ==")
    out = sh(dev, "dumpsys", "window", "windows")
    for line in out.splitlines():
        if ("SYSTEM_ALERT" in line or "APPLICATION_OVERLAY" in line or "TYPE_ACCESSIBILITY_OVERLAY" in line):
            print(line.strip()[:200])
    print("== device admin / accessibility services (packages) ==")
    print(sh(dev, "dumpsys", "device_policy").strip()[:2000])
    print("== recent ANR / input timeout ==")
    log = sh(dev, "logcat", "-d", "-t", "300")
    for line in log.splitlines():
        if "ANR in" in line or "Input dispatching timed out" in line or "Dropping untrusted touch" in line:
            print(line.strip()[:200])

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("usage: check_a11y_abuse.py <adb-serial>"); sys.exit(1)
    main(sys.argv[1])