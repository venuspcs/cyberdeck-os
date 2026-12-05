#!/bin/sh
# New installs check for software updates automatically, once a day,
# and apply system updates immediately.
set -eu
root=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
updates=$(cat "${root}/branding/image/PlasmaDiscoverUpdates")
discover=$(cat "${root}/branding/image/discoverrc")
printf '%s\n' "${updates}" | grep -q '^UseUnattendedUpdates=true$'
printf '%s\n' "${updates}" | grep -q '^RequiredNotificationInterval=86400$'
printf '%s\n' "${discover}" | grep -q '^UseOfflineUpdates=false$'
apply=$(cat "${root}/installer/cyberdeck-apply-image")
printf '%s\n' "${apply}" | grep -q '/etc/xdg/PlasmaDiscoverUpdates'
printf '%s\n' "${apply}" | grep -q '/etc/xdg/discoverrc'
config=$(cat "${root}/build/amd64/auto/config")
printf '%s\n' "${config}" | grep -q 'etc/xdg/PlasmaDiscoverUpdates'
printf '%s\n' "${config}" | grep -q 'etc/xdg/discoverrc'
echo "discover update defaults passed"
