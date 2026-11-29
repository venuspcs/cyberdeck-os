#!/bin/sh
# Runs a desktop tool on the host (outside the sandbox) as the same user: KWin/kglobalaccel, audio, screenshots, input, Ollama.
# pkexec goes through here too, so every root action still shows the host's polkit PASSWORD prompt, once per action.
# AIME itself never runs as root and never stores a password.
exec flatpak-spawn --host --watch-bus "$(basename "$0")" "$@"
