"""Probe the machine AIME is running on: CPU, RAM, disk, GPU vendor/model/VRAM."""
from __future__ import annotations
import os, re, shutil, subprocess

def _run(cmd, timeout=8):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout, p.stderr
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return 127, '', ''

def _host(cmd):
    """Run on the host when AIME is inside the Flatpak sandbox."""
    if os.environ.get('AIME_FLATPAK') == '1' or os.path.exists('/.flatpak-info'):
        spawn = shutil.which('flatpak-spawn') or '/usr/bin/flatpak-spawn'
        if os.path.exists(spawn):
            return _run([spawn, '--host', '--'] + cmd)
    return _run(cmd)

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

def _disk_free_bytes(path):
    try:
        st = os.statvfs(path)
        return st.f_bavail * st.f_frsize
    except OSError:
        return 0

# NVIDIA GeForce RTX 30/40/50 (Ampere or newer). Needed by FreeVideo.
_RTX_30_PLUS = re.compile(r'\bRTX\s*(?:30[5-9]0|3[1-9]\d{2}|40\d{2}|50\d{2})\b', re.I)

def _nvidia():
    code, out, _ = _host(['nvidia-smi', '--query-gpu=name,memory.total,driver_version', '--format=csv,noheader,nounits'])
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

def probe():
    home = os.path.expanduser('~')
    gpus = _nvidia()
    ram_mb = _mem_kb() // 1024
    best_vram = max((g.get('vram_mb') or 0) for g in gpus) if gpus else 0
    nvidia = any(g.get('vendor') == 'NVIDIA' for g in gpus)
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
        'rtx30plus': rtx30plus,
        'cpu_only': not nvidia and best_vram == 0,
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
        return 'no', 'Needs an NVIDIA RTX 30-series or newer GPU.'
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
