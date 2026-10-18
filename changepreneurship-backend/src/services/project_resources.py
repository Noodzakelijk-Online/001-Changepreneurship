"""Private operator-managed resource catalogue. Never fetch remote URLs."""
import json
import os
import re
import unicodedata
from pathlib import Path
from urllib.parse import unquote, urlsplit

from flask import current_app


_MAX_BYTES = 512_000
_HOSTS = frozenset({
    'docs.google.com', 'drive.google.com', 'sites.google.com', 'github.com',
    'manus.im', 'changepreneurship.onrender.com',
    'changepreneurship.noodzakelijkonline.chatgpt.site',
})
_FIELDS = {'id': 80, 'title': 180, 'description': 1200, 'category': 80,
           'kind': 80, 'status': 20, 'url': 2048}


class CatalogueUnavailable(ValueError):
    """Invalid or missing private configuration; details never reach clients."""


def _setting(name):
    return current_app.config.get(name, os.environ.get(name, ''))


def resource_user_allowed(user_id):
    value = _setting('CHANGEPRENEURSHIP_RESOURCE_USER_IDS')
    if not isinstance(value, str) or len(value) > 10_000:
        return False
    entries = value.split(',')
    if not entries or any(not re.fullmatch(r'[1-9][0-9]{0,18}', item.strip()) for item in entries):
        return False
    return type(user_id) is int and user_id in {int(item.strip()) for item in entries}


def _text(value, maximum):
    if (not isinstance(value, str) or not value.strip() or len(value) > maximum
            or any(unicodedata.category(char).startswith('C') for char in value)):
        raise CatalogueUnavailable()
    return value.strip()


def _url(value):
    # Decode repeatedly to detect encoded controls and invitation routes.
    decoded = value
    for _ in range(8):
        following = unquote(decoded)
        if following == decoded:
            break
        decoded = following
    else:
        # Never accept a value whose security-relevant meaning is still hidden
        # behind an unbounded number of encoding layers.
        raise CatalogueUnavailable()
    _text(decoded, 2048)
    if '\\' in decoded or re.search(r'invit(?:e|ation)', decoded, re.IGNORECASE):
        raise CatalogueUnavailable()
    try:
        parts = urlsplit(value)
        if (parts.scheme != 'https' or parts.hostname not in _HOSTS
                or parts.username is not None or parts.password is not None
                or parts.port not in (None, 443)):
            raise CatalogueUnavailable()
    except ValueError as exc:
        raise CatalogueUnavailable() from exc
    return value


def load_resource_catalogue():
    try:
        configured = _setting('CHANGEPRENEURSHIP_RESOURCE_CATALOGUE')
        if not isinstance(configured, str) or not configured.strip():
            raise CatalogueUnavailable()
        path = Path(configured)
        if not path.is_absolute() or not path.is_file():
            raise CatalogueUnavailable()
        with path.open('rb') as source:
            content = source.read(_MAX_BYTES + 1)
        if len(content) > _MAX_BYTES:
            raise CatalogueUnavailable()
        entries = json.loads(content.decode('utf-8'))
        if not isinstance(entries, list) or len(entries) > 100:
            raise CatalogueUnavailable()
        resources, seen = [], set()
        for entry in entries:
            if not isinstance(entry, dict) or set(entry) != set(_FIELDS):
                raise CatalogueUnavailable()
            item = {key: _text(entry[key], limit) for key, limit in _FIELDS.items()}
            if (not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,79}', item['id'])
                    or item['id'] in seen or item['status'] not in {'current', 'archive'}):
                raise CatalogueUnavailable()
            item['url'] = _url(item['url'])
            seen.add(item['id'])
            resources.append(item)
        return resources
    except (OSError, ValueError, UnicodeError, RecursionError) as exc:
        raise CatalogueUnavailable() from exc
