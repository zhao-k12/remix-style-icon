"""Extract reference SVGs from a verified snapshot or a local Remix Icon checkout."""

import argparse
import hashlib
import json
from pathlib import Path
import re

DEFAULT_REGISTRY = Path(__file__).resolve().parents[2] / "UI-design-skill" / "registries" / "icons"
SHA256 = re.compile(r"[0-9a-f]{64}")
ICON_NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def require_hash(value):
    if not isinstance(value, str) or not SHA256.fullmatch(value):
        raise ValueError("expected a SHA-256 identifier")
    return value


def read_verified(path, expected):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != require_hash(expected):
        raise ValueError(f"checksum mismatch: {path.name}")
    return data


def from_registry(registry, names):
    pointer = json.loads((registry / "current.json").read_text(encoding="utf-8"))
    snapshot = registry / "snapshots" / require_hash(pointer["snapshotSha256"])
    manifest = json.loads((snapshot / "manifest.json").read_text(encoding="utf-8"))
    index = json.loads(read_verified(snapshot / "registry.json", manifest["files"]["registry.json"]))
    extracted = {}
    for name in names:
        item = index["icons"].get(f"remix.{name}")
        if item is None:
            raise ValueError(f"icon not found in {index['sourceVersion']}: {name}")
        digest = require_hash(item["svgSha256"])
        extracted[f"{name}.svg"] = read_verified(registry / "objects" / f"{digest}.svg", digest)
    return index["sourceVersion"], extracted


def from_checkout(root, names):
    icons = root / "icons"
    if not icons.is_dir():
        raise ValueError(f"expected an icons directory in the Remix Icon checkout: {root}")
    extracted = {}
    for name in names:
        filename = f"{name}.svg"
        matches = list(icons.rglob(filename))
        if len(matches) != 1:
            raise ValueError(f"expected one match for {filename} in {icons}; found {len(matches)}")
        extracted[filename] = matches[0].read_bytes()
    return f"Remix Icon checkout: {root}", extracted


def write_references(source, extracted, output):
    paths = {output / name: data for name, data in extracted.items()}
    for path, data in paths.items():
        if path.exists() and path.read_bytes() != data:
            raise ValueError(f"existing reference differs: {path.name}")
    output.mkdir(parents=True, exist_ok=True)
    for path, data in paths.items():
        if not path.exists():
            with path.open("xb") as target:
                target.write(data)
    print(source)
    for path in paths:
        print(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="directory for temporary reference SVGs")
    parser.add_argument("names", nargs="+", help="official names such as steering-2-line")
    sources = parser.add_mutually_exclusive_group()
    sources.add_argument("--registry", type=Path,
                         help="icon registry with current.json, snapshots and objects")
    sources.add_argument("--remix-root", type=Path,
                         help="root of a local Remix Icon checkout containing icons/")
    args = parser.parse_args()
    try:
        for name in args.names:
            if not ICON_NAME.fullmatch(name):
                raise ValueError(f"invalid Remix filename: {name}")
        if args.remix_root is not None:
            source, extracted = from_checkout(args.remix_root, args.names)
        else:
            registry = args.registry or DEFAULT_REGISTRY
            if args.registry is None and not (registry / "current.json").is_file():
                raise ValueError("no local registry found; pass --remix-root or --registry")
            source, extracted = from_registry(registry, args.names)
        write_references(source, extracted, args.output)
    except (OSError, KeyError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
