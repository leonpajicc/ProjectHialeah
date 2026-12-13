"""Fetch and verify the inputs used to refresh the editable arcade."""
import argparse
import hashlib
import json
from pathlib import Path
import urllib.request

import numpy as np
from PIL import Image


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--lobby-library", action="store_true", help="Fetch the locked lobby models")
    args = parser.parse_args()
    name = "lobby-library.json" if args.lobby_library else "review-art-sources.json"
    manifest = json.loads(Path(__file__).with_name(name).read_text())
    args.destination.mkdir(parents=True, exist_ok=True)
    for name, entry in manifest.items():
        target = args.destination/name
        if not target.exists() or hashlib.sha256(target.read_bytes()).hexdigest() != entry["sha256"]:
            request = urllib.request.Request(entry["url"], headers={"User-Agent": "Project Hialeah asset authoring"})
            with urllib.request.urlopen(request, timeout=60) as source:
                contents = source.read()
            if hashlib.sha256(contents).hexdigest() != entry["sha256"]:
                raise ValueError(f"Digest mismatch for {name}")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(contents)
        if name in {"paving-color.jpg","plaster-color.jpg"}:
            # Retain photographed aggregate while calibrating the clean
            # samples to the desired architectural reflectance.
            with Image.open(target) as image:
                srgb = np.asarray(image.convert("RGB"),dtype=np.float32)/255
            rgb = np.where(srgb < .04045, srgb/12.92, ((srgb+.055)/1.055)**2.4)
            lum = rgb @ np.array([.2126,.7152,.0722],dtype=np.float32)
            center = np.median(lum)
            finish = np.array((.53,.49,.42) if name.startswith("paving") else (.64,.62,.56))
            variation = np.clip(.31*(lum/center-1),-.12,.12)[...,None]
            adjusted = finish*(1+variation)
            encoded = np.rint((1.055*adjusted**(1/2.4)-.055)*255).astype(np.uint8)
            Image.fromarray(encoded).save(target.with_name("runtime-"+name),quality=96,subsampling=0)
        if name.endswith(".png"):
            with Image.open(target) as original:
                if name.endswith("-normal.png"):
                    data = original.convert("RGB")
                else:
                    # Roughness downloads are 16-bit grayscale. Scale the actual
                    # samples before quantizing rather than clipping them to white.
                    if original.mode.startswith("I"):
                        data = Image.fromarray(np.rint(np.asarray(original)/257).astype(np.uint8))
                    else:
                        data = original.convert("L")
                data.save(target.with_name("runtime-"+name), optimize=True)


if __name__ == "__main__":
    main()
