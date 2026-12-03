#!/bin/bash
# Point NOMAD's tiles at the Supply Depot ports that are actually open,
# and keep Flatnotes, File Browser, Homebox, and Kiwix from crash-looping.
# Run directly on an existing install: sudo /usr/sbin/cyberdeck-nomad-supply-fix
# shellcheck disable=SC2329
set -u

supply_cred() {
	printf '%s\n' "${CYBERDECK_NOM_CRED:-/library/nomad/credentials}"
}

supply_yml() {
	printf '%s\n' "${CYBERDECK_SUPPLY_YML:-/library/nomad/supply.yml}"
}

zim_dir() {
	printf '%s\n' "${CYBERDECK_ZIM_DIR:-/library/nomad/storage/zim}"
}

# 64 hex characters is 32 bytes. Homebox refuses a shorter pepper.
ensure_hbox_pepper() {
	cred=$(supply_cred)
	hbox_pepper=""
	if [ -f "$cred" ]; then
		hbox_pepper=$(awk -F= '$1=="HBOX_AUTH_API_KEY_PEPPER" { print substr($0, index($0, "=") + 1); exit }' "$cred")
	fi
	if [ "${#hbox_pepper}" -ge 32 ]; then
		return 0
	fi
	[ -f "$cred" ] || return 1
	hbox_pepper=$(openssl rand -hex 32)
	printf 'HBOX_AUTH_API_KEY_PEPPER=%s\n' "$hbox_pepper" >> "$cred"
	chmod 600 "$cred" 2>/dev/null || true
}

# Catalog rows keep their names. The number is the host port in supply.yml.
supply_tile_sql() {
	cat <<'EOF'
UPDATE services SET ui_location = '8086', is_user_modified = 1 WHERE service_name = 'nomad_cyberchef';
UPDATE services SET ui_location = '8084', is_user_modified = 1 WHERE service_name = 'nomad_it_tools';
UPDATE services SET ui_location = '8082', is_user_modified = 1 WHERE service_name = 'nomad_excalidraw';
UPDATE services SET ui_location = '8087', is_user_modified = 1 WHERE service_name = 'nomad_stirling_pdf';
UPDATE services SET ui_location = '8083', is_user_modified = 1 WHERE service_name IN ('nomad_calibreweb', 'nomad_calibre_web');
UPDATE services SET ui_location = '8088', is_user_modified = 1 WHERE service_name IN ('nomad_kolibri', 'nomad_kolibri_2');
UPDATE services SET ui_location = '5000', is_user_modified = 1 WHERE service_name = 'nomad_libretranslate' OR friendly_name LIKE 'LibreTranslate%';
UPDATE services SET ui_location = '8085', is_user_modified = 1 WHERE service_name = 'nomad_flatnotes';
UPDATE services SET ui_location = '8089', is_user_modified = 1 WHERE service_name = 'nomad_filebrowser';
UPDATE services SET ui_location = '3100', is_user_modified = 1 WHERE service_name = 'nomad_homebox';
EOF
	# NOMAD's own Meshtastic Web container is on host port 9445. With a host
	# meshtasticd, nomad-meshtastic.sh points the tile at 9443 instead.
	if ! { type host_meshtasticd_present >/dev/null 2>&1 && host_meshtasticd_present; }; then
		cat <<'EOF'
UPDATE services SET ui_location = '9445', is_user_modified = 1 WHERE service_name = 'nomad_meshtastic_web' OR friendly_name LIKE 'Meshtastic%';
EOF
	fi
}

kiwix_has_zim() {
	dir=$(zim_dir)
	[ -d "$dir" ] || return 1
	find "$dir" -maxdepth 1 -type f -name '*.zim' -print -quit | grep -q .
}

supply_skip_kiwix() {
	[ "$1" = kiwix ] || return 1
	kiwix_has_zim && return 1
	return 0
}

patch_supply_file() {
	dest=$1
	pepper=$2
	python3 - "$dest" "$pepper" <<'PY'
import pathlib, sys
path, pepper = sys.argv[1], sys.argv[2]
text = pathlib.Path(path).read_text()
lines = text.splitlines(keepends=True)

def span(name):
    start = None
    for i, line in enumerate(lines):
        if line.startswith(f"  {name}:"):
            start = i
            break
    if start is None:
        return None
    end = len(lines)
    for j in range(start + 1, len(lines)):
        line = lines[j]
        if line.startswith("  ") and not line.startswith("   ") and line.rstrip("\n").endswith(":"):
            end = j
            break
    return start, end

def add_env(block, item):
    if item in block:
        return block
    line = "      - " + item + "\n"
    if "    environment:\n" in block:
        return block.replace("    environment:\n", "    environment:\n" + line, 1)
    if "    volumes:\n" in block:
        return block.replace("    volumes:\n", "    environment:\n" + line + "    volumes:\n", 1)
    return block + "    environment:\n" + line

def put(name, edit):
    found = span(name)
    if found is None:
        return
    start, end = found
    block = "".join(lines[start:end])
    new = edit(block)
    if new != block:
        lines[start:end] = [new]

def notes(block):
    return add_env(block, "FLATNOTES_AUTH_TYPE=none")

def browser(block):
    if "\n    user:" in block or block.startswith("    user:"):
        return block
    return block.replace("\n    image:", '\n    user: "0:0"\n    image:', 1)

def home(block):
    if "HBOX_AUTH_API_KEY_PEPPER=" in block:
        out = []
        for line in block.splitlines(keepends=True):
            if "HBOX_AUTH_API_KEY_PEPPER=" in line:
                indent = line.split("-", 1)[0]
                line = indent + "- HBOX_AUTH_API_KEY_PEPPER=" + pepper + "\n"
            out.append(line)
        return "".join(out)
    return add_env(block, "HBOX_AUTH_API_KEY_PEPPER=" + pepper)

def kiwix(block):
    if "kiwix-serve" in block and "entrypoint:" in block:
        return block
    old = 'command: ["*.zim"]\n'
    new = 'entrypoint: ["sh", "-c"]\n    command: ["exec kiwix-serve --address=all --port 8080 /data/*.zim"]\n'
    if old in block:
        return block.replace(old, new, 1)
    return block

put("notes", notes)
put("filebrowser", browser)
put("homebox", home)
put("kiwix", kiwix)
pathlib.Path(path).write_text("".join(lines))
PY
}

apply_supply_tiles() {
	command -v docker >/dev/null 2>&1 || return 0
	docker info >/dev/null 2>&1 || return 0
	docker ps --format '{{.Names}}' 2>/dev/null | grep -qx nomad_mysql || return 0
	cred=$(supply_cred)
	db_pass=$(awk -F= '$1=="NOMAD_DB_PASSWORD" { print substr($0, index($0, "=") + 1); exit }' "$cred" 2>/dev/null || true)
	[ -n "$db_pass" ] || return 0
	echo "Pointing NOMAD's tiles at the Supply Depot ports."
	supply_tile_sql | docker exec -i -e MYSQL_PWD="$db_pass" nomad_mysql \
		mysql -unomad_user nomad \
		|| echo "Could not update NOMAD's Supply Depot links yet." >&2
}

# NOMAD seeds its services table only after its admin answers, so the first
# apply_supply_tiles can match zero rows. Wait for the rows, then apply again.
supply_retile_when_seeded() {
	tries=${1:-24}
	command -v docker >/dev/null 2>&1 || return 0
	cred=$(supply_cred)
	db_pass=$(awk -F= '$1=="NOMAD_DB_PASSWORD" { print substr($0, index($0, "=") + 1); exit }' "$cred" 2>/dev/null || true)
	[ -n "$db_pass" ] || return 0
	n=0
	while [ "$n" -lt "$tries" ]; do
		rows=$(docker exec -e MYSQL_PWD="$db_pass" nomad_mysql mysql -unomad_user nomad -N \
			-e "SELECT COUNT(*) FROM services WHERE service_name LIKE 'nomad_%'" 2>/dev/null || echo 0)
		if [ "${rows:-0}" -gt 0 ] 2>/dev/null; then
			apply_supply_tiles || true
			ui_bin=/usr/sbin/cyberdeck-nomad-update-ui
			[ -f "$ui_bin" ] || ui_bin="$(CDPATH= cd -- "$(dirname "$0")" && pwd)/cyberdeck-nomad-update-ui"
			[ -f "$ui_bin" ] && { sh "$ui_bin" apply || true; }
			return 0
		fi
		n=$((n + 1))
		sleep 5
	done
	echo "NOMAD's services table was still empty. Run: sudo cyberdeck-nomad-supply-fix" >&2
	return 0
}

supply_compose() {
	yml=$(supply_yml)
	if docker compose version >/dev/null 2>&1; then
		docker compose -f "$yml" "$@"
	elif command -v docker-compose >/dev/null 2>&1; then
		docker-compose -f "$yml" "$@"
	else
		return 1
	fi
}

supply_fix_existing() {
	if ! ensure_hbox_pepper; then
		echo "Homebox pepper was not saved. $(supply_cred) is missing." >&2
	fi
	yml=$(supply_yml)
	if [ -f "$yml" ] && [ -n "${hbox_pepper:-}" ]; then
		patch_supply_file "$yml" "$hbox_pepper"
	fi
	dir=$(zim_dir)
	mkdir -p "$dir" /library/nomad/storage/filebrowser 2>/dev/null || true
	if [ -d /library/nomad/storage/filebrowser ]; then
		chown -R root:root /library/nomad/storage/filebrowser 2>/dev/null || true
	fi
	if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
		if kiwix_has_zim; then
			supply_compose up -d --no-deps --force-recreate kiwix || true
		else
			echo "No ZIM files in $(zim_dir). Kiwix stays stopped until one is added."
			docker stop nomad_kiwix_server >/dev/null 2>&1 || true
			docker update --restart=no nomad_kiwix_server >/dev/null 2>&1 || true
		fi
		if [ -f "$yml" ]; then
			supply_compose up -d --no-deps --force-recreate notes filebrowser homebox || true
		fi
	fi
	apply_supply_tiles || true
	ui_bin=/usr/sbin/cyberdeck-nomad-update-ui
	if [ ! -f "$ui_bin" ]; then
		ui_bin="$(CDPATH= cd -- "$(dirname "$0")" && pwd)/cyberdeck-nomad-update-ui"
	fi
	if [ -f "$ui_bin" ]; then
		sh "$ui_bin" apply || true
	fi
}

case "$(basename "$0")" in
	cyberdeck-nomad-supply-fix)
		supply_fix_existing
		;;
	nomad-supply.sh)
		if [ "${1:-}" = fix ]; then
			supply_fix_existing
		fi
		;;
esac
