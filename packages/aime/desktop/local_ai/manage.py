"""Model-list filtering, download confirm text, and uninstall planning.

No Qt and no network. The window asks before it calls these with confirm=True.
"""
from __future__ import annotations
import os


def visible_model_rows(rows, only_fit):
    """When only_fit is set, models that do not fit (including unlabeled ones) stay hidden."""
    out = []
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        if only_fit and not row.get('fit'):
            continue
        out.append(row)
    return out


def batch_download_prompt(rows):
    total = 0.0
    known = True
    names = []
    for row in rows or []:
        names.append(str(row.get('model') or 'model'))
        try:
            total += float(row.get('sizeGB') or 0)
        except (TypeError, ValueError):
            known = False
    size = f'{total:.1f} GB' if known else f'about {total:.1f} GB (some sizes unknown)'
    body = '\n'.join(names)
    return (
        f'Download {len(rows or [])} model(s), total size {size}?\n'
        f'{body}\n'
        'Nothing is downloaded until you confirm.'
    )


def installed_tool_rows(catalog, state):
    """Installed tools, including ones this machine cannot run."""
    state = state or {}
    rows = []
    known = set()
    for tool in catalog or []:
        rec = state.get(tool.get('id'))
        if not isinstance(rec, dict):
            continue
        known.add(tool.get('id'))
        rows.append({
            'id': tool.get('id'),
            'name': tool.get('name') or tool.get('id'),
            'kind': tool.get('kind') or rec.get('kind') or '',
            'model': rec.get('model') or tool.get('model') or '',
            'fit_status': tool.get('fit_status') or '',
            'fit_reason': tool.get('fit_reason') or '',
            'record': rec,
        })
    for tid, rec in state.items():
        if tid in known or not isinstance(rec, dict):
            continue
        rows.append({
            'id': tid,
            'name': rec.get('name') or tid,
            'kind': rec.get('kind') or '',
            'model': rec.get('model') or '',
            'fit_status': 'no',
            'fit_reason': 'not offered on this machine',
            'record': rec,
        })
    return rows


def _inside(path, roots):
    try:
        real = os.path.realpath(path)
    except OSError:
        return False
    for root in roots or []:
        if not root:
            continue
        base = os.path.realpath(root)
        if real == base:
            continue
        if real.startswith(base + os.sep):
            return True
    return False


def plan_uninstall(rows, ids, confirm, roots):
    """Files to delete and Ollama tags to remove. confirm must be True or nothing is planned."""
    if confirm is not True:
        return {'ok': False, 'error': 'confirm the uninstall first', 'ids': [], 'delete': [], 'ollama': []}
    wanted = set(ids or [])
    delete, ollama, chosen = [], [], []
    for row in rows or []:
        if row.get('id') not in wanted:
            continue
        chosen.append(row['id'])
        rec = row.get('record') or {}
        for key in ('path', 'marker'):
            path = rec.get(key)
            if path and _inside(path, roots):
                delete.append(os.path.realpath(path))
        model = row.get('model') or rec.get('model') or ''
        if (row.get('kind') == 'ollama-model' or rec.get('kind') == 'ollama-model') and model:
            ollama.append(model)
    return {'ok': True, 'ids': chosen, 'delete': delete, 'ollama': ollama}


def plan_model_removal(models, confirm):
    """Names to remove after the user confirms. Peer models are left on the other machine."""
    if confirm is not True:
        return {'ok': False, 'error': 'confirm the removal first', 'remove': []}
    remove = []
    for model in models or []:
        if not isinstance(model, dict):
            continue
        if str(model.get('provider') or '').startswith('peer:'):
            continue
        name = str(model.get('model') or '').strip()
        if name:
            remove.append(name)
    return {'ok': True, 'remove': remove}
