#!/usr/bin/env python3
"""Fail the build if a Calamares command key is a boolean or bootloader.conf is incomplete.

Calamares uses grubInstall, grubMkconfig, grubProbe, and efiBootMgr as the
program name. A YAML boolean true is executed as the command "True".
installEFIFallback is a flag and may stay a boolean. grubCfg is a path.
"""

import sys
import tempfile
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
EXPLICIT_COMMANDS = ("grubInstall", "grubMkconfig", "grubProbe", "efiBootMgr")
VERIFIED = {
    "efiBootLoader": "grub",
    "kernelSearchPath": "/boot",
    "kernelPattern": "^vmlinux.*",
    "grubInstall": "grub-install",
    "grubMkconfig": "grub-mkconfig",
    "grubCfg": "/boot/grub/grub.cfg",
    "grubProbe": "grub-probe",
    "efiBootMgr": "efibootmgr",
    "efiBootloaderId": "cyberdeck",
    "installEFIFallback": True,
}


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


def is_command_key(name):
    if name in ("grubCfg", "installEFIFallback"):
        return False
    if name in EXPLICIT_COMMANDS:
        return True
    if name.startswith("grub"):
        return True
    return name.endswith("Bin") or name.endswith("Install") or name.endswith("Mgr")


def problems_in(path: Path):
    found = []
    try:
        data = parse_conf(path.read_text(encoding="utf-8"))
    except OSError as exc:
        return [f"{path}: {exc}"]
    for key, value in data.items():
        if is_command_key(key) and isinstance(value, bool):
            found.append(
                f"{path}: {key} is a YAML boolean ({value!r}); Calamares would run it as a command"
            )
        elif is_command_key(key) and (not isinstance(value, str) or not value):
            found.append(f"{path}: {key} must be a command string, got {value!r}")
    if path.name == "bootloader.conf":
        for key in REQUIRED:
            if key not in data:
                found.append(f"{path}: missing {key}")
        for key, expect in VERIFIED.items():
            if key in data and data[key] != expect:
                found.append(f"{path}: {key} is {data[key]!r}, verified value is {expect!r}")
    return found


def check_tree(root: Path):
    modules = root / "installer" / "calamares" / "modules"
    boot = modules / "bootloader.conf"
    found = []
    if not boot.is_file():
        found.append(f"{boot}: missing bootloader.conf")
        return found
    if not modules.is_dir():
        return [f"{modules}: missing Calamares module directory"]
    for path in sorted(modules.glob("*.conf")):
        found.extend(problems_in(path))
    return found


def verified_text():
    lines = [
        "---",
        "# Confirmed on a Getac F110 G5 (UEFI, NVMe) fresh Calamares install, Dec 2, 2026.",
        "efiBootLoader: \"grub\"",
        "kernelSearchPath: \"/boot\"",
        "kernelPattern: \"^vmlinux.*\"",
        "grubInstall: \"grub-install\"",
        "grubMkconfig: \"grub-mkconfig\"",
        "grubCfg: \"/boot/grub/grub.cfg\"",
        "grubProbe: \"grub-probe\"",
        "efiBootMgr: \"efibootmgr\"",
        "efiBootloaderId: \"cyberdeck\"",
        "installEFIFallback: true",
    ]
    return "\n".join(lines) + "\n"


def self_test():
    """Show the check failing on a boolean and a missing key, then passing."""
    fail = 0
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        modules = root / "installer" / "calamares" / "modules"
        modules.mkdir(parents=True)
        good = modules / "bootloader.conf"
        good.write_text(verified_text(), encoding="utf-8")
        good_problems = check_tree(root)
        if good_problems:
            print("SELF-TEST FAIL: verified file was rejected")
            for item in good_problems:
                print(item)
            fail = 1
        else:
            print("PASS self-test: verified bootloader.conf accepted")

        boolean = verified_text().replace('grubInstall: "grub-install"', "grubInstall: true")
        good.write_text(boolean, encoding="utf-8")
        boolean_problems = check_tree(root)
        if any("grubInstall is a YAML boolean" in item for item in boolean_problems):
            print("PASS self-test: boolean grubInstall rejected")
            for item in boolean_problems:
                if "boolean" in item:
                    print(item)
        else:
            print("SELF-TEST FAIL: boolean grubInstall was not rejected")
            print(boolean_problems)
            fail = 1

        missing = "\n".join(
            line for line in verified_text().splitlines(True) if not line.startswith("efiBootMgr:")
        )
        good.write_text(missing, encoding="utf-8")
        missing_problems = check_tree(root)
        if any("missing efiBootMgr" in item for item in missing_problems):
            print("PASS self-test: missing efiBootMgr rejected")
            for item in missing_problems:
                if "missing" in item:
                    print(item)
        else:
            print("SELF-TEST FAIL: missing efiBootMgr was not rejected")
            print(missing_problems)
            fail = 1

        good.write_text(verified_text(), encoding="utf-8")
        other = modules / "example.conf"
        other.write_text("grubProbe: false\n", encoding="utf-8")
        other_problems = check_tree(root)
        if any("grubProbe is a YAML boolean" in item for item in other_problems):
            print("PASS self-test: boolean command key in another module rejected")
        else:
            print("SELF-TEST FAIL: boolean grubProbe in another module was not rejected")
            fail = 1
        other.write_text("installEFIFallback: true\ngrubCfg: \"/boot/grub/grub.cfg\"\n", encoding="utf-8")
        if check_tree(root):
            print("SELF-TEST FAIL: installEFIFallback or grubCfg was treated as a command")
            print(check_tree(root))
            fail = 1
        else:
            print("PASS self-test: installEFIFallback and grubCfg are not command keys")
    return fail


def main(argv):
    if "--self-test" in argv:
        return self_test()
    root = Path(argv[1]).resolve() if len(argv) > 1 else Path(__file__).resolve().parents[1]
    found = check_tree(root)
    if found:
        for item in found:
            print(item, file=sys.stderr)
        print(f"FAIL calamares bootloader check ({len(found)} problem(s))", file=sys.stderr)
        return 1
    print("PASS calamares bootloader check")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
