#!/bin/sh
# Desktop tools on the host, as the same user. This is not a privilege boundary.
# sudo/pkexec/su/doas never go through here. Root actions are approved in AIME, then the password is asked each time.
name=$(basename "$0")
case "$name" in
  sudo|pkexec|su|doas|sudoedit)
    echo "AIME blocked host $name. Approve it in the AIME window. The password is asked each time." >&2
    exit 126
    ;;
esac
for a in "$@"; do
  b=${a##*/}
  case "$b" in
    sudo|pkexec|su|doas|sudoedit)
      echo "AIME blocked a host privilege command." >&2
      exit 126
      ;;
  esac
done
exec /usr/bin/flatpak-spawn --host --watch-bus "$name" "$@"
