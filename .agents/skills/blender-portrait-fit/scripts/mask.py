"""Compare registered 8-bit coverage masks in a fixed valid region."""
import argparse
from contextlib import nullcontext
import json
from pathlib import Path

import numpy as np
from PIL import Image


def load_mask(path):
    error = f"Expected an 8-bit grayscale PNG without transparency: {path}"
    source = nullcontext(path) if hasattr(path, "read") else open(path, "rb")
    with source as stream:
        stream.seek(0)
        header = stream.read(26)
        # Pillow expands 2/4-bit grayscale to L. Check IHDR before decoding.
        if (header[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR"
                or header[24:26] != bytes((8, 0))):
            raise ValueError(error)
        stream.seek(0)
        with Image.open(stream) as image:
            if (image.format != "PNG" or image.mode != "L" or "transparency" in image.info
                    or getattr(image, "is_animated", False)):
                raise ValueError(error)
            return np.array(image)


def summary(values, threshold):
    # Components are eight-connected, with area measured in pixel equivalents.
    active = values > threshold
    h, w = active.shape
    count, largest, box = 0, 0, None
    for pos in np.flatnonzero(active):
        y, x = divmod(int(pos), w)
        if not active[y, x]:
            continue
        count += 1
        active[y, x] = False
        stack = [(y, x)]
        left = right = x
        top = bottom = y
        area = 0
        while stack:
            y, x = stack.pop()
            area += int(values[y, x])
            left, right = min(x, left), max(x, right)
            top, bottom = min(y, top), max(y, bottom)
            for ny in range(max(y - 1, 0), min(y + 2, h)):
                for nx in range(max(x - 1, 0), min(x + 2, w)):
                    if active[ny, nx]:
                        stack.append((ny, nx))
                        active[ny, nx] = False
        if area > largest:
            largest, box = area, [left, top, right + 1, bottom + 1]
    return dict(area_px=float(values.sum()) / 255, components=count,
                largest_px=largest / 255, box_xyxy=box)


def compare(ref, model, valid, threshold=0, before=None):
    arrays = [ref, model, valid] + ([] if before is None else [before])
    if any(a.shape != ref.shape or a.ndim != 2 or a.dtype != np.uint8 for a in arrays):
        raise ValueError("Expected same-size 8-bit single-channel arrays")
    if (not np.isin(valid, [0, 255]).all()
            or not isinstance(threshold, (int, np.integer)) or not 0 <= threshold < 255):
        raise ValueError("Valid mask must be binary (0/255), threshold 0..254")
    use = valid == 255
    ref16 = ref.astype(np.int16)
    delta = np.where(use, model - ref16, 0)
    union = int(np.maximum(ref, model)[use].sum())
    extra, missing = np.maximum(delta, 0), np.maximum(-delta, 0)
    rgba = np.stack((extra, np.zeros_like(delta), missing, valid), axis=-1).astype(np.uint8)
    error = int(np.abs(delta).sum())
    stats = dict(valid_px=int(use.sum()), union_px=union / 255, threshold=int(threshold),
                 ref_px=int(ref[use].sum()) / 255, model_px=int(model[use].sum()) / 255,
                 abs_error_px=error / 255, iou=1 - error / union if union else None,
                 extra=summary(extra, threshold), missing=summary(missing, threshold))
    if before is not None:
        old = np.where(use, before - ref16, 0)
        retained = np.where(np.sign(old) == np.sign(delta),
                            np.minimum(np.abs(old), np.abs(delta)), 0)
        stats.update(retained_px=int(retained.sum()) / 255,
                     new_px=int((np.abs(delta) - retained).sum()) / 255,
                     removed_px=int((np.abs(old) - retained).sum()) / 255)
    return rgba, stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("reference", "model", "valid", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--before", type=Path)
    parser.add_argument("--threshold", type=int, default=0)
    args = parser.parse_args()
    bitmap, report = compare(load_mask(args.reference), load_mask(args.model),
                             load_mask(args.valid), args.threshold,
                             load_mask(args.before) if args.before else None)
    args.output.mkdir(parents=True, exist_ok=False)
    Image.fromarray(bitmap).save(args.output / "difference.png")
    (args.output / "metrics.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
