# Decide whether Project Nomad starts its own Ollama.
# AIME already uses the host service on 127.0.0.1:11434. A second
# container on that port fails the whole compose run. Sourced by
# cyberdeck-nomad-setup. No root and no sudo in here.

ollama_port_busy() {
	if command -v ss >/dev/null 2>&1; then
		ss -ltn 2>/dev/null | awk 'NR > 1 { print $4 }' | grep -Eq '(^|[:.])11434$'
		return
	fi
	if command -v netstat >/dev/null 2>&1; then
		netstat -ltn 2>/dev/null | awk '{ print $4 }' | grep -Eq '(^|[:.])11434$'
		return
	fi
	(echo >/dev/tcp/127.0.0.1/11434) >/dev/null 2>&1
}

# stdin is not used. Args: template busy(0|1) app_key db_pass mysql_root
render_nomad_compose() {
	template=$1
	busy=$2
	app_key=$3
	db_pass=$4
	root_pass=$5
	if [ "$busy" = 1 ]; then
		ollama_url='http://host.docker.internal:11434'
	else
		ollama_url='http://ollama:11434'
	fi
	awk -v busy="$busy" '
		/^[[:space:]]*# OLLAMA_SERVICE$/ {
			if (busy == "1") { skip = !skip; next }
			next
		}
		skip { next }
		{ print }
	' "$template" | sed \
		-e "s/__APP_KEY__/${app_key}/" \
		-e "s/__DB_PASSWORD__/${db_pass}/" \
		-e "s/__MYSQL_ROOT__/${root_pass}/" \
		-e "s|__OLLAMA_BASE_URL__|${ollama_url}|"
}
