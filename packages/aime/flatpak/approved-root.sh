#!/bin/sh
# Only the desktop app calls this, after the approval screen.
# pkexec asks for the password every time. AIME does not cache root.
exec flatpak-spawn --host --watch-bus pkexec "$@"
