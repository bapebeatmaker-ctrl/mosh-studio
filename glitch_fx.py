import numpy as np
from PIL import Image, ImageFilter

FX_NAMES = [
    "DATAMOSH", "SORT VERT", "SORT HORIZ", "RGB SHIFT", "SLICE CUT",
    "BLOCKS", "VHS TAPE", "SCANLINES", "WAVE MELT", "BITCRUSH",
    "PIXELATE", "BAD SIGNAL", "MIRROR", "SOLARIZE", "NEON EDGE"
]

def apply_glitch_stack(img_rgba, weights, frame_idx=0, prev_arr=None):
    arr = np.array(img_rgba, dtype=np.uint8)
    h, w, _ = arr.shape
    rgb, alpha = arr[:, :, :3].copy(), arr[:, :, 3].copy()
    rng = np.random.default_rng(1337 + frame_idx * 97)

    if weights[0] > 0.01:
        s = weights[0]
        if prev_arr is not None and prev_arr.shape == rgb.shape:
            mask = (rng.random((h // 16 + 1, w // 16 + 1)) < s * 0.75).repeat(16, 0).repeat(16, 1)[:h, :w]
            rgb[mask] = np.roll(prev_arr, int(s * 24), axis=1)[mask]
        else:
            for _ in range(int(6 + s * 25)):
                y, bh = rng.integers(0, h), rng.integers(8, max(12, int(h * 0.15)))
                rgb[y:y+bh] = np.roll(rgb[y:y+bh], int(rng.integers(-60, 60) * s), axis=1)

    if weights[1] > 0.01:
        s = weights[1]
        for c in rng.choice(w, size=max(1, int(w * s * 0.65)), replace=False):
            y0, ln = rng.integers(0, max(1, h - 10)), rng.integers(10, max(15, int(h * s * 0.85)))
            sl = rgb[y0:y0+ln, c]
            rgb[y0:y0+ln, c] = sl[np.argsort(sl.mean(axis=1))]

    if weights[2] > 0.01:
        s = weights[2]
        for r in rng.choice(h, size=max(1, int(h * s * 0.65)), replace=False):
            x0, ln = rng.integers(0, max(1, w - 10)), rng.integers(10, max(15, int(w * s * 0.85)))
            sl = rgb[r, x0:x0+ln]
            rgb[r, x0:x0+ln] = sl[np.argsort(sl.mean(axis=1))]

    if weights[3] > 0.01:
        dx, dy = int(weights[3] * w * 0.07), int(weights[3] * h * 0.03)
        rgb[:, :, 0] = np.roll(rgb[:, :, 0], (dy, dx), axis=(0, 1))
        rgb[:, :, 2] = np.roll(rgb[:, :, 2], (-dy, -dx), axis=(0, 1))
        alpha = np.maximum(alpha, np.roll(alpha, dx, axis=1))

    if weights[4] > 0.01:
        s = weights[4]
        for _ in range(int(3 + s * 22)):
            y, sh = rng.integers(0, h), rng.integers(2, max(4, int(h * 0.08)))
            shift = int(rng.integers(-int(w * 0.25), int(w * 0.25) + 1) * s)
            rgb[y:y+sh] = np.roll(rgb[y:y+sh], shift, axis=1)
            alpha[y:y+sh] = np.roll(alpha[y:y+sh], shift, axis=1)

    if weights[5] > 0.01:
        s = weights[5]
        for _ in range(int(4 + s * 35)):
            bw, bh = rng.integers(16, max(20, int(w * 0.2))), rng.integers(16, max(20, int(h * 0.2)))
            x1, y1 = rng.integers(0, max(1, w - bw)), rng.integers(0, max(1, h - bh))
            x2, y2 = rng.integers(0, max(1, w - bw)), rng.integers(0, max(1, h - bh))
            rgb[y2:y2+bh, x2:x2+bw] = rgb[y1:y1+bh, x1:x1+bw]

    if weights[6] > 0.01:
        s = weights[6]
        shifts = (np.sin(np.arange(h) * 0.06 + frame_idx * 0.9) * s * 28).astype(int)
        for y in range(h):
            if shifts[y] != 0: rgb[y] = np.roll(rgb[y], shifts[y], axis=0)
        bar_y = (frame_idx * 19) % max(1, h - 10)
        rgb[bar_y:bar_y+6] = np.clip(rgb[bar_y:bar_y+6].astype(int) + int(140 * s), 0, 255)

    if weights[7] > 0.01:
        rgb[::2] = (rgb[::2].astype(np.float32) * (1.0 - weights[7] * 0.78)).astype(np.uint8)

    if weights[8] > 0.01:
        s = weights[8]
        shifts = (np.sin(np.arange(w) * 0.04 + frame_idx * 0.5) * s * 35).astype(int)
        for x in range(w):
            if shifts[x] != 0: rgb[:, x] = np.roll(rgb[:, x], shifts[x], axis=0)

    if weights[9] > 0.01:
        step = 256.0 / max(2, int(32 - weights[9] * 29))
        rgb = (np.floor(rgb / step) * step).astype(np.uint8)

    if weights[10] > 0.01:
        px = max(2, int(1 + weights[10] * 38))
        rgb = np.array(Image.fromarray(rgb).resize((max(1, w // px), max(1, h // px)), Image.Resampling.NEAREST).resize((w, h), Image.Resampling.NEAREST))

    if weights[11] > 0.01:
        s = weights[11]
        rgb = np.clip(rgb.astype(np.int16) + rng.integers(-int(180 * s), int(180 * s) + 1, size=(h, w, 1)), 0, 255).astype(np.uint8)

    if weights[12] > 0.01:
        split = int(w * (0.5 + (weights[12] - 0.5) * 0.4))
        flipped = rgb[:, :split][:, ::-1]
        rw = min(w - split, flipped.shape[1])
        rgb[:, split:split+rw] = flipped[:, :rw]

    if weights[13] > 0.01:
        rgb = np.where(rgb > int(255 * (1.0 - weights[13] * 0.85)), 255 - rgb, rgb)

    if weights[14] > 0.01:
        s = weights[14]
        edges = np.array(Image.fromarray(rgb).filter(ImageFilter.FIND_EDGES), dtype=np.float32)
        rgb = np.clip(rgb.astype(np.float32) * (1.0 - s * 0.5) + edges * s * 1.8, 0, 255).astype(np.uint8)

    return Image.fromarray(np.dstack([rgb, alpha]), "RGBA"), rgb
