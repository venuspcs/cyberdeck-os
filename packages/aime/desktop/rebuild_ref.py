"""Turn a spec, a reference file, or a screenshot note into one coding task."""
from __future__ import annotations

import os

MARK = 'AIME REBUILD'
TEXT_LIMIT = 100_000


def read_reference_file(path):
    name = os.path.basename(path)
    lower = name.lower()
    if lower.endswith(('.png', '.jpg', '.jpeg', '.webp', '.gif', '.bmp')):
        return {'kind': 'image', 'name': name, 'text': ''}
    with open(path, 'rb') as fh:
        data = fh.read(TEXT_LIMIT + 1)
    if b'\0' in data:
        return {'kind': 'binary', 'name': name, 'text': ''}
    return {'kind': 'text', 'name': name, 'text': data[:TEXT_LIMIT].decode('utf-8', 'replace')}


def compose_reference(request='', spec='', file_name='', file_text='', screenshot=''):
    parts = [MARK]
    spec = (spec or '').strip()
    file_text = (file_text or '').strip()
    screenshot = (screenshot or '').strip()
    if spec:
        parts.append('Spec:\n' + spec)
    if file_name or file_text:
        parts.append('Reference file %s:\n%s' % (file_name or 'reference', file_text))
    if screenshot:
        parts.append('Screenshot description:\n' + screenshot)
    parts.append('Request:\n' + ((request or '').strip() or 'Rebuild this as a local project.'))
    return '\n\n'.join(parts)
