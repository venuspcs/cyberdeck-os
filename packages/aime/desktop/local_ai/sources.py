"""Optional MCP Registry and Flathub catalogs. Nothing here installs a tool."""
from __future__ import annotations

import json
import os
import re
import urllib.parse
import urllib.request

APP_ID = re.compile(r'^[A-Za-z_][\w.-]{0,200}$')
MCP_URL = 'https://registry.modelcontextprotocol.io/v0/servers?limit=40'
FLATHUB = 'https://flathub.org/api/v2/search'
FLATHUB_TERMS = ('AI', 'LLM', 'speech', 'image')
SECRET = re.compile(r'(?i)(api[_-]?key|token|secret|password|authorization)(\s*[:=]\s*)(\S+)')


def config_dir():
    return os.environ.get('AIME_CONFIG_DIR') or os.path.join(
        os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config'), 'aime')


def preference_path():
    return os.path.join(config_dir(), 'local-ai-sources.json')


def cache_path():
    return os.path.join(config_dir(), 'local-ai-tool-cache.json')


def third_party_enabled(path=None):
    try:
        data = json.load(open(path or preference_path()))
    except (OSError, ValueError, TypeError):
        return False
    return bool(isinstance(data, dict) and data.get('enabled'))


def save_third_party(enabled, path=None):
    dest = path or preference_path()
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    fd = os.open(dest, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w') as handle:
        json.dump({'enabled': bool(enabled)}, handle)
    os.chmod(dest, 0o600)


def read_cache(path=None):
    try:
        data = json.load(open(path or cache_path()))
    except (OSError, ValueError, TypeError):
        return []
    rows = data.get('tools') if isinstance(data, dict) else data
    return [row for row in rows or [] if isinstance(row, dict)]


def write_cache(tools, path=None):
    dest = path or cache_path()
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    fd = os.open(dest, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w') as handle:
        json.dump({'tools': list(tools or [])}, handle)
    os.chmod(dest, 0o600)


def redact(text):
    return SECRET.sub(r'\1\2***', str(text or ''))


def _slug(text):
    return re.sub(r'[^A-Za-z0-9._-]+', '-', str(text or '')).strip('-')[:80] or 'tool'


def _tool(kind, source, name, summary, license_name, size_label, **extra):
    reason = extra.pop('fit_reason', size_label)
    return {
        'id': kind + ':' + _slug(extra.get('flatpak_id') or name),
        'name': name,
        'kind': kind,
        'summary': summary or '',
        'license': license_name or 'see the project page',
        'license_text': extra.pop('license_text', None) or (summary or license_name or ''),
        'size_bytes': 0,
        'size_label': size_label,
        'source': source,
        'fit_status': 'ok',
        'fit_reason': reason,
        **extra,
    }


def mcp_argv(package):
    """The exact command a reviewed MCP package would run. Remote servers have no local command."""
    registry = str(package.get('registryType') or package.get('registry_type') or '').lower()
    ident = str(package.get('identifier') or package.get('name') or '').strip()
    if registry == 'npm' and ident:
        return ['npx', '-y', ident], 'npm', ''
    if registry in ('pypi', 'python') and ident:
        return ['uvx', ident], 'pypi', ''
    if registry in ('docker', 'oci') and ident:
        return ['docker', 'run', '-i', '--rm', ident], 'docker', ''
    return [], registry or 'remote', ''


def parse_mcp(payload):
    if isinstance(payload, dict):
        servers = payload.get('servers') or payload.get('items') or []
    elif isinstance(payload, list):
        servers = payload
    else:
        servers = []
    out = []
    seen = set()
    for item in servers:
        if not isinstance(item, dict):
            continue
        server = item.get('server') if isinstance(item.get('server'), dict) else item
        name = str(server.get('name') or server.get('title') or '').strip()
        if not name or name in seen:
            continue
        seen.add(name)
        packages = [p for p in (server.get('packages') or []) if isinstance(p, dict)]
        remotes = [r for r in (server.get('remotes') or []) if isinstance(r, dict)]
        package = packages[0] if packages else {}
        argv, install_type, _blank = mcp_argv(package)
        remote = str(remotes[0].get('url') or '') if remotes else ''
        if remote and not argv:
            install_type = 'remote'
        keys = []
        for env in package.get('environmentVariables') or package.get('environment_variables') or []:
            if isinstance(env, dict) and env.get('name'):
                keys.append({'name': str(env['name']), 'description': str(env.get('description') or '')[:200]})
        repo = server.get('repository') or {}
        repo_url = repo.get('url') if isinstance(repo, dict) else (repo if isinstance(repo, str) else '')
        version = str(server.get('version') or package.get('version') or '')
        internet = bool(remote)
        reason = install_type + (', uses the internet' if internet else '')
        summary = str(server.get('description') or '')
        detail = summary
        if version:
            detail += f'\nVersion: {version}'
        if repo_url:
            detail += f'\nRepository: {repo_url}'
        if internet:
            detail += '\nThis server uses the internet.'
        out.append(_tool(
            'mcp', 'MCP Registry', name, summary, 'see the registry entry', install_type,
            fit_reason=reason, license_text=detail.strip(),
            version=version, repo=str(repo_url or ''), remote=remote, argv=argv, keys=keys,
            install_type=install_type,
        ))
    return out


def parse_flathub(payload):
    if isinstance(payload, dict):
        hits = payload.get('hits') or payload.get('results') or []
    elif isinstance(payload, list):
        hits = payload
    else:
        hits = []
    out = []
    seen = set()
    for hit in hits:
        if not isinstance(hit, dict):
            continue
        app_id = str(hit.get('app_id') or hit.get('id') or hit.get('flatpakAppId') or '').strip()
        if not APP_ID.match(app_id) or app_id in seen:
            continue
        seen.add(app_id)
        name = str(hit.get('name') or app_id)
        summary = str(hit.get('summary') or hit.get('description') or '')
        license_name = str(hit.get('license') or hit.get('project_license') or hit.get('projectLicense') or 'see Flathub')
        out.append(_tool(
            'flatpak', 'Flathub', name, summary, license_name, 'Flatpak',
            fit_reason='desktop app from Flathub', flatpak_id=app_id,
            license_text=f'{name}\n{summary}\nLicense: {license_name}\nApp id: {app_id}',
        ))
    return out


import platform

TESTSUITE_MANIFEST_URL = 'https://raw.githubusercontent.com/venuspcs/aime-test-suite/main/manifest.json'


def _machine_is_amd64():
    m = (platform.machine() or '').lower()
    return m in ('x86_64', 'amd64')


def _testsuite_fit(entry):
    """Decide fit_status/fit_reason from arch + capability note. Honest, x86-first."""
    arch = str(entry.get('arch') or 'any').lower()
    cap = str(entry.get('capability') or '').strip()
    if arch in ('amd64', 'x86_64') and not _machine_is_amd64():
        return 'no', 'Requires x86_64 (' + (platform.machine() or 'this CPU') + '). Install on the Rig.'
    if cap:
        return 'tight', cap
    return 'ok', 'Installs from the official upstream.'


def parse_testsuite(payload):
    """Map the Test Suite manifest.json into tool rows under the "Test Suite" group."""
    tools = payload.get('tools') if isinstance(payload, dict) else payload
    out = []
    seen = set()
    for t in tools or []:
        if not isinstance(t, dict):
            continue
        tid = str(t.get('id') or '').strip()
        name = str(t.get('name') or tid).strip()
        if not tid or tid in seen:
            continue
        seen.add(tid)
        status, reason = _testsuite_fit(t)
        out.append({
            'id': tid,
            'name': name,
            'kind': 'tool-pack',
            'group': str(t.get('group') or 'Test Suite'),
            'summary': str(t.get('summary') or ''),
            'license': str(t.get('license') or 'see the project page'),
            'license_text': str(t.get('license_text') or (name + ' - ' + str(t.get('license') or '') + '. Installed from its official upstream: ' + str(t.get('upstream') or ''))),
            'size_bytes': int(t.get('size_bytes') or 0),
            'size_label': str(t.get('size_label') or ''),
            'source': 'Test Suite',
            'fit_status': status,
            'fit_reason': reason,
            'arch': str(t.get('arch') or 'any'),
            'capability': str(t.get('capability') or ''),
            'installer': str(t.get('installer') or ''),
            'category': str(t.get('category') or ''),
            'upstream': str(t.get('upstream') or ''),
        })
    return out


def _fetch_json(url, fetch=None, body=None):
    if fetch:
        return fetch(url) if body is None else fetch(url, body)
    data = json.dumps(body).encode() if body is not None else None
    headers = {'accept': 'application/json', 'user-agent': 'AIME'}
    if data is not None:
        headers['content-type'] = 'application/json'
    req = urllib.request.Request(url, data=data, headers=headers, method='POST' if data is not None else 'GET')
    with urllib.request.urlopen(req, timeout=8) as response:
        return json.loads(response.read().decode('utf-8', 'replace') or '{}')


def search_catalogs(fetch=None):
    """Live MCP Registry and Flathub results. The caller decides whether this may run."""
    # Flathub's v2 search is POST-only (a GET answers 405 Method Not Allowed). One failing source no longer hides the others.
    errors = []
    try:
        tools = parse_mcp(_fetch_json(MCP_URL, fetch))
    except Exception as exc:
        tools = []; errors.append(f'MCP Registry: {exc}')
    seen = {t['id'] for t in tools}
    for term in FLATHUB_TERMS:
        try:
            hits = parse_flathub(_fetch_json(FLATHUB, fetch, {'query': term, 'filters': []}))
        except Exception as exc:
            errors.append(f'Flathub {term}: {exc}'); continue
        for tool in hits:
            if tool['id'] in seen:
                continue
            seen.add(tool['id'])
            tools.append(tool)
    try:
        ts = parse_testsuite(_fetch_json(TESTSUITE_MANIFEST_URL, fetch))
        for tool in ts:
            if tool['id'] in seen:
                continue
            seen.add(tool['id'])
            tools.append(tool)
    except Exception as exc:
        errors.append(f'Test Suite: {exc}')
    if not tools and errors:
        raise RuntimeError('; '.join(errors)[:400])
    return tools


def collect_third_party_checked(enabled, fetch=None, cache_file=None):
    """Return (tools, error). No network unless enabled. A failed search keeps the last cache and names the error."""
    if not enabled:
        return [], ''
    try:
        tools = search_catalogs(fetch)
    except Exception as exc:
        return read_cache(cache_file), str(exc)[:300]
    write_cache(tools, cache_file)
    return tools, ''


def collect_third_party(enabled, fetch=None, cache_file=None):
    """No network unless the user turned third-party sources on. A failed search keeps the last cache."""
    tools, _err = collect_third_party_checked(enabled, fetch=fetch, cache_file=cache_file)
    return tools


def sort_with_recommended(tools):
    rank = {'Recommended': 0, 'Test Suite': 1, 'MCP Registry': 2, 'Flathub': 3}
    return sorted(tools or [], key=lambda tool: (rank.get(tool.get('source') or 'Recommended', 9), str(tool.get('name') or '').lower()))


def flatpak_install_argv(app_id):
    if not APP_ID.match(str(app_id or '')):
        raise ValueError('That app id is not valid.')
    return ['flatpak', 'install', '--user', '-y', 'flathub', app_id]


def add_mcp_server(entry, config_path=None):
    """Save a reviewed MCP server. The returned note has no API key."""
    if not isinstance(entry, dict) or not entry.get('name'):
        raise RuntimeError('Review the command before adding this MCP server.')
    path = config_path or os.path.join(config_dir(), 'config.json')
    try:
        current = json.load(open(path))
        if not isinstance(current, dict):
            current = {}
    except (OSError, ValueError, TypeError):
        current = {}
    block = current.get('mcp') if isinstance(current.get('mcp'), dict) else {}
    servers = [row for row in (block.get('servers') or []) if isinstance(row, dict) and row.get('name') != entry['name']]
    argv = [str(part) for part in (entry.get('argv') or [])]
    env = entry.get('env') if isinstance(entry.get('env'), dict) else {}
    servers.append({
        'name': str(entry['name'])[:120],
        'command': argv[0] if argv else '',
        'args': argv[1:],
        'env': {str(k): str(v) for k, v in env.items()},
        'remote': str(entry.get('remote') or ''),
        'usesInternet': bool(entry.get('remote')),
    })
    block['servers'] = servers
    current['mcp'] = block
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w') as handle:
        json.dump(current, handle, indent=2)
    os.chmod(path, 0o600)
    return 'Added MCP server ' + str(entry['name'])
