#!/usr/bin/env python3
# Copyright (c) 2026 Michele Dipace <michele.dipace@kaffeine.net>
# SPDX-License-Identifier: MIT
#
# The logo in the preferences program, built into it so that nothing has
# to be installed beside it.
#
#   scripts/make-logo.py   assets/logo/edgesnap-logo-1024.png
#                          -> prefs/es_logo.h        48 pixels tall, beside
#                             the buttons on AmigaOS 4 and MorphOS
#                          -> prefs/es_logo_about.h  96 pixels tall, in the
#                             About window on AROS, as on AmigaOS 3
#
# A program includes one of the two: they define the same names. Two forms
# of the same picture in each, ES_LOGO_H pixels tall:
#   es_logo_argb    32-bit ARGB with its alpha, for bitmap.image on
#                   AmigaOS 4 (define ES_LOGO_WANT_ARGB)
#   es_logo_body    a 4-plane interleaved ILBM body and its 16 colours,
#                   colour 0 transparent and 15 greys, for MUI's and
#                   Zune's Bodychunk class (define ES_LOGO_WANT_PLANAR)
#
# Needs Pillow. The headers are committed, so a build does not.

import os
import sys

from PIL import Image, ImageChops, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "assets", "logo", "edgesnap-logo-1024.png")
OUT = (("es_logo.h", 48), ("es_logo_about.h", 96))
DEPTH = 4
GREYS = (1 << DEPTH) - 1     # colour 0 is the transparent one
ALPHA_CUT = 96               # below this a pixel is background
FILL = 15                    # source pixels: gaps this thin get filled
ALPHA_GAMMA = 0.6            # < 1 makes soft edges firmer


def fill_gaps(im):
    """The circuit traces on the mug are thin transparent cuts: at 48
    pixels they average into a grey veil with streaks. Close them in the
    alpha and give the filled pixels the darkest colour around them."""
    alpha = im.split()[3]
    closed = alpha.filter(ImageFilter.MaxFilter(FILL)).filter(
        ImageFilter.MinFilter(FILL))
    rgb = im.convert("RGB")
    dark = rgb.filter(ImageFilter.MinFilter(FILL))
    filled = ImageChops.subtract(closed, alpha).point(
        lambda v: 255 if v > 0 else 0)
    out = Image.composite(dark, rgb, filled).convert("RGBA")
    out.putalpha(ImageChops.lighter(alpha, closed))
    return out


def firm(im):
    """Firmer alpha and a light sharpening after the reduction, so the
    small picture keeps its outline instead of fading into the window."""
    r, g, b, a = im.split()
    a = a.point(lambda v: min(255, int(255 * ((v / 255) ** ALPHA_GAMMA))))
    im = Image.merge("RGBA", (r, g, b, a))
    return im.filter(ImageFilter.UnsharpMask(radius=1, percent=80,
                                             threshold=0))


def write(name, height):
    im = Image.open(SRC).convert("RGBA")
    im = fill_gaps(im.crop(im.getbbox()))
    width = max(1, round(im.width * height / im.height))
    im = firm(im.resize((width, height), Image.LANCZOS))
    px = im.load()

    argb = []
    index = []
    for y in range(height):
        for x in range(width):
            r, g, b, a = px[x, y]
            argb.append((a << 24) | (r << 16) | (g << 8) | b)
            if a < ALPHA_CUT:
                index.append(0)
            else:
                lum = (r * 299 + g * 587 + b * 114) // 1000
                index.append(1 + round(lum * (GREYS - 1) / 255))

    # ILBM: each row holds every plane in turn, a plane's row padded to
    # a whole number of 16-bit words.
    bpr = ((width + 15) // 16) * 2
    body = []
    for y in range(height):
        for plane in range(DEPTH):
            row = [0] * bpr
            for x in range(width):
                if (index[y * width + x] >> plane) & 1:
                    row[x // 8] |= 0x80 >> (x % 8)
            body.extend(row)

    colours = [0, 0, 0]
    for i in range(GREYS):
        v = round(i * 255 / (GREYS - 1))
        colours += [v, v, v]

    def rows(values, fmt, per):
        out = []
        for i in range(0, len(values), per):
            out.append("    " + ", ".join(fmt % v for v in values[i:i + per]) + ",")
        return out

    lines = [
        "/* prefs/%s - made by scripts/make-logo.py from" % name,
        " * assets/logo/edgesnap-logo-1024.png. Do not edit: run the script.",
        " * Define ES_LOGO_WANT_ARGB or ES_LOGO_WANT_PLANAR before including",
        " * it, for the form the system draws. */",
        "",
        "#ifndef EDGESNAP_ES_LOGO_H",
        "#define EDGESNAP_ES_LOGO_H",
        "",
        "#define ES_LOGO_W %d" % width,
        "#define ES_LOGO_H %d" % height,
        "",
        "/* unsigned int, not long: 32 bits on every system, AROS x86_64 and",
        " * aarch64 included, where ULONG is 32 bits but long is 64. */",
        "",
        "#ifdef ES_LOGO_WANT_ARGB",
        "/* 0xAARRGGBB, row by row. */",
        "static const unsigned int es_logo_argb[%d] = {" % len(argb),
    ]
    lines += rows(argb, "0x%08XU", 6)
    lines += [
        "};",
        "#endif",
        "",
        "#ifdef ES_LOGO_WANT_PLANAR",
        "#define ES_LOGO_DEPTH %d" % DEPTH,
        "/* Uncompressed interleaved ILBM body, %d bytes a plane row. */" % bpr,
        "static const unsigned char es_logo_body[%d] = {" % len(body),
    ]
    lines += rows(body, "0x%02X", 12)
    lines += [
        "};",
        "/* RGB32 triplets: each 8-bit value repeated in all four bytes. */",
        "static const unsigned int es_logo_colors[%d] = {" % len(colours),
    ]
    lines += rows([v * 0x01010101 for v in colours], "0x%08XU", 6)
    lines += [
        "};",
        "#endif",
        "",
        "#endif /* EDGESNAP_ES_LOGO_H */",
    ]
    with open(os.path.join(ROOT, "prefs", name), "w", encoding="ascii", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")
    print("%s: %dx%d, %d bytes of body" % (name, width, height, len(body)))


def main():
    for name, height in OUT:
        write(name, height)
    return 0


if __name__ == "__main__":
    sys.exit(main())
