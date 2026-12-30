"""Same-frame diagnostics for one calibrated view. No registration or file I/O."""
from collections.abc import Mapping
from numbers import Integral

import numpy as np
from PIL import Image, ImageDraw

from check_surface import curve


def fit_overlay(image, uv, edges, reference, evaluated, *, arcs=None, crop=None, zoom=1):
    """Return PIL RGB original, overlay, review and their horizontal strip.

    Supply N x 2 projected vertices and visible index pairs. Points are mappings
    from the same semantic names to full-image pixel centres (right, down).
    Keep missing evaluated points as None. Optional arcs map names to pairs of
    same-layer polylines (reference, evaluated or None). Split occlusions first.
    Use a half-open integer crop (left, top, right, bottom) and integer zoom.

    Reference rings and arcs are cyan, evaluated dots and arcs orange. Yellow
    vectors point from reference to evaluation. A red X marks missing support.
    The review omits wire edges. No marks are drawn on the original panel.
    """
    if not isinstance(image, Image.Image):
        raise ValueError("Expected a Pillow image")
    box = (0, 0, *image.size) if crop is None else tuple(crop)
    if (len(box) != 4 or not all(isinstance(x, Integral) and not isinstance(x, bool)
                               for x in (*box, zoom)) or zoom < 1
            or not 0 <= box[0] < box[2] <= image.width
            or not 0 <= box[1] < box[3] <= image.height):
        raise ValueError("Use an in-bounds integer crop and positive integer zoom")
    arcs = {} if arcs is None else arcs
    if (not all(isinstance(d, Mapping) for d in (reference, evaluated, arcs))
            or set(reference) != set(evaluated)
            or any(not isinstance(k, str) or not k.strip() for k in (*reference, *arcs))):
        raise ValueError("Match semantic IDs exactly and keep missing results as None")

    def screen(points):
        # Continuous centre (p - origin + .5)*zoom - .5, rounded once at draw time.
        return np.floor((points - box[:2] + 0.5) * zoom).astype(np.int64)

    def point(value):
        p = np.asarray(value, float)
        if p.shape != (2,) or not np.isfinite(p).all():
            raise ValueError("Expected a finite projected point")
        return tuple(map(int, screen(p)))

    source = image.crop(box).convert("RGB")
    if zoom != 1:
        source = source.resize((source.width*zoom, source.height*zoom), Image.Resampling.NEAREST)
    overlay, review = source.copy(), source.copy()
    wire = ImageDraw.Draw(overlay, "RGBA")
    vertices = np.asarray(uv, float)
    indices = np.asarray(list(edges))
    if indices.size:
        if (vertices.ndim != 2 or vertices.shape[1] != 2 or indices.ndim != 2
                or indices.shape[1] != 2 or indices.dtype.kind not in "iu"
                or indices.min() < 0 or indices.max() >= len(vertices)
                or not np.isfinite(vertices[indices]).all()):
            raise ValueError("Visible edges must index finite projected vertices")
        for line in screen(vertices[indices]).reshape(-1, 4).tolist():
            wire.line(line, fill=(70, 133, 246, 150), width=1)

    marks = Image.new("RGBA", source.size)
    draw = ImageDraw.Draw(marks)
    cyan, orange, yellow, red = "#16e2ed", "#ff852c", "#ffe45a", "#ff2450"

    def missing(x, y):
        for i in (-4, 4):
            draw.line((x-4, y-i, x+4, y+i), fill=red, width=2)

    for ref, actual in arcs.values():
        path = screen(curve(ref))
        draw.line(path.ravel().tolist(), fill=cyan, width=3)
        if actual is None:
            missing(*map(int, path[len(path)//2]))
        else:
            draw.line(screen(curve(actual)).ravel().tolist(), fill=orange, width=1)

    for name, target in reference.items():
        x, y = point(target)
        draw.ellipse((x-4, y-4, x+4, y+4), outline=cyan, width=2)
        if evaluated[name] is None:
            missing(x, y)
            continue
        u, v = point(evaluated[name])
        draw.line((x, y, u, v), fill=yellow, width=1)
        length = np.hypot(u-x, v-y)
        if length >= 12:
            dx, dy = (u-x)/length, (v-y)/length
            for s in (-1, 1):
                draw.line((u, v, round(u-6*dx+s*3*dy), round(v-6*dy-s*3*dx)), fill=yellow)
        draw.ellipse((u-2, v-2, u+2, v+2), fill=orange)

    for panel in (overlay, review):
        panel.paste(marks, (0, 0), marks)
    strip = Image.new("RGB", (source.width*3, source.height))
    for i, panel in enumerate((source, overlay, review)):
        strip.paste(panel, (i*source.width, 0))
    return dict(original=source, overlay=overlay, review=review, strip=strip)
