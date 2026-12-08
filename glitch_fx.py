import io
import numpy as np
from PIL import Image, ImageFilter

FX_NAMES = [
    "DATAMOSH", "BYTE CORRUPT", "SORT VERT", "SORT HORIZ", "RGB TEAR",
    "SLICE RIP", "MACROBLOCKS", "VHS TRACK", "SCANLINES", "WAVE MELT",
    "BITCRUSH", "PIXELATE", "STATIC BURST", "SOLARIZE", "NEON EDGE"
]

MOVE_NAMES = ["JUMP L/R", "SHAKE", "SPLIT HALF", "SHATTER", "SHIFT BURST"]

def _corrupt_jpeg(rgb, s, rng):
    buf = io.BytesIO()
    Image.fromarray(rgb).save(buf, format="JPEG", quality=max(12, int(85 - s * 65)))
    raw = bytearray(buf.getvalue())
    hdr = min(len(raw) - 20, 620)
    if hdr < len(raw) - 10:
        for _ in range(max(1, int(s * 18))):
            raw[int(rng.integers(hdr, len(raw) - 4))] = int(rng.integers(0, 255))
    try:
        return np.array(Image.open(io.BytesIO(bytes(raw))).convert("RGB"), dtype=np.uint8)
    except Exception:
        return rgb

def _apply_motion(rgb, alpha, m_w, frame_idx, rng):
    h, w, _ = rgb.shape
    # 0. JUMP L/R (резкие скачки влево-вправо)
    if m_w[0] > 0.01:
        s = m_w[0]
        if frame_idx % 2 == 0 or rng.random() < 0.65:
            dx = int(rng.choice([-1, 1]) * rng.uniform(0.05, 0.32) * w * s)
            rgb = np.roll(rgb, dx, axis=1)
            alpha = np.roll(alpha, dx, axis=1)

    # 1. SHAKE (хаотичная тряска по всем осям)
    if m_w[1] > 0.01:
        s = m_w[1]
        dx = int(rng.integers(-int(w * 0.14), int(w * 0.14) + 1) * s)
        dy = int(rng.integers(-int(h * 0.14), int(h * 0.14) + 1) * s)
        rgb = np.roll(rgb, (dy, dx), axis=(0, 1))
        alpha = np.roll(alpha, (dy, dx), axis=(0, 1))

    # 2. SPLIT HALF (разрушение пополам со сдвигом половинок)
    if m_w[2] > 0.01:
        s = m_w[2]
        mid_x = w // 2 + int(np.sin(frame_idx * 0.8) * w * 0.08 * s)
        dy = int(np.sin(frame_idx * 1.3 + 0.5) * h * 0.25 * s)
        gap = int(w * 0.14 * s * abs(np.cos(frame_idx * 0.9)))
        rgb[:, :mid_x] = np.roll(rgb[:, :mid_x], (-dy, -gap), axis=(0, 1))
        alpha[:, :mid_x] = np.roll(alpha[:, :mid_x], (-dy, -gap), axis=(0, 1))
        rgb[:, mid_x:] = np.roll(rgb[:, mid_x:], (dy, gap), axis=(0, 1))
        alpha[:, mid_x:] = np.roll(alpha[:, mid_x:], (dy, gap), axis=(0, 1))

    # 3. SHATTER (осколочное разрушение на куски)
    if m_w[3] > 0.01:
        s = m_w[3]
        for _ in range(int(4 + s * 18)):
            bw, bh = int(rng.integers(24, max(30, int(w * 0.25)))), int(rng.integers(24, max(30, int(h * 0.25))))
            x1, y1 = int(rng.integers(0, max(1, w - bw))), int(rng.integers(0, max(1, h - bh)))
            dx, dy = int(rng.integers(-65, 66) * s), int(rng.integers(-65, 66) * s)
            patch_r, patch_a = rgb[y1:y1+bh, x1:x1+bw].copy(), alpha[y1:y1+bh, x1:x1+bw].copy()
            rgb[y1:y1+bh, x1:x1+bw] = 0
            alpha[y1:y1+bh, x1:x1+bw] = 0
            nx, ny = np.clip(x1 + dx, 0, w - bw), np.clip(y1 + dy, 0, h - bh)
            rgb[ny:ny+bh, nx:nx+bw], alpha[ny:ny+bh, nx:nx+bw] = patch_r, patch_a

    # 4. SHIFT BURST (импульсное разрушение со сдвигами полос)
    if m_w[4] > 0.01:
        s = m_w[4]
        bands = int(3 + s * 10)
        bh = max(4, h // bands)
        for b in range(bands):
            if rng.random() < 0.7:
                sh = int(rng.integers(-int(w * 0.35), int(w * 0.35) + 1) * s)
                y0 = b * bh
                rgb[y0:y0+bh] = np.roll(rgb[y0:y0+bh], sh, axis=1)
                alpha[y0:y0+bh] = np.roll(alpha[y0:y0+bh], sh, axis=1)
    return rgb, alpha

def apply_glitch_stack(img_rgba, weights, frame_idx=0, prev_arr=None, move_weights=None):
    arr = np.array(img_rgba, dtype=np.uint8)
    h, w, _ = arr.shape
    rgb, alpha = arr[:, :, :3].copy(), arr[:, :, 3].copy()
    rng = np.random.default_rng(420 + frame_idx * 131)

    if move_weights is not None and any(v > 0.01 for v in move_weights):
        rgb, alpha = _apply_motion(rgb, alpha, move_weights, frame_idx, rng)

    if weights[0] > 0.01:
        s = weights[0]
        if prev_arr is not None and prev_arr.shape == rgb.shape:
            blk = max(8, int(32 - s * 20))
            mask = (rng.random((h // blk + 1, w // blk + 1)) < (0.25 + s * 0.65)).repeat(blk, 0).repeat(blk, 1)[:h, :w]
            dx, dy = int(rng.integers(-28, 29) * s), int(rng.integers(-18, 19) * s)
            rgb[mask] = np.roll(prev_arr, (dy, dx), axis=(0, 1))[mask]
            alpha[mask] = np.maximum(alpha[mask], np.roll(alpha, (dy, dx), axis=(0, 1))[mask])
        else:
            for _ in range(int(10 + s * 30)):
                y, bh = int(rng.integers(0, h)), int(rng.integers(4, max(8, int(h * 0.12))))
                sh = int(rng.integers(-int(w * 0.35), int(w * 0.35) + 1) * s)
                rgb[y:y+bh] = np.roll(rgb[y:y+bh], sh, axis=1)
                alpha[y:y+bh] = np.roll(alpha[y:y+bh], sh, axis=1)

    if weights[1] > 0.01: rgb = _corrupt_jpeg(rgb, weights[1], rng)
    if weights[2] > 0.01:
        s, lum = weights[2], rgb.mean(axis=2)
        for c in range(0, w, max(1, int(4 - s * 3))):
            if rng.random() > s * 0.85: continue
            ys = np.where(lum[:, c] > (180 - s * 120))[0]
            if len(ys) > 0:
                y0, ln = int(ys[0]), min(h - int(ys[0]), int(15 + s * h * 0.65))
                idx = np.argsort(rgb[y0:y0+ln, c].mean(axis=1))
                rgb[y0:y0+ln, c], alpha[y0:y0+ln, c] = rgb[y0:y0+ln, c][idx], alpha[y0:y0+ln, c][idx]
    if weights[3] > 0.01:
        s, lum = weights[3], rgb.mean(axis=2)
        for r in range(0, h, max(1, int(4 - s * 3))):
            if rng.random() > s * 0.85: continue
            xs = np.where(lum[r, :] > (180 - s * 120))[0]
            if len(xs) > 0:
                x0, ln = int(xs[0]), min(w - int(xs[0]), int(15 + s * w * 0.65))
                idx = np.argsort(rgb[r, x0:x0+ln].mean(axis=1))
                rgb[r, x0:x0+ln], alpha[r, x0:x0+ln] = rgb[r, x0:x0+ln][idx], alpha[r, x0:x0+ln][idx]
    if weights[4] > 0.01:
        dx, dy = int(weights[4] * w * 0.08), int(weights[4] * h * 0.03)
        rgb[:, :, 0], rgb[:, :, 2] = np.roll(rgb[:, :, 0], (dy, dx), axis=(0, 1)), np.roll(rgb[:, :, 2], (-dy, -dx), axis=(0, 1))
        alpha = np.maximum(alpha, np.maximum(np.roll(alpha, (dy, dx), axis=(0, 1)), np.roll(alpha, (-dy, -dx), axis=(0, 1))))
    if weights[5] > 0.01:
        for _ in range(int(5 + weights[5] * 25)):
            y, sh = int(rng.integers(0, h)), int(rng.integers(1, max(3, int(h * 0.06))))
            shift = int(rng.integers(-int(w * 0.3), int(w * 0.3) + 1) * weights[5])
            rgb[y:y+sh], alpha[y:y+sh] = np.roll(rgb[y:y+sh], shift, axis=1), np.roll(alpha[y:y+sh], shift, axis=1)
    if weights[6] > 0.01:
        for _ in range(int(6 + weights[6] * 40)):
            bw, bh = int(rng.integers(12, max(16, int(w * 0.18)))), int(rng.integers(8, max(12, int(h * 0.14))))
            x1, y1, x2, y2 = int(rng.integers(0, max(1, w - bw))), int(rng.integers(0, max(1, h - bh))), int(rng.integers(0, max(1, w - bw))), int(rng.integers(0, max(1, h - bh)))
            rgb[y2:y2+bh, x2:x2+bw], alpha[y2:y2+bh, x2:x2+bw] = rgb[y1:y1+bh, x1:x1+bw], alpha[y1:y1+bh, x1:x1+bw]
    if weights[7] > 0.01:
        shifts = (np.sin(np.arange(h) * 0.08 + frame_idx * 1.1) * weights[7] * 34).astype(int)
        for y in range(h):
            if shifts[y] != 0: rgb[y], alpha[y] = np.roll(rgb[y], shifts[y], axis=0), np.roll(alpha[y], shifts[y], axis=0)
    if weights[8] > 0.01: rgb[::2] = (rgb[::2].astype(np.float32) * (1.0 - weights[8] * 0.8)).astype(np.uint8)
    if weights[9] > 0.01:
        shifts = (np.sin(np.arange(w) * 0.045 + frame_idx * 0.6) * weights[9] * 40).astype(int)
        for x in range(w):
            if shifts[x] != 0: rgb[:, x], alpha[:, x] = np.roll(rgb[:, x], shifts[x], axis=0), np.roll(alpha[:, x], shifts[x], axis=0)
    if weights[10] > 0.01:
        step = 256.0 / max(2, int(24 - weights[10] * 21))
        rgb = (np.floor(rgb / step) * step).astype(np.uint8)
    if weights[11] > 0.01:
        px = max(2, int(1 + weights[11] * 42))
        rgb = np.array(Image.fromarray(rgb).resize((max(1, w // px), max(1, h // px)), Image.Resampling.NEAREST).resize((w, h), Image.Resampling.NEAREST))
        alpha = np.array(Image.fromarray(alpha).resize((max(1, w // px), max(1, h // px)), Image.Resampling.NEAREST).resize((w, h), Image.Resampling.NEAREST))
    if weights[12] > 0.01:
        rgb = np.clip(rgb.astype(np.int16) + rng.integers(-int(210 * weights[12]), int(210 * weights[12]) + 1, size=(h, w, 1)), 0, 255).astype(np.uint8)
    if weights[13] > 0.01: rgb = np.where(rgb > int(255 * (1.0 - weights[13] * 0.85)), 255 - rgb, rgb)
    if weights[14] > 0.01:
        edges = np.array(Image.fromarray(rgb).filter(ImageFilter.FIND_EDGES), dtype=np.float32)
        rgb = np.clip(rgb.astype(np.float32) * (1.0 - weights[14] * 0.4) + edges * weights[14] * 2.2, 0, 255).astype(np.uint8)

    rgb[alpha < 15] = 0
    return Image.fromarray(np.dstack([rgb, alpha]), "RGBA"), rgb
