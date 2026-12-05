"""Offerings AIME can install: the video list plus local models this hardware can run.

Nothing in this list is installed unless the user selects it and accepts the license.
MiniMax H3 weights are never offered. Tailscale and Hermes Web Access are not offered.
"""
from __future__ import annotations
from .hardware import fit, voicebox_variant

# Official pins (retrieved 30 November 2026 from project SHA256SUMS / release sha files).
YUE2_APPIMAGE = {
    'url': 'https://github.com/timoncool/YuE2-Studio/releases/download/v5.0.0/YuE2-Studio-5.0.0-linux-x86_64.AppImage',
    'sha256': '5e12d6e49ce72ab479ac9fc20ecd8f7068545c8f7f0215e69ef6a5bd0ca3a282',
    'bytes': 702110200,
    'version': '5.0.0',
}
FREEVIDEO_APPIMAGE = {
    'url': 'https://github.com/FlashML-org/FreeVideo/releases/download/v0.6.19/FreeVideo-Linux-x86_64.AppImage',
    'sha256': '8152d4abed51c973345246620fbc6fd9c4acd652efa5011848ec8e665737482b',
    'bytes': 130451960,
    'version': '0.6.19',
}
# Source archive of tag v0.6.1 (commit 336c6fc). The release file
# voicebox-server-cuda.tar.gz is a Windows bundle, not an image we can load.
VOICEBOX_SOURCE = {
    'url': 'https://github.com/jamiepine/voicebox/archive/336c6fc8b2324cdeafd13cad33b9beb3ded7e242.tar.gz',
    'sha256': 'af2f2b5a0dd6e8a48ca4f297918a0b6cda7ce591adf331a4d36064da45af062c',
    'bytes': 49564071,
    'version': '0.6.1',
    'commit': '336c6fc8b2324cdeafd13cad33b9beb3ded7e242',
}

YUE2_LICENSE = """YuE2 Studio itself is MIT-licensed. The YuE2-3B model weights are CC BY-NC 4.0
with an individual-creator permission (MODEL_LICENSE, 16 September 2026): personal users
and individual musicians may use them and may publish or sell songs they make, as long as
the use is not illegal, harmful or deceptive. Companies need a separate license. This
installer does not put the weights in a public image; they download to your home directory
only after you accept this license.
"""

H3_NOTE = """FreeVideo's code is Apache-2.0. This installer will only fetch the FreeVideo app.
It will not download MiniMax H3 / VDN-H3 weights. The MiniMax H3 Community License
(2 August 2026) excludes the United States, the EU, the UK, and South Korea from its
licensed territory, and also forbids military use. Do not use this app to fetch H3
weights unless you have a separate authorization from MiniMax.
"""

def special_note(tool):
    """Short flag for licenses that are not a plain permissive grant. Empty if none."""
    note = (tool.get('license_note') or '').strip()
    if note:
        return note
    blob = f"{tool.get('license') or ''} {tool.get('license_text') or ''}"
    low = blob.lower()
    if 'cc by-nc' in low or 'non-commercial' in low:
        return 'Non-commercial terms. Read the license before accepting.'
    if 'not licensed' in low or 'not included' in low:
        return 'Restricted license. Read the notice before accepting.'
    return ''


def _tools():
    return [
        {
            'id': 'ollama-qwen3-8b',
            'name': 'Qwen3 8B (Ollama)',
            'kind': 'ollama-model',
            'group': 'Language models',
            'summary': 'Default chat and coding model for an 8 GB NVIDIA card. Replaces paid ChatGPT/Claude chat for everyday work. AIME and Cline can share it.',
            'license': 'Apache-2.0 (Qwen)',
            'license_text': 'Qwen3 weights are offered by Alibaba under Apache License 2.0, which allows use, modification, and redistribution, including commercially. Ollama will pull the official package. No file is stored in the AIME config.',
            'size_bytes': 5_200_000_000,
            'size_label': '~5.2 GB',
            'model': 'qwen3:8b',
            'fit': dict(min_vram_mb=0, min_ram_mb=8000, min_disk_bytes=6_000_000_000, tight_vram_mb=6000, tight_ram_mb=12000),
        },
        {
            'id': 'ollama-qwen3-4b',
            'name': 'Qwen3 4B (Ollama)',
            'kind': 'ollama-model',
            'group': 'Language models',
            'summary': 'Smaller Qwen3 for CPU or low-VRAM machines (laptops without a big GPU). Slower, but fits in about 16 GB of RAM.',
            'license': 'Apache-2.0 (Qwen)',
            'license_text': 'Qwen3 weights are offered by Alibaba under Apache License 2.0. Ollama will pull the official package.',
            'size_bytes': 2_500_000_000,
            'size_label': '~2.5 GB',
            'model': 'qwen3:4b',
            'fit': dict(min_ram_mb=6000, min_disk_bytes=3_000_000_000, tight_ram_mb=8000),
        },
        {
            'id': 'ollama-llama32-3b',
            'name': 'Llama 3.2 3B (Ollama)',
            'kind': 'ollama-model',
            'group': 'Language models',
            'summary': 'Very small local chat model for tight laptops. Weaker at tool use than Qwen3 8B.',
            'license': 'Llama 3.2 Community License',
            'license_text': 'Llama 3.2 is licensed under the Meta Llama 3.2 Community License. Review Meta’s terms before use. Ollama will pull the official package.',
            'size_bytes': 2_000_000_000,
            'size_label': '~2.0 GB',
            'model': 'llama3.2:3b',
            'fit': dict(min_ram_mb=4000, min_disk_bytes=2_500_000_000),
        },
        {
            'id': 'ollama-qwen38-27b',
            'name': 'Qwen 3.8 27B (Ollama)',
            'kind': 'ollama-model',
            'group': 'Language models',
            'summary': 'The large model from the video. About 18 GB. On an 8 GB card it will spill to CPU and be slow for agents and Cline. Only choose this if you accept that.',
            'license': 'Apache-2.0 (Qwen)',
            'license_text': 'Qwen 3.8 is offered under Apache License 2.0. The official Ollama package is about 18 GB (qwen3.8:27b-q4_K_M).',
            'size_bytes': 18_000_000_000,
            'size_label': '~18 GB',
            'model': 'qwen3.8:27b-q4_K_M',
            'fit': dict(min_ram_mb=24000, min_disk_bytes=20_000_000_000, tight_vram_mb=24000, tight_ram_mb=32000),
        },
        {
            'id': 'piper-default-voice',
            'name': 'Piper English voice (AIME speech)',
            'kind': 'piper-voice',
            'group': 'Speech',
            'summary': 'AIME’s default offline text-to-speech. Already used when you turn Voice on. Installs a Piper English voice if one is not present.',
            'license': 'Piper voices: see each voice’s license (often MIT / CC)',
            'license_text': 'Piper is MIT-licensed. Each voice has its own license on the rhasspy/piper-voices repository. AIME will download one English medium voice (~63 MB) into your home directory, with no root.',
            'size_bytes': 63_000_000,
            'size_label': '~63 MB',
            'fit': dict(min_disk_bytes=80_000_000),
        },
        {
            'id': 'voicebox-chatterbox',
            'name': 'Voicebox + Chatterbox (Docker)',
            'kind': 'voicebox',
            'group': 'Speech',
            'summary': 'Local voice cloning (the video’s ElevenLabs stand-in). There is no Linux binary in v0.6.1. AIME builds the repo Dockerfile with docker-compose.yml on NVIDIA (needs the container toolkit / CDI) and docker-compose.rocm.yml on AMD, bound to 127.0.0.1:17493. The Windows server tarballs are not used. Piper stays AIME’s default voice unless you switch it after install.',
            'license': 'MIT (Voicebox). Chatterbox: see Resemble AI license, shown before download.',
            'license_text': 'Voicebox is MIT-licensed (jamiepine/voicebox). Chatterbox is published by Resemble AI; accept its license before the weights download. The server will listen only on 127.0.0.1:17493. There is no official Linux desktop app in v0.6.1. AIME builds the image as your user, with no root.',
            'size_bytes': 4_000_000_000,
            'size_label': 'source build, several GB',
            'artifact': VOICEBOX_SOURCE,
            'fit': dict(min_disk_bytes=8_000_000_000, tight_ram_mb=8000),
        },
        {
            'id': 'yue2-studio',
            'name': 'YuE2 Studio',
            'kind': 'yue2',
            'group': 'Music',
            'summary': 'Local song generator (the video’s Suno stand-in). Linux is published but still called experimental. The AppImage goes in your home directory. Model weights are a separate, optional step with a CC BY-NC notice.',
            'license': 'Studio: MIT. YuE2-3B weights: CC BY-NC 4.0 (individual-creator permission).',
            'license_note': 'Non-commercial weights (CC BY-NC 4.0). Companies need a separate license.',
            'license_text': YUE2_LICENSE,
            'size_bytes': YUE2_APPIMAGE['bytes'],
            'size_label': '~670 MB (app only)',
            'artifact': YUE2_APPIMAGE,
            'fit': dict(min_disk_bytes=YUE2_APPIMAGE['bytes'] + 500_000_000, tight_vram_mb=6000, tight_ram_mb=8000),
        },
        {
            'id': 'yue2-light-weights',
            'name': 'YuE2 3B Light weights (optional)',
            'kind': 'yue2-weights',
            'group': 'Music',
            'summary': 'Optional Light (Q5) model set for YuE2 Studio, about 3 GB. You must accept the CC BY-NC terms first. The studio can also download a set itself after you open it.',
            'license': 'CC BY-NC 4.0 with individual-creator permission',
            'license_note': 'Non-commercial (CC BY-NC 4.0). Companies need a separate license.',
            'license_text': YUE2_LICENSE,
            'size_bytes': 2_800_000_000,
            'size_label': '~2.8 GB',
            'needs': ['yue2-studio'],
            'fit': dict(min_disk_bytes=3_500_000_000, tight_vram_mb=6000),
        },
        {
            'id': 'hermes-local',
            'name': 'Hermes Agent (local Ollama only)',
            'kind': 'hermes',
            'group': 'Agents',
            'summary': 'Optional sibling agent from the video. AIME stays your Cyberdeck OS agent. Hermes will be pointed only at local Ollama (127.0.0.1:11434). Nous cloud login, chat-app bridges, Tailscale, and Hermes Web Access are not installed.',
            'license': 'MIT (Nous Research Hermes Agent)',
            'license_text': 'Hermes Agent is MIT-licensed. This installer only sets up a local, per-user copy pointed at Ollama on 127.0.0.1. It will not sign you into Nous, will not install Telegram/WhatsApp/Discord bridges, and will not install Tailscale or Hermes Web Access.',
            'size_bytes': 400_000_000,
            'size_label': 'a few hundred MB plus the model you already chose',
            'fit': dict(min_ram_mb=4000, min_disk_bytes=500_000_000),
        },
        {
            'id': 'cline',
            'name': 'Cline for VS Code / VSCodium',
            'kind': 'cline',
            'group': 'Coding',
            'summary': 'Open-source coding agent in VS Code or VSCodium, preset to the same local Ollama model AIME uses. Official VS Code, if you want it, comes from Cyberdeck OS Install Extras; this step only adds the extension and localhost settings.',
            'license': 'Apache-2.0 (Cline)',
            'license_text': 'Cline is Apache-2.0. This installer will try `code` or `codium` as your user and write user settings that point Cline at http://127.0.0.1:11434. It will not install Microsoft VS Code itself.',
            'size_bytes': 80_000_000,
            'size_label': 'small extension',
            'fit': dict(min_disk_bytes=200_000_000),
        },
        {
            'id': 'freevideo-app',
            'name': 'FreeVideo app (no H3 weights)',
            'kind': 'freevideo',
            'group': 'Video and images',
            'summary': 'The video’s image/video app, offered only on NVIDIA RTX 30-series or newer. The app is installed. MiniMax H3 weights are not downloaded and are not licensed for use in the United States under the Community License.',
            'license': 'App: Apache-2.0. MiniMax H3 weights are NOT included and are not licensed for the US.',
            'license_note': 'Restricted: H3 weights are not included and are not licensed for the United States.',
            'license_text': H3_NOTE,
            'size_bytes': FREEVIDEO_APPIMAGE['bytes'],
            'size_label': '~124 MB (app only, no video model)',
            'artifact': FREEVIDEO_APPIMAGE,
            'fit': dict(need_rtx30plus=True, min_disk_bytes=FREEVIDEO_APPIMAGE['bytes'] + 200_000_000, min_ram_mb=8000),
        },
    ]


def offerings(hw):
    """Catalog entries annotated with hardware fit. Does not install anything."""
    out = []
    for t in _tools():
        item = dict(t)
        status, reason = fit(hw, **t.get('fit', {}))
        item['fit_status'] = status
        item['fit_reason'] = reason
        item['source'] = 'Recommended'
        item.pop('fit', None)
        if item['id'] == 'voicebox-chatterbox':
            variant = voicebox_variant(hw)
            item['voicebox_variant'] = variant
            if variant == 'rocm':
                item['fit_reason'] = 'AMD GPU: ROCm build. CUDA-only packages are not used. ' + item['fit_reason']
            elif variant == 'cpu':
                item['fit_reason'] = 'CPU build. CUDA-only packages are not used. ' + item['fit_reason']
            else:
                item['fit_reason'] = 'NVIDIA GPU: CUDA build. ' + item['fit_reason']
        out.append(item)
    return out
