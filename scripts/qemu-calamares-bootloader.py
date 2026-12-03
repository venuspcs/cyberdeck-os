#!/usr/bin/env python3
"""Install a disk, then run the ISO's Calamares bootloader module and boot it.

cyberdeck-autoinstall only copies the live system into place. GRUB from that
script is deleted. The bootloader that remains is the one Calamares'
bootloader/main.py installs from /etc/calamares/modules/bootloader.conf.
The run fails if that module executes "True" or never runs grub-install.
"""

import argparse
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "scripts" / "calamares-bootloader-module.py"
AUTOINSTALL = ROOT / "installer" / "cyberdeck-autoinstall"


def load_round2():
    path = Path(__file__).with_name("qemu-round2.py")
    spec = importlib.util.spec_from_file_location("qemu_round2", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(args):
    q = load_round2()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    iso = str(Path(args.iso).resolve())
    disk = out / "disk.qcow2"
    q.subprocess.run(["qemu-img", "create", "-f", "qcow2", str(disk), args.disk], check=True)
    port = args.port
    mon_path = str(out / "mon.sock")
    extra = q.firmware_args(args.firmware, out)
    extra += ["-cdrom", iso, "-drive", f"file={disk},format=qcow2,if=virtio", "-boot", "order=d"]
    proc = q.start(extra, port, mon_path, args.memory)
    try:
        sock = q.connect(port)
        boot = q.wait_for(sock, "login:", args.boot_seconds)
        (out / "live-serial.txt").write_bytes(boot)
        if b"login:" not in boot:
            print("FAIL live boot did not reach a login prompt")
            return 1
        print("PASS live", args.firmware)
        q.login(sock)
        q.upload(sock, "/tmp/cyberdeck-autoinstall", AUTOINSTALL.read_bytes())
        q.upload(sock, "/tmp/calamares-bootloader-module.py", MODULE.read_bytes())
        q.send(sock, "sudo -n sh /tmp/cyberdeck-autoinstall; printf '\\nRESULT_CODE_%s\\n' $?")
        copied = q.wait_result(sock, args.install_seconds)
        (out / "copy-serial.txt").write_bytes(copied)
        if b"RESULT_CODE_0" not in copied:
            print(copied[-800:].decode("utf-8", "replace"))
            print("FAIL filesystem copy did not exit 0")
            return 1
        print("PASS filesystem copy")
        q.send(
            sock,
            "sudo -n python3 /tmp/calamares-bootloader-module.py; printf '\\nRESULT_CODE_%s\\n' $?",
        )
        done = q.wait_result(sock, args.module_seconds)
        (out / "module-serial.txt").write_bytes(done)
        text = done.decode("utf-8", "replace")
        if "CALAMARES_CMD:" not in text:
            print(text[-1200:])
            print("FAIL Calamares bootloader module did not run a command")
            return 1
        if "BOOLEAN_COMMAND:" in text or "CALAMARES_CMD: True " in text or "CALAMARES_CMD: False " in text:
            print(text[-1200:])
            print("FAIL grub-install was invoked as True")
            return 1
        if "MISSING_KEYS:" in text or b"RESULT_CODE_0" not in done:
            print(text[-1200:])
            print("FAIL Calamares bootloader module did not exit 0")
            return 1
        if "grub-install" not in text:
            print(text[-1200:])
            print("FAIL grub-install was not the command Calamares ran")
            return 1
        print("PASS Calamares bootloader module", args.firmware)
    finally:
        q.stop(proc)

    mon_path = str(out / "diskmon.sock")
    extra = q.firmware_args(args.firmware, out)
    extra += ["-drive", f"file={disk},format=qcow2,if=virtio", "-boot", "order=c"]
    proc = q.start(extra, port + 1, mon_path, args.memory)
    try:
        sock = q.connect(port + 1)
        booted = q.wait_for(sock, "login:", args.boot_seconds)
        (out / "installed-serial.txt").write_bytes(booted)
        q.time.sleep(8)
        q.shot(mon_path, out / "installed.png")
        if b"login:" not in booted:
            print(booted[-500:].decode("utf-8", "replace"))
            print("FAIL disk installed by the Calamares bootloader module did not reach login")
            return 1
        print("PASS installed boot via Calamares bootloader module", args.firmware)
        return 0
    finally:
        q.stop(proc)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--iso", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--firmware", choices=("uefi", "bios"), default="uefi")
    parser.add_argument("--disk", default="24G")
    parser.add_argument("--memory", type=int, default=4096)
    parser.add_argument("--port", type=int, default=4800)
    parser.add_argument("--boot-seconds", type=int, default=700)
    parser.add_argument("--install-seconds", type=int, default=3600)
    parser.add_argument("--module-seconds", type=int, default=900)
    args = parser.parse_args()
    raise SystemExit(run(args))


if __name__ == "__main__":
    main()
