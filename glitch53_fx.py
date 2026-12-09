import math
import random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageChops

RGB_PAL = [(255, 40, 70), (40, 255, 110), (45, 110, 255), (255, 235, 40), (0, 240, 255), (255, 50, 240), (255, 255, 255)]

def apply_glitch_53(frame_img, seed, progress=0.0):
    base = frame_img.convert("RGBA")
    w, h = base.size
    step = int(seed + int(progress * 18) * 733)
    r = random.Random(step)
    np_rng = np.random.default_rng(step)

    if r.random() < 0.07:
        return Image.new("RGBA", (w, h), (10, 10, 12, 255))

    # Лёгкий хроматический сдвиг самой картинки/текста (RGB Split)
    shift = r.randint(4, max(8, w // 45))
    r_ch, g_ch, b_ch, a_ch = base.split()
    r_ch = ImageChops.offset(r_ch, shift, 0)
    b_ch = ImageChops.offset(b_ch, -shift, 0)
    out = Image.merge("RGBA", (r_ch, g_ch, b_ch, a_ch))

    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(ov, "RGBA")
    mode = r.randint(0, 7)

    if mode == 0:
        # 1. L-образный радужный RGB-столб + нижняя/верхняя лента трекинга
        bw, bh = max(45, int(w * r.uniform(0.11, 0.22))), max(40, int(h * r.uniform(0.08, 0.16)))
        sx, sy = ((w - bw) if r.random() > 0.5 else 0), ((h - bh) if r.random() > 0.5 else 0)
        for y in range(0, h, 8):
            draw.rectangle([sx, y, sx + bw, y + 6], fill=(*r.choice(RGB_PAL), r.randint(140, 240)))
        for x in range(0, w, 14):
            draw.rectangle([x, sy, x + 11, sy + bh], fill=(*r.choice(RGB_PAL), r.randint(150, 240)))
    elif mode == 1:
        # 2. Сбой видеопамяти (VRAM Teeth & Blocks)
        th = max(36, int(h * 0.08))
        for x in range(0, w, 22):
            draw.rectangle([x, 0, x + 13, th], fill=(*r.choice(RGB_PAL), 235))
            draw.rectangle([x + 6, h - th // 2, x + 18, h], fill=(*r.choice(RGB_PAL), 220))
        for _ in range(r.randint(8, 20)):
            bw, bh = r.randint(24, w // 3), r.randint(8, h // 9)
            x, y = r.randint(0, max(1, w - bw)), r.randint(0, max(1, h - bh))
            draw.rectangle([x, y, x + bw, y + bh], fill=(*r.choice(RGB_PAL), r.randint(120, 225)))
    elif mode == 2:
        # 3. Ослепительная горизонтальная CRT-вспышка и крестообразный пересвет
        cy = int(h * r.uniform(0.25, 0.75))
        draw.rectangle([0, cy - h // 15, w, cy + h // 15], fill=(255, 255, 255, 235))
        if r.random() > 0.45:
            cx = int(w * r.uniform(0.25, 0.85))
            draw.rectangle([cx - w // 14, 0, cx + w // 14, h], fill=(*r.choice(RGB_PAL), 210))
        ov = ov.filter(ImageFilter.GaussianBlur(max(12, min(w, h) // 35)))
    elif mode == 3:
        # 4. Вертикальные RGB-направляющие + волнистый джиттер краёв
        for _ in range(r.randint(4, 8)):
            lx = r.choice([r.randint(int(w * 0.08), int(w * 0.28)), r.randint(int(w * 0.72), int(w * 0.92))])
            draw.line([(lx, 0), (lx, h)], fill=(*r.choice(RGB_PAL), 225), width=r.randint(3, 8))
        for y in range(0, h, 6):
            jit = int(math.sin(y * 0.08 + progress * 20) * (w * 0.035) + r.randint(-8, 8))
            draw.line([(0, y), (max(6, int(w * 0.05) + jit), y)], fill=(255, 255, 255, 190), width=2)
    elif mode == 4:
        # 5. Tartan / Cross-Hatch неоновые полосы
        for _ in range(r.randint(4, 7)):
            y, bh = r.randint(0, int(h * 0.85)), r.randint(max(18, h // 22), max(50, h // 8))
            draw.rectangle([0, y, w, y + bh], fill=(*r.choice(RGB_PAL), r.randint(100, 185)))
        for _ in range(r.randint(3, 6)):
            x, bw = r.randint(0, int(w * 0.85)), r.randint(max(18, w // 18), max(50, w // 7))
            draw.rectangle([x, 0, x + bw, h], fill=(*r.choice(RGB_PAL), r.randint(95, 175)))
    elif mode == 5:
        # 6. Изогнутая дуга синхронизации (Curved Sync Drift)
        arc_y = int(h * r.uniform(0.2, 0.85))
        for k in range(r.randint(3, 6)):
            y0 = arc_y + k * 14
            pts = [(x, int(y0 - math.sin((x / max(1, w)) * math.pi) * (h * 0.05))) for x in range(0, w + 20, 20)]
            draw.line(pts, fill=(*r.choice(RGB_PAL), 240), width=r.randint(3, 7))
    elif mode == 6:
        # 7. Белый CRT-снег + горизонтальные строки разрыва
        snow = (np_rng.random((h // 3, w // 3)) > 0.93).astype(np.uint8) * 235
        s_im = Image.fromarray(snow, "L").resize((w, h), Image.Resampling.NEAREST)
        ov.putalpha(s_im)
        draw = ImageDraw.Draw(ov, "RGBA")
        for _ in range(r.randint(6, 14)):
            ry = r.randint(0, h - 6)
            draw.line([(0, ry), (w, ry)], fill=(255, 255, 255, 235), width=r.randint(2, 5))
    else:
        # 8. Рамочные лучи и пиксельная сетка
        for _ in range(r.randint(6, 12)):
            ly = r.choice([r.randint(10, int(h * 0.22)), r.randint(int(h * 0.78), h - 10)])
            draw.line([(0, ly), (w, ly)], fill=(*r.choice(RGB_PAL), 230), width=r.randint(2, 6))

    return Image.alpha_composite(out, ov)
