#!/usr/bin/env python3
"""Run the installed Calamares bootloader module against a mounted target.

This is the module Calamares execs (bootloader/main.py), not cyberdeck-autoinstall.
A YAML boolean grubInstall is passed through as the command name "True".
A missing required key fails before that command can be skipped.
"""

import importlib.util
import os
import shutil
import subprocess
import sys
import types
from pathlib import Path

REQUIRED = (
    "efiBootLoader",
    "kernelSearchPath",
    "kernelPattern",
    "grubInstall",
    "grubMkconfig",
    "grubCfg",
    "grubProbe",
    "efiBootMgr",
    "efiBootloaderId",
    "installEFIFallback",
)
MODULE_CANDIDATES = (
    "/usr/lib/x86_64-linux-gnu/calamares/modules/bootloader/main.py",
    "/usr/lib/calamares/modules/bootloader/main.py",
    "/usr/share/calamares/modules/bootloader/main.py",
)


def parse_scalar(raw):
    text = raw.split(" #", 1)[0].strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in ("'", '"'):
        return text[1:-1]
    if text in ("true", "True", "TRUE"):
        return True
    if text in ("false", "False", "FALSE"):
        return False
    if text in ("null", "Null", "~"):
        return None
    return text


def parse_conf(text):
    data = {}
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or stripped == "---":
            continue
        if line[0] in (" ", "\t", "-"):
            continue
        if ":" not in line:
            continue
        key, _, rest = line.partition(":")
        key = key.strip()
        if not key or any(ch.isspace() for ch in key):
            continue
        data[key] = parse_scalar(rest)
    return data


def stringify(argv):
    out = []
    for item in argv:
        if isinstance(item, bool):
            out.append("True" if item else "False")
        else:
            out.append(str(item))
    return out


def find_module(explicit=None):
    if explicit:
        path = Path(explicit)
        if path.is_file():
            return path
        raise SystemExit(f"bootloader module not found: {explicit}")
    for candidate in MODULE_CANDIDATES:
        if Path(candidate).is_file():
            return Path(candidate)
    found = subprocess.run(
        ["find", "/usr", "-path", "*calamares*bootloader/main.py"],
        text=True,
        capture_output=True,
        check=False,
    )
    for line in found.stdout.splitlines():
        if line.endswith("main.py") and Path(line).is_file():
            return Path(line)
    raise SystemExit("Calamares bootloader/main.py is not installed")


def bind_mounts(root: Path):
    for name in ("dev", "proc", "sys", "run"):
        source = Path("/") / name
        target = root / name
        target.mkdir(parents=True, exist_ok=True)
        if not source.exists():
            continue
        already = subprocess.run(
            ["findmnt", "-n", str(target)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        if already.returncode != 0:
            subprocess.check_call(["mount", "--bind", str(source), str(target)])
    # /sys is not recursive. grub-install needs efivarfs or it cannot
    # create the cyberdeck boot entry and firmware falls through to a
    # grub binary that drops to a prompt.
    efi_src = Path("/sys/firmware/efi/efivars")
    efi_dst = root / "sys/firmware/efi/efivars"
    if efi_src.is_dir():
        efi_dst.mkdir(parents=True, exist_ok=True)
        already = subprocess.run(
            ["findmnt", "-n", str(efi_dst)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        if already.returncode != 0:
            subprocess.check_call(["mount", "--bind", str(efi_src), str(efi_dst)])


def unbind(root: Path):
    for target in (
        root / "sys/firmware/efi/efivars",
        root / "run",
        root / "sys",
        root / "proc",
        root / "dev",
    ):
        subprocess.run(["umount", "-l", str(target)], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def install_stub(config, storage, root: Path, commands, dry):
    utils = types.ModuleType("libcalamares.utils")
    utils.gettext_path = lambda: "/usr/share/locale"
    utils.gettext_languages = lambda: ["en_US"]

    def debug(*args):
        print("CALAMARES_DEBUG", *args, flush=True)

    def warning(*args):
        print("CALAMARES_WARN", *args, flush=True)

    def check_target_env_call(argv, *unused, **unused_kw):
        cmd = stringify(argv)
        commands.append(cmd)
        print("CALAMARES_CMD:", " ".join(cmd), flush=True)
        if dry:
            if cmd[0] in ("True", "False"):
                raise subprocess.CalledProcessError(127, cmd, "", "command not found")
            return 0
        bind_mounts(root)
        result = subprocess.run(
            ["chroot", str(root), *cmd],
            text=True,
            capture_output=True,
            check=False,
        )
        if result.stdout:
            print(result.stdout, end="" if result.stdout.endswith("\n") else "\n")
        if result.stderr:
            print(result.stderr, end="" if result.stderr.endswith("\n") else "\n", file=sys.stderr)
        if result.returncode != 0:
            raise subprocess.CalledProcessError(result.returncode, cmd, result.stdout, result.stderr)
        return 0

    def target_env_call(argv, *unused, **unused_kw):
        try:
            check_target_env_call(argv)
        except subprocess.CalledProcessError as exc:
            return exc.returncode
        return 0

    utils.debug = debug
    utils.warning = warning
    utils.check_target_env_call = check_target_env_call
    utils.target_env_call = target_env_call
    utils.target_env_process_output = check_target_env_call

    package = types.ModuleType("libcalamares")
    package.__path__ = []
    package.__package__ = "libcalamares"
    package.utils = utils
    package.job = types.SimpleNamespace(configuration=config)
    utils.__package__ = "libcalamares"

    class GlobalStorage:
        def value(self, key):
            return storage.get(key)

        def contains(self, key):
            return key in storage and storage.get(key) is not None

    package.globalstorage = GlobalStorage()
    sys.modules["libcalamares"] = package
    sys.modules["libcalamares.utils"] = utils


def load_main(path: Path):
    sys.modules.pop("bootloader_main", None)
    spec = importlib.util.spec_from_file_location("bootloader_main", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def blkid(device, field):
    result = subprocess.run(
        ["blkid", "-s", field, "-o", "value", device],
        text=True,
        capture_output=True,
        check=False,
    )
    return result.stdout.strip()


def live_disk():
    result = subprocess.run(
        ["findmnt", "-no", "SOURCE", "/run/live/medium"],
        text=True,
        capture_output=True,
        check=False,
    )
    source = result.stdout.strip()
    if not source:
        return ""
    parent = subprocess.run(
        ["lsblk", "-no", "PKNAME", source],
        text=True,
        capture_output=True,
        check=False,
    )
    name = parent.stdout.strip().splitlines()[0] if parent.stdout.strip() else ""
    return f"/dev/{name}" if name else source


def target_disk():
    live = live_disk()
    listing = subprocess.run(
        ["lsblk", "-dnpo", "NAME,TYPE"],
        text=True,
        capture_output=True,
        check=True,
    )
    for line in listing.stdout.splitlines():
        parts = line.split()
        if len(parts) < 2 or parts[1] != "disk":
            continue
        disk = parts[0]
        if disk.startswith(("/dev/sr", "/dev/fd", "/dev/zram", "/dev/loop")):
            continue
        if live and disk == live:
            continue
        return disk
    raise SystemExit("no target disk")


def mount_installed(root: Path):
    disk = target_disk()
    listing = subprocess.run(
        ["lsblk", "-lnpo", "NAME,TYPE,FSTYPE", disk],
        text=True,
        capture_output=True,
        check=True,
    )
    esp = ""
    rootdev = ""
    for line in listing.stdout.splitlines():
        parts = line.split()
        if len(parts) < 3 or parts[1] != "part":
            continue
        name, _kind, fstype = parts[0], parts[1], parts[2]
        if fstype == "vfat" and not esp:
            esp = name
        elif fstype == "btrfs" and not rootdev:
            rootdev = name
    if not esp or not rootdev:
        raise SystemExit(f"ESP or btrfs root not found on {disk}:\n{listing.stdout}")
    root.mkdir(parents=True, exist_ok=True)
    subprocess.check_call(["mount", rootdev, str(root)])
    efi = root / "boot" / "efi"
    efi.mkdir(parents=True, exist_ok=True)
    subprocess.check_call(["mount", esp, str(efi)])
    return disk, esp, rootdev


def wipe_bootloader(root: Path):
    grub = root / "boot" / "grub"
    if grub.exists():
        shutil.rmtree(grub)
    efi = root / "boot" / "efi" / "EFI"
    if efi.exists():
        shutil.rmtree(efi)


def storage_for(root: Path, esp, rootdev, firmware):
    partitions = [
        {
            "mountPoint": "/",
            "fs": "btrfs",
            "uuid": blkid(rootdev, "UUID"),
            "claimed": True,
        },
        {
            "mountPoint": "/boot/efi",
            "fs": "fat32",
            "uuid": blkid(esp, "UUID"),
        },
    ]
    storage = {
        "firmwareType": firmware,
        "efiSystemPartition": "/boot/efi",
        "rootMountPoint": str(root),
        "partitions": partitions,
        "bootLoader": None,
    }
    if firmware != "efi":
        disk = target_disk()
        storage["bootLoader"] = {"installPath": disk}
    return storage


def efi_tree(root: Path):
    efi = root / "boot" / "efi"
    if not efi.is_dir():
        return ""
    result = subprocess.run(
        ["find", str(efi), "-type", "f"],
        text=True,
        capture_output=True,
        check=False,
    )
    return result.stdout


def run_module(conf_path: Path, module_path: Path, root: Path, storage, dry):
    config = parse_conf(conf_path.read_text(encoding="utf-8"))
    missing = [key for key in REQUIRED if key not in config]
    if missing:
        print("MISSING_KEYS:", " ".join(missing), flush=True)
        return 1, []
    commands = []
    install_stub(config, storage, root, commands, dry)
    module = load_main(module_path)
    try:
        outcome = module.run()
    except Exception as exc:
        print("MODULE_EXCEPTION:", type(exc).__name__, exc, flush=True)
        outcome = exc
    bad = [cmd for cmd in commands if cmd and cmd[0] in ("True", "False")]
    if bad:
        print("BOOLEAN_COMMAND:", " ".join(bad[0]), flush=True)
        return 1, commands
    if outcome:
        print("MODULE_ERROR:", outcome, flush=True)
        return 1, commands
    grub_calls = [cmd for cmd in commands if cmd and os.path.basename(cmd[0]) == "grub-install"]
    if not grub_calls:
        print("MISSING_GRUB_INSTALL", flush=True)
        return 1, commands
    return 0, commands


def self_test():
    import tempfile

    fail = 0
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        fake = root / "main.py"
        fake.write_text(
            "from libcalamares.utils import check_target_env_call\n"
            "import libcalamares\n"
            "def run():\n"
            "    cmd = [libcalamares.job.configuration['grubInstall'],\n"
            "           '--target=x86_64-efi', '--efi-directory=/boot/efi',\n"
            "           '--bootloader-id=cyberdeck', '--force']\n"
            "    try:\n"
            "        check_target_env_call(cmd)\n"
            "    except Exception as exc:\n"
            "        return ('err', str(exc))\n"
            "    return None\n",
            encoding="utf-8",
        )
        boolean = root / "boolean.conf"
        boolean.write_text(
            'efiBootLoader: "grub"\nkernelSearchPath: "/boot"\n'
            'kernelPattern: "^vmlinux.*"\ngrubInstall: true\n'
            'grubMkconfig: "grub-mkconfig"\ngrubCfg: "/boot/grub/grub.cfg"\n'
            'grubProbe: "grub-probe"\nefiBootMgr: "efibootmgr"\n'
            'efiBootloaderId: "cyberdeck"\ninstallEFIFallback: true\n',
            encoding="utf-8",
        )
        code, commands = run_module(boolean, fake, root / "target", {}, True)
        if code == 0 or not commands or commands[0][0] != "True":
            print("SELF-TEST FAIL: boolean grubInstall was not invoked as True", commands)
            fail = 1
        else:
            print("PASS self-test: boolean grubInstall invoked as", " ".join(commands[0]))

        missing = root / "missing.conf"
        missing.write_text('efiBootLoader: "grub"\ngrubInstall: "grub-install"\n', encoding="utf-8")
        code, _commands = run_module(missing, fake, root / "target", {}, True)
        if code == 0:
            print("SELF-TEST FAIL: missing keys were accepted")
            fail = 1
        else:
            print("PASS self-test: missing required key rejected")

        good = root / "good.conf"
        good.write_text(
            boolean.read_text(encoding="utf-8").replace("grubInstall: true", 'grubInstall: "grub-install"'),
            encoding="utf-8",
        )
        code, commands = run_module(good, fake, root / "target", {}, True)
        if code != 0 or not commands or commands[0][0] != "grub-install":
            print("SELF-TEST FAIL: command string was not used", code, commands)
            fail = 1
        else:
            print("PASS self-test: grub-install command string used")
    return fail


def main(argv):
    if "--self-test" in argv:
        return self_test()
    conf = Path("/etc/calamares/modules/bootloader.conf")
    module = None
    dry = False
    args = argv[1:]
    while args:
        item = args.pop(0)
        if item == "--conf":
            conf = Path(args.pop(0))
        elif item == "--module":
            module = Path(args.pop(0))
        elif item == "--dry-run":
            dry = True
        else:
            raise SystemExit(f"unknown argument {item}")
    if not conf.is_file():
        print(f"missing {conf}", flush=True)
        return 1
    module = find_module(module)
    print(f"BOOTLOADER_MODULE: {module}", flush=True)
    root = Path("/mnt/target")
    disk = esp = rootdev = ""
    try:
        disk, esp, rootdev = mount_installed(root)
        print(f"TARGET: {disk} esp={esp} root={rootdev}", flush=True)
        wipe_bootloader(root)
        firmware = "efi" if Path("/sys/firmware/efi").exists() else "bios"
        print(f"FIRMWARE: {firmware}", flush=True)
        storage = storage_for(root, esp, rootdev, firmware)
        code, commands = run_module(conf, module, root, storage, dry)
        log = root / "var" / "log" / "calamares-bootloader-test.log"
        if root.joinpath("var/log").is_dir() or (root / "var").is_dir():
            log.parent.mkdir(parents=True, exist_ok=True)
            log.write_text("".join(" ".join(cmd) + "\n" for cmd in commands), encoding="utf-8")
        print("EFI_FILES_BEGIN", flush=True)
        print(efi_tree(root), end="", flush=True)
        print("EFI_FILES_END", flush=True)
        grub_cfg = root / "boot" / "grub" / "grub.cfg"
        if code == 0 and not grub_cfg.is_file():
            print("MISSING grub.cfg", flush=True)
            code = 1
        return code
    finally:
        unbind(root)
        subprocess.run(["umount", str(root / "boot" / "efi")], check=False)
        subprocess.run(["umount", str(root)], check=False)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
