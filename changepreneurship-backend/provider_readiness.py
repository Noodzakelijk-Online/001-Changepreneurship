"""Print a credential-safe provider-readiness diagnostic as JSON."""
from __future__ import annotations

import json

from src.utils.provider_readiness import provider_readiness


def main() -> int:
    result = provider_readiness()
    print(json.dumps(result, indent=2, sort_keys=True))
    ready = bool(
        result["provider_configured"]
        and result["model_configured"]
        and result["pricing_configured"]
        and result["provider_feature_enabled"]
    )
    return 0 if ready else 2


if __name__ == "__main__":
    raise SystemExit(main())
