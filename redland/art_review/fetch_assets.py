"""Fetch the checksum-locked art review assets into a separate cache."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

from tools.prepare_gravel import acquire


def fetch_assets(root):
    root = root.resolve()
    manifest = Path(__file__).with_name('sources.json')
    items = json.loads(manifest.read_text())

    def download(item):
        name, record = item
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        acquire(dict(record, name=target.name), target.parent)

    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(download, items.items()))
    print(f'Verified {len(items)} source files in {root}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    fetch_assets(args.output)


if __name__ == '__main__':
    main()
