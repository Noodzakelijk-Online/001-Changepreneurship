"""Explicit fresh-reader helpers for ordinary component regression scenarios.

Concurrency/version-contract tests must use the raw client and capture their
own versions; these helpers deliberately model a newly opened editor.
"""
import re


def _body_with_version(client, path, body):
    match = re.fullmatch(r'(/api(?:/v1)?/venture-builder/components)/([^/]+)(?:/compose)?', path)
    if not match or not isinstance(body, dict) or 'base_version' in body:
        return body
    response = client.get(match[1], query_string={'venture_id': body['venture_id']} if 'venture_id' in body else None)
    # Auth/foreign/malformed-venture tests still exercise the actual write route.
    # The route must reject their ownership boundary regardless of this version.
    version = 1
    if response.status_code == 200:
        component = next((row for row in response.get_json()['components'] if row['id'] == match[2]), None)
        if component:
            version = component['state']['version']
    return {**body, 'base_version': version}


def versioned_post(client, path, *, json, **kwargs):
    return client.post(path, json=_body_with_version(client, path, json), **kwargs)


def versioned_put(client, path, *, json, **kwargs):
    return client.put(path, json=_body_with_version(client, path, json), **kwargs)
