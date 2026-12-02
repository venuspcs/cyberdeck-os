# Point Project NOMAD at the host meshtasticd web UI, and keep NOMAD
# from starting a second radio daemon. Sourced by cyberdeck-nomad-setup.

meshtastic_web_url() {
	printf '%s\n' 'https://localhost:9443'
}

host_meshtasticd_present() {
	case "${CYBERDECK_MESHTASTICD:-}" in
		1) return 0 ;;
		0) return 1 ;;
	esac
	[ -x /usr/bin/meshtasticd ] && return 0
	[ -f /lib/systemd/system/meshtasticd.service ] && return 0
	[ -f /usr/lib/systemd/system/meshtasticd.service ] && return 0
	return 1
}

# ui_location uses NOMAD's scheme:port form so the Open link is https://<host>:9443.
# is_user_modified stops the catalog seeder from writing 8450 back.
# custom_url is set only when that column exists.
nomad_meshtastic_sql() {
	have_custom=${1:-0}
	cat <<EOF
UPDATE services
SET ui_location = 'https:9443',
    is_user_modified = 1
WHERE service_name IN ('nomad_meshtastic_web', 'nomad_meshtasticd')
   OR friendly_name LIKE 'Meshtastic%';
EOF
	if [ "$have_custom" = 1 ]; then
		cat <<EOF
UPDATE services
SET custom_url = 'https://localhost:9443'
WHERE service_name IN ('nomad_meshtastic_web', 'nomad_meshtasticd')
   OR friendly_name LIKE 'Meshtastic%';
EOF
	fi
}

# Skip NOMAD's Meshtastic container when the host daemon owns the radio.
supply_skip_meshtastic() {
	svc=$1
	if [ "$svc" = meshtastic ] && host_meshtasticd_present; then
		return 0
	fi
	return 1
}
