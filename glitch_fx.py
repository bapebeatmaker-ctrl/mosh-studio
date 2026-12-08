import io
import numpy as np
from PIL import Image, ImageFilter

FX_NAMES = [
    "DATAMOSH", "BYTE CORRUPT", "SORT VERT", "SORT HORIZ", "RGB TEAR",
    "SLICE RIP", "MACROBLOCKS", "VHS TRACK", "SCANLINES", "WAVE MELT",
    "BITCRUSH", "PIXELATE", "STATIC BURST", "SOLARIZE", "NEON EDGE"
]

def _corrupt_jpeg_bytes(rgb_arr, strength, rng):
    buf = io.BytesIO()
    Image.fromarray(rgb_arr).save(buf, format="JPEG", quality=max(12, int(85 - strength * 65)))
    raw = bytearray(buf.getvalue())
    header_end = min(len(raw) - 20, 620)
    if header_end < len(raw) - 10:
        num_hits = max(1, int(strength * 18))
        for _ in range(num_hits):
            pos = int(rng.integers(header_end, len(raw) - 4))
            raw[pos] = int(rng.integers(0, 255))
    try:
        corrupted = Image.open(io.BytesIO(bytes(raw))).convert("RGB")
        return np.array(corrupted, dtype=np.uint8)
    except Exception:
        return rgb_arr

def apply_glitch_stack(img_rgba, weights, frame_idx=0, prev_arr=None):
    arr = np.array(img_rgba, dtype=np.uint8)
    h, w, _ = arr.shape
    rgb = arr[:, :, :3].copy()
    alpha = arr[:, :, 3].copy()
    rng = np.random.default_rng(420 + frame_idx * 131)

    # 0. ИСТИННЫЙ DATAMOSH (накопление и смещение блоков без сброса буфера)
    if weights[0] > 0.01:
        s = weights[0]
        if prev_arr is not None and prev_arr.shape == rgb.shape:
            blk = max(8, int(32 - s * 20))
            grid = rng.random((h // blk + 1, w // blk + 1)) < (0.25 + s * 0.65)
            mask = grid.repeat(blk, 0).repeat(blk, 1)[:h, :w]
            dx, dy = int(rng.integers(-28, 29) * s), int(rng.integers(-18, 19) * s)
            smeared = np.roll(prev_arr, (dy, dx), axis=(0, 1))
            rgb[mask] = smeared[mask]
            alpha[mask] = np.maximum(alpha[mask], np.roll(alpha, (dy, dx), axis=(0, 1))[mask])
        else:
            for _ in range(int(10 + s * 35)):
                y, bh = int(rng.integers(0, h)), int(rng.integers(4, max(8, int(h * 0.12))))
                sh = int(rng.integers(-int(w * 0.35), int(w * 0.35) + 1) * s)
                rgb[y:y+bh] = np.roll(rgb[y:y+bh], sh, axis=1)
                alpha[y:y+bh] = np.roll(alpha[y:y+bh], sh, axis=1)

    # 1. BYTE CORRUPT (настоящая поломка байтов внутри JPEG-потока)
    if weights[1] > 0.01:
        rgb = _corrupt_jpeg_bytes(rgb, weights[1], rng)

    # 2. PIXEL SORT VERTICAL (пороговые потеки от ярких пикселей)
    if weights[2] > 0.01:
        s = weights[2]
        lum = rgb.mean(axis=2)
        for c in range(0, w, max(1, int(4 - s * 3))):
            if rng.random() > s * 0.85:
                continue
            ys = np.where(lum[:, c] > (180 - s * 120))[0]
            if len(ys) > 0:
                y0 = int(ys[0])
                ln = min(h - y0, int(15 + s * h * 0.65))
                seg = rgb[y0:y0+ln, c]
                a_seg = alpha[y0:y0+ln, c]
                idx = np.argsort(seg.mean(axis=1))
                rgb[y0:y0+ln, c], alpha[y0:y0+ln, c] = seg[idx], a_seg[idx]

    # 3. PIXEL SORT HORIZONTAL
    if weights[3] > 0.01:
        s = weights[3]
        lum = rgb.mean(axis=2)
        for r in range(0, h, max(1, int(4 - s * 3))):
            if rng.random() > s * 0.85:
                continue
            xs = np.where(lum[r, :] > (180 - s * 120))[0]
            if len(xs) > 0:
                x0 = int(xs[0])
                ln = min(w - x0, int(15 + s * w * 0.65))
                seg = rgb[r, x0:x0+ln]
                a_seg = alpha[r, x0:x0+ln]
                idx = np.argsort(seg.mean(axis=1))
                rgb[r, x0:x0+ln], alpha[r, x0:x0+ln] = seg[idx], a_seg[idx]

    # 4. RGB TEAR (разрыв цветовых каналов вместе с альфой без белого фона)
    if weights[4] > 0.01:
        dx, dy = int(weights[4] * w * 0.08), int(weights[4] * h * 0.03)
        r_ch = np.roll(rgb[:, :, 0], (dy, dx), axis=(0, 1))
        b_ch = np.roll(rgb[:, :, 2], (-dy, -dx), axis=(0, 1))
        a_r = np.roll(alpha, (dy, dx), axis=(0, 1))
        a_b = np.roll(alpha, (-dy, -dx), axis=(0, 1))
        rgb[:, :, 0], rgb[:, :, 2] = r_ch, b_ch
        alpha = np.maximum(alpha, np.maximum(a_r, a_b))

    # 5. SLICE RIP (рваные сдвиги полос)
    if weights[5] > 0.01:
        s = weights[5]
        for _ in range(int(5 + s * 30)):
            y, sh = int(rng.integers(0, h)), int(rng.integers(1, max(3, int(h * 0.06))))
            shift = int(rng.integers(-int(w * 0.3), int(w * 0.3) + 1) * s)
            rgb[y:y+sh] = np.roll(rgb[y:y+sh], shift, axis=1)
            alpha[y:y+sh] = np.roll(alpha[y:y+sh], shift, axis=1)

    # 6. MACROBLOCKS (перестановка и дублирование макроблоков кодека)
    if weights[6] > 0.01:
        s = weights[6]
        for _ in range(int(6 + s * 45)):
            bw, bh = int(rng.integers(12, max(16, int(w * 0.18)))), int(rng.integers(8, max(12, int(h * 0.14))))
            x1, y1 = int(rng.integers(0, max(1, w - bw))), int(rng.integers(0, max(1, h - bh)))
            x2, y2 = int(rng.integers(0, max(1, w - bw))), int(rng.integers(0, max(1, h - bh)))
            rgb[y2:y2+bh, x2:x2+bw] = rgb[y1:y1+bh, x1:x1+bw]
            alpha[y2:y2+bh, x2:x2+bw] = alpha[y1:y1+bh, x1:x1+bw]

    # 7. VHS TRACKING
    if weights[7] > 0.01:
        s = weights[7]
        shifts = (np.sin(np.arange(h) * 0.08 + frame_idx * 1.1) * s * 34).astype(int)
        for y in range(h):
            if shifts[y] != 0:
                rgb[y] = np.roll(rgb[y], shifts[y], axis=0)
                alpha[y] = np.roll(alpha[y], shifts[y], axis=0)

    # 8. SCANLINES
    if weights[8] > 0.01:
        rgb[::2] = (rgb[::2].astype(np.float32) * (1.0 - weights[8] * 0.8)).astype(np.uint8)

    # 9. WAVE MELT
    if weights[9] > 0.01:
        s = weights[9]
        shifts = (np.sin(np.arange(w) * 0.045 + frame_idx * 0.6) * s * 40).astype(int)
        for x in range(w):
            if shifts[x] != 0:
                rgb[:, x] = np.roll(rgb[:, x], shifts[x], axis=0)
                alpha[:, x] = np.roll(alpha[:, x], shifts[x], axis=0)

    # 10. BITCRUSH
    if weights[10] > 0.01:
        step = 256.0 / max(2, int(24 - weights[10] * 21))
        rgb = (np.floor(rgb / step) * step).astype(np.uint8)

    # 11. PIXELATE
    if weights[11] > 0.01:
        px = max(2, int(1 + weights[11] * 42))
        rgb = np.array(Image.fromarray(rgb).resize((max(1, w // px), max(1, h // px)), Image.Resampling.NEAREST).resize((w, h), Image.Resampling.NEAREST))
        alpha = np.array(Image.fromarray(alpha).resize((max(1, w // px), max(1, h // px)), Image.Resampling.NEAREST).resize((w, h), Image.Resampling.NEAREST))

    # 12. STATIC BURST
    if weights[12] > 0.01:
        s = weights[12]
        noise = rng.integers(-int(210 * s), int(210 * s) + 1, size=(h, w, 1))
        rgb = np.clip(rgb.astype(np.int16) + noise, 0, 255).astype(np.uint8)

    # 13. SOLARIZE
    if weights[13] > 0.01:
        rgb = np.where(rgb > int(255 * (1.0 - weights[13] * 0.85)), 255 - rgb, rgb)

    # 14. NEON EDGE
    if weights[14] > 0.01:
        s = weights[14]
        edges = np.array(Image.fromarray(rgb).filter(ImageFilter.FIND_EDGES), dtype=np.float32)
        rgb = np.clip(rgb.astype(np.float32) * (1.0 - s * 0.4) + edges * s * 2.2, 0, 255).astype(np.uint8)

    # Жёсткая очистка белой грязи на прозрачных участках
    rgb[alpha < 15] = 0
    return Image.fromarray(np.dstack([rgb, alpha]), "RGBA"), rgb
