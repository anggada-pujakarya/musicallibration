"""Opens the app on an emulator at the Fold8 Wide's two screen shapes and takes pictures. Sample data only, never published."""
import re
import subprocess
import time
import xml.etree.ElementTree as ET

PKG = "net.pujakarya.musicpredictioner"


def adb(*a, out=False):
    r = subprocess.run(["adb", *a], capture_output=True, timeout=90)
    return r.stdout if out else r.returncode


def shell(cmd):
    return subprocess.run(["adb", "shell", cmd], capture_output=True, text=True, timeout=90).stdout


def snap(name):
    time.sleep(1.5)
    open(f"shots/{name}.png", "wb").write(adb("exec-out", "screencap", "-p", out=True))
    print("shot", name)


def tap(text, nth=0):
    for _ in range(4):
        shell("uiautomator dump /sdcard/u.xml")
        try:
            hits = [n.get("bounds") for n in ET.fromstring(shell("cat /sdcard/u.xml")).iter("node") if text in ((n.get("text") or "") + "|" + (n.get("content-desc") or "")).split("|")]
        except ET.ParseError:
            hits = []
        if len(hits) > nth:
            x1, y1, x2, y2 = map(int, re.findall(r"\d+", hits[nth]))
            shell(f"input tap {(x1 + x2) // 2} {(y1 + y2) // 2}")
            time.sleep(1.2)
            return True
        time.sleep(1.5)
    print("NOT FOUND:", text)
    return False


def data():
    for f in ("today", "results", "past-2026-12-28"):
        src = "results" if f == "results" else "today"
        adb("push", f".github/look/{src}.json", f"/data/local/tmp/{f}.json")
        shell(f"run-as {PKG} sh -c 'mkdir -p files/lists && cp /data/local/tmp/{f}.json files/lists/{f}.json'")


def start():
    shell(f"am force-stop {PKG}")
    shell(f"am start -W -n {PKG}/.MainActivity")
    time.sleep(6)


adb("install", "-r", "app/build/outputs/apk/debug/app-debug.apk")
shell("settings put global window_animation_scale 0; settings put global transition_animation_scale 0; settings put global animator_duration_scale 0")
shell("wm density 420")
shell("svc wifi disable; svc data disable")      # or the app replaces the sample with the real list
time.sleep(3)
for name, size in (("cover", "1080x1728"), ("inner", "2160x1620")):
    shell(f"wm size {size}")
    time.sleep(4)
    shell(f"pm clear {PKG}")
    start()
    snap(f"{name}-0-empty")
    data()
    start()
    snap(f"{name}-1-picks")
    opened = tap("Padu Lara")
    snap(f"{name}-2-detail")
    if name == "cover" and opened:
        shell("input keyevent 4")
    tap("Underground Indonesia")
    snap(f"{name}-3-lane-b")
    tap("Temuan sendiri")
    snap(f"{name}-3b-finds")
    opened = tap("Kita Lewati Berdua")
    snap(f"{name}-3c-find")
    if name == "cover" and opened:
        shell("input keyevent 4")
    tap("Top 50")
    snap(f"{name}-4-top50")
    tap("Skor")
    snap(f"{name}-5-score")
    tap("28 Des 2026")
    snap(f"{name}-6-past")
    tap("Setelan")
    snap(f"{name}-7-settings")
    tap("ID") or tap("Switch to English")
    snap(f"{name}-8-english")
    tap("Picks")
    tap("Padu Lara")
    if tap("Share card"):
        time.sleep(3)
        snap(f"{name}-9-share")
        story = shell(f"run-as {PKG} ls cache/story").split()
        if story:
            open(f"shots/{name}-story.png", "wb").write(adb("exec-out", "run-as", PKG, "cat", f"cache/story/{story[0]}", out=True))
        shell("input keyevent 4")
log = shell("logcat -d -b crash")
open("shots/crash.txt", "w").write(log or "no crashes\n")
print(log[-3000:])
