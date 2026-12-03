#!/bin/sh
# Supply Depot tiles follow the ports that are actually published, and the
# four crash-looping apps get the setting or the stop they need.
set -eu
here=$(CDPATH= cd -- "$(dirname "$0")" && pwd)
# shellcheck source=nomad-supply.sh
. "$here/nomad-supply.sh"

sql=$(supply_tile_sql)
printf '%s\n' "$sql" | grep -q "ui_location = '8086'"
printf '%s\n' "$sql" | grep -q "ui_location = '8084'"
printf '%s\n' "$sql" | grep -q "ui_location = '8082'"
printf '%s\n' "$sql" | grep -q "ui_location = '8087'"
printf '%s\n' "$sql" | grep -q "ui_location = '8083'"
printf '%s\n' "$sql" | grep -q "ui_location = '8088'"
printf '%s\n' "$sql" | grep -q "ui_location = '5000'"
printf '%s\n' "$sql" | grep -q "ui_location = '8085'"
printf '%s\n' "$sql" | grep -q "ui_location = '8089'"
printf '%s\n' "$sql" | grep -q "ui_location = '3100'"
printf '%s\n' "$sql" | grep -q 'is_user_modified = 1'
if printf '%s\n' "$sql" | grep -q "ui_location = '8100'"; then
	echo 'tiles were moved onto the catalog port instead of the running port' >&2
	exit 1
fi

tmpl=$(cat "$here/nomad-supply.yml.in")
printf '%s\n' "$tmpl" | grep -q 'FLATNOTES_AUTH_TYPE=none'
printf '%s\n' "$tmpl" | grep -q 'user: "0:0"'
printf '%s\n' "$tmpl" | grep -q 'HBOX_AUTH_API_KEY_PEPPER=__HBOX_PEPPER__'
printf '%s\n' "$tmpl" | grep -q 'kiwix-serve --address=all --port 8080 /data/\*.zim'
if printf '%s\n' "$tmpl" | grep -q 'command: \["\*\.zim"\]'; then
	echo 'Kiwix still looks for a file named *.zim' >&2
	exit 1
fi

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cat > "$tmp/old.yml" <<'EOF'
services:
  notes:
    image: dullage/flatnotes:latest
    ports:
      - "8085:8080"
    volumes:
      - /data:/data

  filebrowser:
    image: filebrowser/filebrowser:latest
    volumes:
      - /config:/config

  homebox:
    image: homebox:latest
    ports:
      - "3100:7745"

  kiwix:
    image: kiwix:latest
    command: ["*.zim"]

  kolibri:
    image: kolibri:latest
EOF
patch_supply_file "$tmp/old.yml" '0123456789abcdef0123456789abcdef'
patched=$(cat "$tmp/old.yml")
printf '%s\n' "$patched" | grep -q 'FLATNOTES_AUTH_TYPE=none'
printf '%s\n' "$patched" | grep -q 'user: "0:0"'
printf '%s\n' "$patched" | grep -q 'HBOX_AUTH_API_KEY_PEPPER=0123456789abcdef0123456789abcdef'
printf '%s\n' "$patched" | grep -q 'entrypoint: \["sh", "-c"\]'
patch_supply_file "$tmp/old.yml" '0123456789abcdef0123456789abcdef'
if [ "$(cat "$tmp/old.yml")" != "$patched" ]; then
	echo 'patching the supply file twice changed it again' >&2
	exit 1
fi

printf '%s\n' 'NOMAD_APP_KEY=abcd' 'NOMAD_DB_PASSWORD=ef01' 'NOMAD_MYSQL_ROOT=2345' > "$tmp/cred"
CYBERDECK_NOM_CRED=$tmp/cred
ensure_hbox_pepper
pepper=$(awk -F= '$1=="HBOX_AUTH_API_KEY_PEPPER"{print substr($0, index($0,"=")+1)}' "$tmp/cred")
test "${#pepper}" -ge 32
saved=$pepper
ensure_hbox_pepper
again=$(awk -F= '$1=="HBOX_AUTH_API_KEY_PEPPER"{print substr($0, index($0,"=")+1)}' "$tmp/cred")
test "$again" = "$saved"

mkdir -p "$tmp/empty" "$tmp/full"
printf 'x' > "$tmp/full/wiki.zim"
CYBERDECK_ZIM_DIR=$tmp/empty
supply_skip_kiwix kiwix
CYBERDECK_ZIM_DIR=$tmp/full
if supply_skip_kiwix kiwix; then
	echo 'Kiwix was skipped even though a ZIM is present' >&2
	exit 1
fi
CYBERDECK_ZIM_DIR=$tmp/empty
if supply_skip_kiwix notes; then
	echo 'a notes container was treated as Kiwix' >&2
	exit 1
fi
# Meshtastic Web tile uses 9445 unless a host meshtasticd owns it.
CYBERDECK_MESHTASTICD=0
printf '%s\n' "$(supply_tile_sql)" | grep -q "ui_location = '9445'"
# The tiles must be applied again after the Nomad admin wait.
setup="$(dirname "$0")/cyberdeck-nomad-setup"
a=$(grep -n -- '-------- Nomad admin --------' "$setup" | head -1 | cut -d: -f1)
b=$(grep -n 'supply_retile_when_seeded' "$setup" | tail -1 | cut -d: -f1)
[ -n "$a" ] && [ -n "$b" ] && [ "$b" -gt "$a" ]
echo PASS nomad supply
