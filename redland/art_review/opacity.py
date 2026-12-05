"""Convert the authored Redland foliage opacity graph to a straight-alpha image."""

from PIL import Image, ImageChops


def pack_foliage_opacity(color, opacity, *, dark_cutoff=.012):
    """Keep the color and store coverage from the linear map and albedo key."""
    rgba = color.convert('RGBA')
    mask = opacity.convert('L')
    if mask.size != rgba.size:
        mask = mask.resize(rgba.size, Image.Resampling.BILINEAR)
    if dark_cutoff:
        values = [i / 255 for i in range(256)]
        linear = [v / 12.92 if v < .04045 else ((v + .055) / 1.055) ** 2.4 for v in values]
        weights = (.2126, .7152, .0722)
        # Keep the mask in floating point until thresholding so the 0.012 key
        # retains its meaning for dark source pixels.
        r, g, b, _ = rgba.split()
        key = Image.new('L', rgba.size)
        key.putdata(bytes(255 if sum(linear[value] * weight
                                      for value, weight in zip(pixel, weights)) > dark_cutoff
                          else 0 for pixel in zip(r.getdata(), g.getdata(), b.getdata())))
        mask = ImageChops.multiply(mask, key)
    rgba.putalpha(mask)
    return rgba
