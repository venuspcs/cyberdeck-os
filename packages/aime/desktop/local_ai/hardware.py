"""Probe the machine AIME is running on: CPU, RAM, disk, GPU vendor/model/VRAM."""
from __future__ import annotations
import os, re, shutil, subprocess

def _run(cmd, timeout=8):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout, p.stderr
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return 127, '', ''

def _debug_log(line):
    data = os.environ.get('XDG_DATA_HOME') or os.path.join(os.path.expanduser('~'), '.local', 'share')
    path = os.path.join(data, 'aime', 'logs', 'install.log')
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'a', encoding='utf-8') as f:
            f.write(str(line).rstrip() + '\n')
    except OSError:
        pass


def _host(cmd):
    """Run on the host when AIME is inside the Flatpak sandbox."""
    flat = os.environ.get('AIME_FLATPAK') == '1' or os.path.exists('/.flatpak-info')
    if flat:
        spawn = shutil.which('flatpak-spawn') or '/usr/bin/flatpak-spawn'
        argv = [spawn, '--host', '--env=LD_LIBRARY_PATH=', '--env=LD_PRELOAD=', '--', *cmd]
    else:
        argv = list(cmd)
    code, out, err = _run(argv)
    if cmd and cmd[0] == 'nvidia-smi':
        _debug_log(
            f"vram-gui: cmd={' '.join(argv)} exit={code} "
            f"stderr={(err or '').strip()[:300] or '-'} stdout={(out or '').strip()[:200] or '-'}"
        )
    return code, out, err

def _mem_kb():
    try:
        with open('/proc/meminfo') as f:
            for line in f:
                if line.startswith('MemTotal:'):
                    return int(line.split()[1])
    except (OSError, ValueError):
        pass
    return 0

def _cpu_model():
    try:
        with open('/proc/cpuinfo') as f:
            for line in f:
                if line.lower().startswith('model name'):
                    return line.split(':', 1)[1].strip()
    except OSError:
        pass
    return 'unknown CPU'

def _cpus():
    return os.cpu_count() or 1

def _in_flatpak():
    return os.environ.get('AIME_FLATPAK') == '1' or os.path.exists('/.flatpak-info')


def _parse_df_avail(text):
    """Available bytes from `df -B1 -P`. The fourth column is free space."""
    lines = [ln for ln in (text or '').splitlines() if ln.strip()]
    if len(lines) < 2:
        return None
    parts = lines[-1].split()
    if len(parts) >= 4 and parts[3].isdigit():
        return int(parts[3])
    nums = [p for p in parts if p.isdigit()]
    if len(nums) >= 3:
        return int(nums[2])
    return None


def _existing_dir(path):
    path = path or os.path.expanduser('~')
    if os.path.isdir(path):
        return path
    probe = path
    while probe and not os.path.isdir(probe):
        parent = os.path.dirname(probe)
        if parent == probe:
            break
        probe = parent
    return probe or '/'


def host_home(run=None):
    """The user's home on the host. Inside Flatpak, sandbox statvfs is not that drive."""
    if not _in_flatpak():
        return os.path.expanduser('~')
    if run is None:
        code, out, _err = _host(['printenv', 'HOME'])
    else:
        code, out, _err = run(['printenv', 'HOME'])
    if code == 0 and out:
        home = out.strip().splitlines()[-1].strip()
        if home.startswith('/'):
            return home
    return os.path.expanduser('~')


def disk_free_bytes(path, run=None):
    """Free bytes on the drive that holds path.

    In the Flatpak sandbox, statvfs sees the sandbox home (often a small quota),
    not the host btrfs volume. Ask the host with df for the real number.
    """
    path = _existing_dir(path)
    if _in_flatpak():
        argv = ['df', '-B1', '-P', path]
        if run is None:
            code, out, _err = _host(argv)
        else:
            code, out, _err = run(argv)
        if code == 0:
            n = _parse_df_avail(out)
            if n is not None:
                return n
        home_argv = ['sh', '-c', 'df -B1 -P "$HOME"']
        if run is None:
            code, out, _err = _host(home_argv)
        else:
            code, out, _err = run(home_argv)
        if code == 0:
            n = _parse_df_avail(out)
            if n is not None:
                return n
    try:
        st = os.statvfs(path)
        return st.f_bavail * st.f_frsize
    except OSError:
        return 0


def _disk_free_bytes(path):
    return disk_free_bytes(path)

# NVIDIA GeForce RTX 30/40/50 (Ampere or newer). Needed by FreeVideo.
_RTX_30_PLUS = re.compile(r'\bRTX\s*(?:30[5-9]0|3[1-9]\d{2}|40\d{2}|50\d{2})\b', re.I)

def _has_nvidia_sysfs(root='/sys/class/drm'):
    try:
        cards = [n for n in os.listdir(root) if re.fullmatch(r'card\d+', n)]
    except OSError:
        return True
    for n in cards:
        try:
            with open(os.path.join(root, n, 'device', 'vendor')) as f:
                if f.read().strip().lower() == '0x10de': return True
        except OSError:
            pass
    return False

_VRAM_BY_NAME = [(r'RTX\s*5090', 32), (r'RTX\s*5080', 16), (r'RTX\s*5070\s*Ti', 16), (r'RTX\s*5070', 12), (r'RTX\s*5060\s*Ti', 16), (r'RTX\s*5060', 8),
                 (r'RTX\s*4090', 24), (r'RTX\s*4080', 16), (r'RTX\s*4070\s*Ti\s*Super', 16), (r'RTX\s*4070', 12), (r'RTX\s*4060', 8),
                 (r'RTX\s*3090', 24), (r'RTX\s*3080\s*Ti', 12), (r'RTX\s*3080', 10), (r'RTX\s*3070', 8), (r'RTX\s*3060\s*Ti', 8), (r'RTX\s*3060', 12), (r'RTX\s*3050', 8),
                 (r'RTX\s*2080\s*Ti', 11), (r'RTX\s*20[6-8]0\s*Super', 8), (r'RTX\s*20[78]0', 8), (r'RTX\s*2060', 6), (r'GTX\s*1080\s*Ti', 11), (r'GTX\s*10[78]0', 8), (r'GTX\s*(1660|1060)', 6), (r'GTX\s*1650', 4)]

def proc_nvidia(root='/proc/driver/nvidia/gpus'):
    # 2.0.1: the NVIDIA kernel driver lists each card here even when nvidia-smi is not installed.
    out = []
    try: ids = sorted(os.listdir(root))
    except OSError: return out
    for i in ids:
        try:
            with open(os.path.join(root, i, 'information')) as f: txt = f.read()
        except OSError: continue
        m = re.search(r'^Model:\s*(.+)$', txt, re.M)
        if not m: continue
        name = m.group(1).strip(); gb = next((g for pat, g in _VRAM_BY_NAME if re.search(pat, name, re.I)), 0)
        out.append({'name': name, 'vram_mb': gb * 1024})
    return out

def _nvidia():
    if _has_nvidia_sysfs():
        code, out, _ = _host(['nvidia-smi', '--query-gpu=name,memory.total,driver_version', '--format=csv,noheader,nounits'])
    else:
        code, out = 1, ''   # 2.0.1: no NVIDIA card, so no nvidia-smi spawn (and no vram-gui log line)
    gpus = []
    if code == 0 and out.strip():
        for line in out.strip().splitlines():
            parts = [p.strip() for p in line.split(',')]
            if len(parts) >= 2:
                name, vram = parts[0], parts[1]
                try:
                    vram_mb = int(float(vram))
                except ValueError:
                    vram_mb = 0
                driver = parts[2] if len(parts) > 2 else ''
                gpus.append({'vendor': 'NVIDIA', 'name': name, 'vram_mb': vram_mb, 'driver': driver,
                             'rtx30plus': bool(_RTX_30_PLUS.search(name))})
        return gpus
    code, out, _ = _host(['lspci'])
    if code == 0:
        for line in out.splitlines():
            if re.search(r'VGA|3D controller|Display controller', line, re.I):
                name = line.split(':', 2)[-1].strip()
                vendor = 'NVIDIA' if re.search(r'NVIDIA|nVidia', name) else 'AMD' if re.search(r'AMD|ATI|Radeon', name) else 'Intel' if re.search(r'Intel', name) else 'unknown'
                rtx = bool(_RTX_30_PLUS.search(name)) if vendor == 'NVIDIA' else False
                gpus.append({'vendor': vendor, 'name': name, 'vram_mb': 0, 'driver': '', 'rtx30plus': rtx})
    return gpus

_PCI_VENDORS = {'0x10de': 'NVIDIA', '0x1002': 'AMD', '0x8086': 'Intel'}


def sysfs_gpus(root='/sys/class/drm'):
    # 2.0: works with no nvidia-smi and no lspci (the Flatpak has neither). Reads /sys only.
    gpus, seen = [], set()
    try:
        cards = sorted(n for n in os.listdir(root) if re.fullmatch(r'card\d+', n))
    except OSError:
        return gpus
    for card in cards:
        dev = os.path.join(root, card, 'device')
        def read(name):
            try:
                with open(os.path.join(dev, name)) as f: return f.read().strip()
            except OSError: return ''
        vendor_id = read('vendor').lower(); real = os.path.realpath(dev)
        if not vendor_id or real in seen: continue
        seen.add(real)
        vendor = _PCI_VENDORS.get(vendor_id, 'unknown')
        vram = read('mem_info_vram_total')
        vram_mb = int(vram) // (1024 * 1024) if vram.isdigit() else 0
        driver = os.path.basename(os.path.realpath(os.path.join(dev, 'driver'))) if os.path.exists(os.path.join(dev, 'driver')) else ''
        note = ''
        if vendor == 'NVIDIA' and driver != 'nvidia':
            note = 'NVIDIA card found, but the NVIDIA driver is not loaded (driver: ' + (driver or 'none') + '). Install the NVIDIA driver to use it for AI.'
        elif vendor == 'NVIDIA':
            note = 'NVIDIA card found, but nvidia-smi is missing, so its memory cannot be read. Install the NVIDIA utilities package (nvidia-smi).'
        name = f'{vendor} GPU ({read("device") or "unknown id"})'
        if vendor == 'NVIDIA' and driver == 'nvidia':
            pn = proc_nvidia()
            if pn:
                name = pn[0]['name']
                if pn[0]['vram_mb']:
                    vram_mb = pn[0]['vram_mb']
                    note = f"NVIDIA card found ({name}). nvidia-smi is not installed, so its memory ({vram_mb // 1024} GB) is taken from the card model. Install nvidia-smi for live readings."
        gpus.append({'vendor': vendor, 'name': name, 'vram_mb': vram_mb, 'driver': driver,
                     'rtx30plus': bool(_RTX_30_PLUS.search(name)), 'source': 'sysfs', 'note': note, 'integrated': vendor in ('AMD', 'Intel') and vram_mb and vram_mb < 4096})
    return gpus


def probe():
    home = host_home()
    gpus = _nvidia()
    if not gpus or all(g.get('vendor') == 'unknown' for g in gpus):
        gpus = sysfs_gpus() or gpus
    ram_mb = _mem_kb() // 1024
    best_vram = max((g.get('vram_mb') or 0) for g in gpus) if gpus else 0
    nvidia = any(g.get('vendor') == 'NVIDIA' for g in gpus)
    amd = any(g.get('vendor') == 'AMD' for g in gpus)
    rtx30plus = any(g.get('rtx30plus') for g in gpus)
    return {
        'cpu': _cpu_model(),
        'cpus': _cpus(),
        'ram_mb': ram_mb,
        'disk_free_bytes': _disk_free_bytes(home),
        'disk_path': home,
        'gpus': gpus,
        'best_vram_mb': best_vram,
        'nvidia': nvidia,
        'amd': amd,
        'rtx30plus': rtx30plus,
        'cpu_only': not nvidia and not amd and best_vram == 0,
    }

def summary(hw=None):
    hw = hw or probe()
    ram = f"{hw['ram_mb'] / 1024:.1f} GB RAM" if hw['ram_mb'] else 'RAM unknown'
    disk = f"{hw['disk_free_bytes'] / (1024**3):.1f} GB free in home" if hw['disk_free_bytes'] else 'disk unknown'
    if hw['gpus']:
        gpu = '; '.join(
            f"{g['name']}" + (f" ({g['vram_mb']} MB VRAM)" if g['vram_mb'] else '')
            for g in hw['gpus']
        )
    else:
        gpu = 'no discrete GPU found'
    return f"{hw['cpu']} ({hw['cpus']} threads), {ram}, {gpu}, {disk}"

def fit(hw, *, min_vram_mb=0, min_ram_mb=0, min_disk_bytes=0, need_nvidia=False, need_rtx30plus=False, tight_vram_mb=0, tight_ram_mb=0):
    """Return (status, reason) where status is 'ok', 'tight', or 'no'."""
    if need_rtx30plus and not hw.get('rtx30plus'):
        return 'no', 'CUDA only. Needs an NVIDIA RTX 30-series or newer GPU.'
    if need_nvidia and not hw.get('nvidia'):
        return 'no', 'Needs an NVIDIA GPU.'
    if min_vram_mb and hw.get('best_vram_mb', 0) and hw['best_vram_mb'] < min_vram_mb:
        # Unknown VRAM (0 from lspci only) is treated as tight, not a hard no.
        if hw['best_vram_mb'] > 0:
            return 'no', f'Needs about {min_vram_mb} MB VRAM; this GPU reports {hw["best_vram_mb"]} MB.'
    if min_ram_mb and hw.get('ram_mb', 0) and hw['ram_mb'] < min_ram_mb:
        return 'no', f'Needs about {min_ram_mb} MB RAM; this machine has {hw["ram_mb"]} MB.'
    if min_disk_bytes and hw.get('disk_free_bytes', 0) and hw['disk_free_bytes'] < min_disk_bytes:
        return 'no', f'Needs about {min_disk_bytes / (1024**3):.1f} GB free disk.'
    tight = []
    if tight_vram_mb and hw.get('best_vram_mb') and hw['best_vram_mb'] < tight_vram_mb:
        tight.append('VRAM is enough but tight')
    if tight_ram_mb and hw.get('ram_mb') and hw['ram_mb'] < tight_ram_mb:
        tight.append('RAM is enough but tight')
    if need_nvidia and hw.get('nvidia') and not hw.get('best_vram_mb'):
        tight.append('NVIDIA GPU found, VRAM not measured')
    if tight:
        return 'tight', '; '.join(tight) + '.'
    return 'ok', 'This machine should handle it.'


def voicebox_variant(hw):
    """Linux image to build. CUDA only on NVIDIA. AMD uses ROCm. Anything else stays on CPU."""
    if hw.get('nvidia'):
        return 'cuda'
    if hw.get('amd'):
        return 'rocm'
    return 'cpu'
