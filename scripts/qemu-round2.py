#!/usr/bin/env python3
"""Boot a Cyberdeck ISO in QEMU and save framebuffer PNGs.

Modes:
  live     boot the ISO to SDDM or a login prompt
  install  run the image's cyberdeck-autoinstall, then boot the disk
  luks     run this tree's cyberdeck-autoinstall --luks, then unlock and boot
"""

import argparse
import base64
import socket
import subprocess
import time
from pathlib import Path

from PIL import Image

OVMF_CANDIDATES = [
    "/usr/share/OVMF/OVMF_CODE_4M.fd",
    "/usr/share/OVMF/OVMF_CODE.fd",
    "/usr/share/ovmf/OVMF_CODE_4M.fd",
]
OVMF_VARS = [
    "/usr/share/OVMF/OVMF_VARS_4M.fd",
    "/usr/share/OVMF/OVMF_VARS.fd",
    "/usr/share/ovmf/OVMF_VARS_4M.fd",
]
ROOT = Path(__file__).resolve().parents[1]
AUTOINSTALL = ROOT / "installer" / "cyberdeck-autoinstall"
BRANDING = ROOT / "scripts" / "check-debian-branding.sh"


def first_existing(paths):
    for path in paths:
        if Path(path).is_file():
            return path
    raise SystemExit("OVMF firmware was not found")


def start(extra, port, mon, memory):
    kvm = Path("/dev/kvm").exists() and os_access_kvm()
    cmd = [
        "qemu-system-x86_64",
        "-machine",
        "q35,accel=kvm" if kvm else "q35,accel=tcg",
        "-cpu",
        "host" if kvm else "qemu64",
        "-m",
        str(memory),
        "-smp",
        "2",
        "-vga",
        "virtio",
        "-serial",
        f"tcp:127.0.0.1:{port},server=on,wait=off",
        "-monitor",
        f"unix:{mon},server=on,wait=off",
        "-display",
        "none",
        "-no-reboot",
        *extra,
    ]
    return subprocess.Popen(cmd)


def os_access_kvm():
    try:
        fd = open("/dev/kvm", "rb")
    except OSError:
        return False
    fd.close()
    return True


def mon(path, cmd):
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    sock.settimeout(8)
    sock.connect(path)
    try:
        sock.recv(1024)
    except socket.timeout:
        pass
    sock.sendall((cmd + "\n").encode())
    time.sleep(0.2)
    sock.close()


def shot(mon_path, png: Path):
    ppm = str(png) + ".ppm"
    mon(mon_path, f"screendump {ppm}")
    time.sleep(0.8)
    Image.open(ppm).convert("RGB").save(png)
    print("shot", png, flush=True)


def connect(port):
    for _ in range(50):
        try:
            return socket.create_connection(("127.0.0.1", port), timeout=5)
        except OSError:
            time.sleep(0.4)
    raise SystemExit(f"serial port {port} did not open")


def wait_for(sock, token, seconds):
    sock.settimeout(1)
    data = b""
    end = time.time() + seconds
    while time.time() < end:
        try:
            chunk = sock.recv(16384)
        except socket.timeout:
            continue
        if not chunk:
            break
        data += chunk
        if token.encode() in data:
            return data
    return data


def wait_result(sock, seconds):
    """Wait until the shell prints RESULT_CODE_<digit>, ignoring the typed command."""
    sock.settimeout(1)
    data = b""
    end = time.time() + seconds
    while time.time() < end:
        try:
            chunk = sock.recv(16384)
        except socket.timeout:
            continue
        if not chunk:
            break
        data += chunk
        marker = data.rfind(b"RESULT_CODE_")
        if marker >= 0 and marker + len(b"RESULT_CODE_") < len(data):
            nxt = data[marker + len(b"RESULT_CODE_") : marker + len(b"RESULT_CODE_") + 1]
            if nxt.isdigit():
                return data
    return data


def send(sock, line):
    sock.sendall((line + "\n").encode())
    time.sleep(0.3)


def login(sock):
    send(sock, "cyberdeck")
    time.sleep(0.6)
    send(sock, "cyberdeck")
    time.sleep(1.2)


def upload(sock, remote, payload: bytes):
    encoded = base64.b64encode(payload).decode()
    send(sock, f"rm -f {remote}.b64")
    for offset in range(0, len(encoded), 700):
        chunk = encoded[offset : offset + 700]
        send(sock, "printf '%s' '%s' >> %s.b64" % ("%s", chunk, remote))
    marker = "UPLOADED_" + Path(remote).name
    send(sock, f"base64 -d {remote}.b64 > {remote} && chmod 755 {remote} && echo {marker}")
    got = wait_for(sock, marker, 30)
    if marker.encode() not in got:
        raise SystemExit(f"upload failed for {remote}")


def firmware_args(kind, out: Path):
    if kind == "bios":
        return []
    code = first_existing(OVMF_CANDIDATES)
    vars_src = first_existing(OVMF_VARS)
    vars_path = out / f"vars-{kind}.fd"
    if not vars_path.exists():
        subprocess.run(["cp", vars_src, str(vars_path)], check=True)
    return [
        "-drive",
        f"if=pflash,format=raw,readonly=on,file={code}",
        "-drive",
        f"if=pflash,format=raw,file={vars_path}",
    ]


def stop(proc):
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=10)


def run(args):
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    iso = str(Path(args.iso).resolve())
    disk = out / "disk.qcow2"
    if args.mode != "live":
        subprocess.run(
            ["qemu-img", "create", "-f", "qcow2", str(disk), args.disk],
            check=True,
        )
    port = args.port
    mon_path = str(out / "mon.sock")
    extra = firmware_args(args.firmware, out)
    if args.mode == "live":
        extra += ["-cdrom", iso, "-boot", "order=d"]
    else:
        extra += ["-cdrom", iso, "-drive", f"file={disk},format=qcow2,if=virtio", "-boot", "order=d"]
    proc = start(extra, port, mon_path, args.memory)
    try:
        sock = connect(port)
        boot = wait_for(sock, "login:", args.boot_seconds)
        (out / "live-serial.txt").write_bytes(boot)
        time.sleep(35)
        shot(mon_path, out / "live.png")
        if b"login:" not in boot and b"sddm" not in boot.lower():
            print("FAIL live boot did not reach a login prompt")
            return 1
        print("PASS live", args.firmware)
        if args.mode == "live":
            return 0
        login(sock)
        upload(sock, "/tmp/cyberdeck-autoinstall", AUTOINSTALL.read_bytes())
        if args.mode == "install":
            send(sock, "sudo -n sh /tmp/cyberdeck-autoinstall; printf '\\nRESULT_CODE_%s\\n' $?")
        else:
            send(
                sock,
                "sudo -n sh /tmp/cyberdeck-autoinstall --luks cyberdeck-luks; printf '\\nRESULT_CODE_%s\\n' $?",
            )
        done = wait_result(sock, args.install_seconds)
        (out / "install-serial.txt").write_bytes(done)
        shot(mon_path, out / "installer.png")
        if b"RESULT_CODE_0" not in done:
            print(done[-800:].decode("utf-8", "replace"))
            print("FAIL install did not exit 0")
            return 1
        print("PASS install command", args.mode, args.firmware)
    finally:
        stop(proc)

    mon_path = str(out / "diskmon.sock")
    extra = firmware_args(args.firmware, out)
    extra += ["-drive", f"file={disk},format=qcow2,if=virtio", "-boot", "order=c"]
    proc = start(extra, port + 1, mon_path, args.memory)
    try:
        sock = connect(port + 1)
        if args.mode == "luks":
            prompt = wait_for(sock, "assphrase", args.boot_seconds)
            (out / "luks-serial.txt").write_bytes(prompt)
            time.sleep(2)
            shot(mon_path, out / "luks-prompt.png")
            if b"assphrase" not in prompt and b"crypt" not in prompt.lower():
                print(prompt[-400:].decode("utf-8", "replace"))
                print("FAIL LUKS prompt was not seen")
                return 1
            send(sock, "cyberdeck-luks")
            print("PASS luks prompt", args.firmware)
        booted = wait_for(sock, "login:", args.boot_seconds)
        (out / "installed-serial.txt").write_bytes(booted)
        time.sleep(8)
        shot(mon_path, out / "installed.png")
        if b"login:" not in booted:
            print(booted[-400:].decode("utf-8", "replace"))
            print("FAIL installed system did not reach login")
            return 1
        print("PASS installed boot", args.mode, args.firmware)
        if args.checks:
            login(sock)
            time.sleep(20)
            upload(sock, "/tmp/check-debian-branding.sh", BRANDING.read_bytes())
            send(
                sock,
                "systemctl --failed --no-legend; echo FAILED_DONE; "
                "flatpak info --system io.github.venuspcs.AIME 2>/dev/null | head -n 20; echo AIME_DONE; "
                "test ! -e /etc/sudoers.d/aime && echo NO_AIME_SUDOERS; "
                "find /usr/share/polkit-1 /etc/polkit-1 -iname '*aime*' 2>/dev/null | head; echo POLKIT_DONE; "
                "command -v kate >/dev/null && echo HAVE_KATE; "
                "echo CONKY_DESKTOPS:$(find /etc /usr/share -name '*conky*.desktop' 2>/dev/null | wc -l); "
                "echo CONKY_PROCS:$(pgrep -c conky || true); "
                "find /usr -name 'world-monitor*' -o -name 'World-Monitor*' 2>/dev/null | head; "
                "sh /tmp/check-debian-branding.sh; echo BRANDING_EXIT:$?; echo CHECKS_DONE",
            )
            checks = wait_for(sock, "CHECKS_DONE", 90)
            (out / "checks.txt").write_bytes(checks)
            print(checks.decode("utf-8", "replace"))
        return 0
    finally:
        stop(proc)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--iso", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--mode", choices=("live", "install", "luks"), required=True)
    parser.add_argument("--firmware", choices=("bios", "uefi"), required=True)
    parser.add_argument("--disk", default="24G")
    parser.add_argument("--memory", type=int, default=3072)
    parser.add_argument("--port", type=int, default=4460)
    parser.add_argument("--boot-seconds", type=int, default=420)
    parser.add_argument("--install-seconds", type=int, default=2400)
    parser.add_argument("--checks", action="store_true")
    args = parser.parse_args()
    raise SystemExit(run(args))


if __name__ == "__main__":
    main()
