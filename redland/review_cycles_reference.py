"""Make a side-by-side comparison from two native captures and a Cycles EXR."""

import argparse
from pathlib import Path

import numpy as np
import OpenEXR
from PIL import Image, ImageDraw, ImageFont


def display_transform(linear, vignette):
    """Match the Redland VICE player at exposure 1.0."""
    height, width = linear.shape[:2]
    x = 2 * (np.arange(width) + .5) / width - 1
    y = 2 * (np.arange(height) + .5) / height - 1
    t = np.clip((x[None, :]**2 + y[:, None]**2 - .35) / 1.15, 0, 1)
    hdr = np.maximum(linear[..., :3], 0) * (1 - vignette * t * t * (3 - 2 * t))[..., None]
    fitted = np.clip(hdr * (2.51 * hdr + .03) / (hdr * (2.43 * hdr + .59) + .14), 0, 1)
    srgb = np.where(fitted <= .0031308, 12.92 * fitted, 1.055 * fitted**(1 / 2.4) - .055)
    return Image.fromarray(np.rint(srgb * 255).astype(np.uint8))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--before', type=Path, required=True)
    parser.add_argument('--after', type=Path, required=True)
    parser.add_argument('--after-label', default='VICE lighting and normals')
    parser.add_argument('--reference', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--reference-png', type=Path)
    parser.add_argument('--vignette', type=float, default=.12)
    args = parser.parse_args()
    if not 0 <= args.vignette <= 1:
        parser.error('--vignette must be between 0 and 1')

    with OpenEXR.File(str(args.reference)) as reference:
        linear = reference.channels()['ViewLayer.Combined'].pixels
        cycles = display_transform(linear, args.vignette)
    if args.reference_png:
        cycles.save(args.reference_png)

    with Image.open(args.before) as source:
        before = source.convert('RGB')
    with Image.open(args.after) as source:
        after = source.convert('RGB')
    if before.size != cycles.size or after.size != cycles.size:
        parser.error('all three renders must have the same dimensions')

    columns = [('VICE baseline', before), (args.after_label, after),
               ('Cycles, same Redland assets', cycles)]
    width, height = before.width // 2, before.height // 2
    heading = 35
    canvas = Image.new('RGB', (3 * width, height + heading), (20, 24, 26))
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.load_default(size=18)
    for index, (label, image) in enumerate(columns):
        left = index * width
        canvas.paste(image.resize((width, height), Image.Resampling.LANCZOS), (left, heading))
        draw.text((left + 10, 7), label, font=font, fill=(245, 246, 248))
    canvas.save(args.output)


if __name__ == '__main__':
    main()
