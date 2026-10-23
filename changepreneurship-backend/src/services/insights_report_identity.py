"""Canonical cache payload/digest shared by settlement and publication.

Private execution claims never belong in provider-controlled report dictionaries.
This helper neither authenticates output nor grants publication authority.
"""
from hashlib import sha256
import json


def _wire_digest(status, headers, body, nonce, incarnation):
    """Fingerprint exact private HTTP framing; never grants disclosure authority."""
    value = [status, headers, body, nonce, incarnation]
    return sha256(json.dumps(value, ensure_ascii=True, allow_nan=False,
        separators=(',', ':')).encode('ascii')).hexdigest()


def snapshot_insights_report(report):
    """Take one detached JSON snapshot and fingerprint exactly its cache payload."""
    if not isinstance(report, dict):
        raise ValueError('Insights report must be a JSON object')
    payload = {key: value for key, value in report.items()
        if key not in {'_metering', '_usage_unverifiable', '_from_cache'}}
    encoded = json.dumps(payload, ensure_ascii=False, separators=(',', ':'),
        sort_keys=True, allow_nan=False)
    return json.loads(encoded), sha256(encoded.encode('utf-8')).hexdigest()
