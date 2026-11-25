import hashlib
import re
import sys
import tomllib
import urllib.parse
import urllib.request
from pathlib import Path

from packaging.markers import Marker
from packaging.tags import sys_tags
from packaging.utils import canonicalize_name, parse_wheel_filename
from packaging.version import Version


WHEEL_HOST = 'files.pythonhosted.org'


def download(item, destination):
    digest = item['hashes']['sha256']
    expected_size = item['size']
    if not re.fullmatch(r'[0-9a-f]{64}', digest) or not isinstance(expected_size, int) or expected_size <= 0:
        raise ValueError(f'Missing wheel size or checksum for {destination.name}')
    content_hash = hashlib.sha256()
    with urllib.request.urlopen(item['url'], timeout=90) as response, destination.open('xb') as output:
        if response.geturl() != item['url']:
            raise ValueError(f'Unexpected redirect for {destination.name}')
        size = 0
        while block := response.read(1 << 20):
            size += len(block)
            if size > expected_size:
                raise ValueError(f'Unexpected download size for {destination.name}')
            content_hash.update(block)
            output.write(block)
    if size != expected_size or content_hash.hexdigest() != digest:
        raise ValueError(f'Wheel identity did not match the resolver lock for {destination.name}')
    return digest


def materialize(lockfile, output, requirements):
    inventory = tomllib.loads(lockfile.read_text(encoding='utf-8'))
    if inventory['lock-version'] != '1.0':
        raise ValueError('Unsupported Python lock format')
    platform_order = {tag: rank for rank, tag in enumerate(sys_tags())}
    output.mkdir()
    installed = {}
    for package in inventory['packages']:
        if 'marker' in package and not Marker(package['marker']).evaluate():
            continue
        name = canonicalize_name(package['name'])
        version = Version(package['version'])
        if name in installed:
            raise ValueError(f'More than one active release pin for {name}')
        candidates = []
        for wheel in package.get('wheels', []):
            url = urllib.parse.urlsplit(wheel['url'])
            if url.scheme != 'https' or url.netloc != WHEEL_HOST:
                raise ValueError(f'Wheel for {name} uses an unexpected distribution host')
            filename = url.path.rsplit('/', 1)[-1]
            distribution, parsed_version, _, tags = parse_wheel_filename(filename)
            if distribution != name or parsed_version != version:
                raise ValueError(f'Distribution metadata differs from its wheel filename for {name}')
            ranks = [platform_order[tag] for tag in tags if tag in platform_order]
            if ranks:
                candidates.append((min(ranks), filename, wheel))
        if not candidates:
            raise ValueError(f'No wheel for this platform for {name}=={version}')
        _, chosen, wheel = min(candidates, key=lambda item: item[:2])
        digest = download(wheel, output / chosen)
        installed[name] = f'{name}=={version} --hash=sha256:{digest}'
    if not installed:
        raise ValueError('The wheelhouse is empty')
    requirements.write_text('\n'.join(installed.values()) + '\n', encoding='ascii')
    return len(installed)


if __name__ == '__main__':
    count = materialize(*(Path(name) for name in sys.argv[1:]))
    print(f'CI_UV_PUBLISHED_WHEELHOUSE {count} wheels verified by SHA-256')
