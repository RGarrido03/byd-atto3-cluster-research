#!/usr/bin/env python3
"""Driver-display emulator control: QEMU lifecycle, MCU scenarios, screenshots."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BUILD = ROOT / ".emulator"
OUT = BUILD / "out"
SHARE = BUILD / "share"
ROOTFS_IMG = BUILD / "rootfs.ext4"
KERNEL = OUT / "zImage"
SERIAL = BUILD / "serial.log"
QMP_SOCK = BUILD / "qmp.sock"
QMP_PID = BUILD / "qemu.pid"
QEMU_LOG = BUILD / "qemu.log"
WRITES = SHARE / "i2c_writes.log"
LIFETIME = 3600

sys.path.insert(0, str(HERE))
import scenarios  # noqa: E402


def die(msg: str, code: int = 1):
    print(f"emu: {msg}", file=sys.stderr)
    raise SystemExit(code)


def qmp_cmd(cmd: str, args=None):
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.settimeout(5)
    try:
        s.connect(str(QMP_SOCK))
        f = s.makefile("rwb", buffering=0)
        f.readline()  # greeting

        def send(obj):
            f.write((json.dumps(obj) + "\n").encode())
            while True:
                line = f.readline()
                if not line:
                    raise RuntimeError("QMP connection closed")
                msg = json.loads(line)
                if "return" in msg:
                    return msg["return"]
                if "error" in msg:
                    err = msg["error"]
                    raise RuntimeError(f"{err.get('desc', err)}")

        send({"execute": "qmp_capabilities"})
        return send({"execute": cmd, **({"arguments": args} if args is not None else {})})
    finally:
        s.close()


def qmp_quit():
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.settimeout(2)
    try:
        s.connect(str(QMP_SOCK))
        s.sendall(b'{"execute":"qmp_capabilities"}\n{"execute":"quit"}\n')
        time.sleep(0.1)
    except OSError:
        pass
    finally:
        s.close()


def read_pid():
    try:
        return int(QMP_PID.read_text().strip())
    except (OSError, ValueError):
        return None


def pid_alive(pid):
    if not pid:
        return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def running_pid():
    pid = read_pid()
    return pid if pid_alive(pid) else None


def tail(path: Path, n=60):
    try:
        lines = path.read_text(errors="replace").splitlines()
        return "\n".join(lines[-n:])
    except OSError:
        return ""


def ensure_built():
    need = [KERNEL, OUT / "emu_hw.so", OUT / "libdirectfb_emugfx.so", ROOTFS_IMG,
            BUILD / "rootfs" / "opt" / "byd-emu" / "guest-init"]
    if any(not p.exists() for p in need):
        print("emu: build artifacts missing; running emulator/setup.sh ...", file=sys.stderr)
        subprocess.run([str(HERE / "setup.sh")], check=True)


def write_frames(scenario: str):
    frames = scenarios.load(scenario)
    data = scenarios.encode(frames)
    SHARE.mkdir(parents=True, exist_ok=True)
    tmp = SHARE / "frames.bin.tmp"
    tmp.write_bytes(data)
    os.replace(tmp, SHARE / "frames.bin")
    return data


def stop_emulator(quiet=False):
    pid = read_pid()
    if not pid_alive(pid):
        for p in (QMP_SOCK, QMP_PID):
            p.unlink(missing_ok=True)
        if not quiet:
            print("emulator is not running")
        return
    if QMP_SOCK.exists():
        qmp_quit()
    for _ in range(30):
        if not pid_alive(pid):
            break
        time.sleep(0.1)
    if pid_alive(pid):
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass
        for _ in range(10):
            if not pid_alive(pid):
                break
            time.sleep(0.1)
    if pid_alive(pid):
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            pass
    QMP_SOCK.unlink(missing_ok=True)
    QMP_PID.unlink(missing_ok=True)
    if not quiet:
        print(f"emulator stopped (pid {pid})")


def cmd_setup(args):
    subprocess.run([str(HERE / "setup.sh")] + (["--force"] if args.force else []), check=True)


def cmd_presets(args):
    for name, (_, desc) in scenarios.PRESETS.items():
        print(f"{name:16} {desc}")


def cmd_set(args):
    if running_pid() is None:
        print("emu: warning: emulator not running; frames saved in host share", file=sys.stderr)
    data = write_frames(args.scenario)
    print(f"scenario {args.scenario!r} written ({len(data)} bytes)")
    if running_pid() is not None:
        time.sleep(0.5)  # Launcher polls frames every 100 ms
        print("MCU frames updated")


def wait_boot(pid):
    markers = ("starting /usr/bin/Launcher", "starting replacement launcher")
    deadline = time.time() + 15
    marker = None
    while time.time() < deadline:
        text = tail(SERIAL, 200)
        for m in markers:
            if m in text:
                marker = m
                break
        if marker:
            break
        if pid and not pid_alive(pid) and not pid_alive(read_pid()):
            break
        time.sleep(0.1)
    if not marker:
        extra = "\n".join(x for x in (tail(SERIAL, 40), tail(QEMU_LOG, 30)) if x)
        stop_emulator(quiet=True)
        die("guest did not reach launcher startup:\n" + extra)
    if marker.startswith("starting replacement"):
        time.sleep(2.5)
    else:
        # Wait for the original Launcher's first MCU poll, then let the 2 s
        # gear-change popup expire before returning.
        deadline = time.time() + 8
        while time.time() < deadline:
            if WRITES.exists() and WRITES.stat().st_size > 0:
                break
            if "launcher exited rc=" in tail(SERIAL, 200):
                break
            time.sleep(0.1)
        time.sleep(2.2)
    text = tail(SERIAL, 200)
    if "launcher exited rc=" in text:
        stop_emulator(quiet=True)
        die("launcher exited during startup:\n" + tail(SERIAL, 60))


def cmd_start(args):
    if running_pid() is not None:
        die("emulator already running; use './emulator/emu.py stop' first")
    ensure_built()
    SHARE.mkdir(parents=True, exist_ok=True)
    for p in (SERIAL, QMP_SOCK, QMP_PID, QEMU_LOG, WRITES):
        p.unlink(missing_ok=True)

    # Reset custom launcher files so a previous run cannot leak into this one.
    for name in ("launcher", "launcher.args"):
        (SHARE / name).unlink(missing_ok=True)
    if args.launcher:
        src = Path(args.launcher).resolve()
        if not src.is_file():
            die(f"launcher binary not found: {src}")
        tmp = SHARE / "launcher.tmp"
        shutil.copyfile(src, tmp)
        os.chmod(tmp, 0o755)
        os.replace(tmp, SHARE / "launcher")
        if args.launcher_args:
            (SHARE / "launcher.args").write_text(args.launcher_args + "\n")

    write_frames(args.scenario)

    display = {
        "vnc": ["-display", "none", "-vnc", args.vnc],
        "cocoa": ["-display", "cocoa"],
        "none": ["-display", "none"],
    }[args.display]
    qemu = shutil.which("qemu-system-arm") or die("qemu-system-arm not found in PATH")
    cmd = [
        qemu, "-M", "virt", "-cpu", "cortex-a15", "-m", "512M", "-smp", "1",
        "-global", "virtio-mmio.force-legacy=false",
        "-kernel", str(KERNEL),
        "-drive", f"file={ROOTFS_IMG},if=none,id=hd0,format=raw",
        "-device", "virtio-blk-device,drive=hd0",
        "-device", "virtio-gpu-device,xres=800,yres=480",
        "-device", "virtio-keyboard-device",
        "-device", "virtio-tablet-device",
        "-fsdev", f"local,id=hostshare,path={SHARE},security_model=none",
        "-device", "virtio-9p-device,fsdev=hostshare,mount_tag=hostshare",
        "-append", "console=ttyAMA0 root=/dev/vda rw rootwait init=/opt/byd-emu/guest-init loglevel=7",
        *display,
        "-serial", f"file:{SERIAL}",
        "-monitor", "none",
        "-qmp", f"unix:{QMP_SOCK},server=on,wait=off",
    ]
    # Do not use -daemonize: cocoa's macOS UI cannot be initialized in a
    # forked child. Popen + a pid file detaches cleanly for every backend.
    with open(QEMU_LOG, "w") as logf:
        proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=logf,
                                stderr=logf, start_new_session=True)
    pid = proc.pid
    QMP_PID.write_text(f"{pid}\n")
    time.sleep(0.3)
    if proc.poll() is not None:
        QMP_PID.unlink(missing_ok=True)
        die(f"qemu failed to start:\n{tail(QEMU_LOG, 40)}")
    wait_boot(pid)
    print(f"emulator running (pid {pid}), scenario={args.scenario!r}"
          + (f", launcher={args.launcher}" if args.launcher else ", launcher=original /usr/bin/Launcher"))
    if args.display == "vnc":
        host, _, disp = args.vnc.rpartition(":")
        if disp.isdigit():
            print(f"VNC: vnc://{host or '127.0.0.1'}:{5900 + int(disp)}")
    elif args.display == "cocoa":
        print("display: QEMU cocoa window")
    print("next: ./emulator/emu.py shot screenshot.png")
    print("      ./emulator/emu.py set charging")
    print(f"logs: {SERIAL.relative_to(ROOT)}, {WRITES.relative_to(ROOT)}")


def cmd_stop(args):
    stop_emulator()


def cmd_status(args):
    pid = running_pid()
    if pid is None:
        print("emulator: stopped")
    else:
        print(f"emulator: running (pid {pid})")
        if WRITES.exists():
            print(f"i2c writes: {WRITES} ({sum(1 for _ in WRITES.open(errors='replace'))} lines)")
        last = tail(SERIAL, 3)
        if last:
            print("serial tail:\n" + last)


def cmd_shot(args):
    if running_pid() is None:
        die("emulator is not running")
    out = Path(args.output).expanduser().resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.unlink(missing_ok=True)
    try:
        qmp_cmd("screendump", {"filename": str(out), "format": "png"})
    except RuntimeError as e:
        die(f"screenshot failed: {e}")
    if not out.exists():
        die("screenshot failed: QEMU wrote no file")
    print(out)


def cmd_log(args):
    path = WRITES if args.writes else SERIAL
    if not path.exists():
        die(f"no log yet: {path}")
    text = tail(path, args.lines)
    if text:
        print(text)


def cmd_gui(args):
    # Prefer a modern Tk (>= 8.6).  macOS system Python's Tk 8.5 maps a blank,
    # hung window on recent macOS versions; Homebrew Python 3.14 has Tk 9.1.
    candidates = []
    for name in ("python3.14", "python3.13", "python3.12", "python3.11", "python3.10"):
        p = shutil.which(name)
        if p:
            candidates.append(p)
    candidates += [sys.executable, "/opt/homebrew/bin/python3.14",
                   "/opt/homebrew/opt/python@3.14/bin/python3.14", "/usr/bin/python3",
                   shutil.which("python3")]
    probe = "import tkinter as t; assert t.TkVersion >= 8.6"
    tkpy = fallback = None
    seen = set()
    for c in candidates:
        if not c or c in seen or not Path(c).exists():
            continue
        seen.add(c)
        try:
            if subprocess.run([c, "-c", probe], capture_output=True, timeout=5).returncode == 0:
                tkpy = c
                break
            if subprocess.run([c, "-c", "import tkinter"], capture_output=True, timeout=5).returncode == 0:
                fallback = fallback or c
        except subprocess.TimeoutExpired:
            continue
    tkpy = tkpy or fallback
    if not tkpy:
        die("no Python with tkinter found (install python-tk / python3-tk)")
    res = subprocess.run([tkpy, str(HERE / "gui.py")])
    raise SystemExit(res.returncode)


def main():
    ap = argparse.ArgumentParser(description="BYD driver-display QEMU emulator control")
    sp = ap.add_subparsers(dest="cmd", required=True)

    p = sp.add_parser("setup", help="build kernel/shim/rootfs image")
    p.add_argument("--force", action="store_true", help="rebuild everything")
    p.set_defaults(func=cmd_setup)

    p = sp.add_parser("start", help="start QEMU with a scenario and optional custom launcher")
    p.add_argument("--scenario", default="drive", help="preset name or scenario JSON (default: drive)")
    p.add_argument("--launcher", help="ARM32 launcher binary to run instead of /usr/bin/Launcher")
    p.add_argument("--launcher-args", default="", help="arguments passed to the replacement launcher")
    p.add_argument("--display", choices=("cocoa", "vnc", "none"), default="cocoa",
                   help="display backend (default: cocoa native window; vnc/none for remote/headless)")
    p.add_argument("--vnc", default="127.0.0.1:1", help="VNC listen address when --display vnc (default port 5901)")
    p.set_defaults(func=cmd_start)

    sp.add_parser("stop", help="stop QEMU").set_defaults(func=cmd_stop)
    sp.add_parser("status", help="show emulator state").set_defaults(func=cmd_status)
    sp.add_parser("presets", help="list MCU scenario presets").set_defaults(func=cmd_presets)

    p = sp.add_parser("set", help="load a preset/JSON scenario into the running emulator")
    p.add_argument("scenario")
    p.set_defaults(func=cmd_set)

    p = sp.add_parser("shot", help="capture the displayed frame as PNG via QMP")
    p.add_argument("output", nargs="?", default=str(BUILD / "screenshot.png"))
    p.set_defaults(func=cmd_shot)

    p = sp.add_parser("log", help="show tail of serial or I2C write log")
    p.add_argument("-n", "--lines", type=int, default=60)
    p.add_argument("--writes", action="store_true", help="show i2c_writes.log instead of serial")
    p.set_defaults(func=cmd_log)

    sp.add_parser("gui", help="open tkinter GUI to edit MCU states live (starts emulator if stopped)").set_defaults(func=cmd_gui)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
