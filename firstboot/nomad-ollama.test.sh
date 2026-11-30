#!/bin/sh
# Host Ollama on 11434 must not take the rest of Nomad down, and AIME
# must keep using that one loopback service.
set -eu
here=$(CDPATH= cd -- "$(dirname "$0")" && pwd)
# shellcheck source=nomad-ollama.sh
. "$here/nomad-ollama.sh"

busy=$(render_nomad_compose "$here/nomad-compose.yml.in" 1 appkey dbpass rootpass)
free=$(render_nomad_compose "$here/nomad-compose.yml.in" 0 appkey dbpass rootpass)

printf '%s\n' "$busy" | grep -q 'http://host.docker.internal:11434'
printf '%s\n' "$busy" | grep -q 'host.docker.internal:host-gateway'
if printf '%s\n' "$busy" | grep -q 'nomad_ollama'; then
	echo 'busy port still starts nomad_ollama' >&2
	exit 1
fi
if printf '%s\n' "$busy" | grep -q '127.0.0.1:11434:11434'; then
	echo 'busy port still publishes 11434' >&2
	exit 1
fi
count=$(printf '%s\n' "$busy" | grep -c 'OLLAMA_BASE_URL=http://host.docker.internal:11434')
test "$count" -eq 2

printf '%s\n' "$free" | grep -q 'container_name: nomad_ollama'
printf '%s\n' "$free" | grep -q '127.0.0.1:11434:11434'
printf '%s\n' "$free" | grep -q 'OLLAMA_BASE_URL=http://ollama:11434'
if printf '%s\n' "$free" | grep -q 'depends_on:'; then
	:
fi
if printf '%s\n' "$busy$free" | grep -A20 'nomad_open_webui' | grep -q 'depends_on:'; then
	echo 'open-webui still depends on another service' >&2
	exit 1
fi
if printf '%s\n' "$busy$free" | grep -q -- '- ollama'; then
	echo 'a service still depends on the ollama container' >&2
	exit 1
fi

cfg=$(cat "$here/../packages/aime/src/config.mjs")
router=$(cat "$here/../packages/aime/src/router.mjs")
printf '%s\n' "$busy" | grep -q 'WEBUI_AUTH_TRUSTED_EMAIL_HEADER=X-Cyberdeck-Email'
printf '%s\n' "$busy" | grep -q 'WEBUI_AUTH_TRUSTED_NAME_HEADER=X-Cyberdeck-Name'
printf '%s\n' "$cfg" | grep -q 'http://127.0.0.1:11434/v1'
if printf '%s\n' "$cfg$router" | grep -q '11435'; then
	echo 'AIME discovers a second Ollama port' >&2
	exit 1
fi
echo PASS nomad ollama
