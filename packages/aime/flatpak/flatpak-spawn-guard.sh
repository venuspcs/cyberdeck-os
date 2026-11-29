#!/bin/sh
# PATH wrapper. Blocks flatpak-spawn --host sudo/pkexec and then calls the real binary.
for a in "$@"; do
  b=${a##*/}
  case "$b" in
    sudo|pkexec|su|doas|sudoedit)
      echo "AIME blocked a host privilege command. Approve it in the AIME window." >&2
      exit 126
      ;;
  esac
done
exec /usr/bin/flatpak-spawn "$@"
