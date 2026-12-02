#!/bin/sh
# Only the desktop app calls this, after the approval screen.
# pkexec asks for the password every time. AIME does not cache root.
exec /usr/bin/flatpak-spawn --host --watch-bus /usr/bin/pkexec "$@"
