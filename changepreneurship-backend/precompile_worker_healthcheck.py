"""Prepare the Python imports shared by both Redis heartbeat checks."""

import py_compile
import sys
import sysconfig
from importlib import import_module
from pathlib import Path


def main() -> None:
    # Importing the Redis client modules does not connect to the service.
    for name in ("src.utils.redis_client", "redis.backoff", "redis.retry"):
        import_module(name)

    stdlib = Path(sysconfig.get_path("stdlib")).resolve()
    app_source = Path(__file__).resolve().parent / "src"
    sources = set()
    for module in tuple(sys.modules.values()):
        filename = getattr(module, "__file__", None)
        if not isinstance(filename, str) or not filename.endswith(".py"):
            continue
        source = Path(filename).resolve()
        if source.is_relative_to(stdlib) or source.is_relative_to(app_source):
            sources.add(source)

    for source in sorted(sources):
        py_compile.compile(
            str(source), doraise=True, invalidation_mode=py_compile.PycInvalidationMode.CHECKED_HASH
        )
    print(f"Prepared Python bytecode for {len(sources)} worker healthcheck imports")


if __name__ == "__main__":
    main()
