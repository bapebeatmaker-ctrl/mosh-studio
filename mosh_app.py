import random
import threading
import tkinter as tk
from tkinter import filedialog
from PIL import Image, ImageTk
from glitch_fx import FX_NAMES, MOVE_NAMES, apply_glitch_stack
from glitch53_fx import apply_glitch_53
from mosh_53_bridge import export_any_mosh
from mosh_knobs import HybridGlitchKnob
from mosh_io import extract_preview_frames

try:
    import windnd
except Exception:
    windnd = None

VIDEO_EXTS = (".mp4", ".mov", ".mkv", ".avi", ".webm")

class MoshStudioApp:
    def __init__(self, root):
        self.root = root
        self.root.title("MOSH STUDIO — Glitch & Kinetic Destruction Synthesizer")
        self.root.geometry("920x720")
        self.root.configure(bg="#0f0f12")
        self.root.resizable(False, False)
        self.orig_path, self.is_video, self.base_img = None, False, None
        self.video_frames, self.knobs, self.move_knobs, self.dur_mode = [], [], [], "3"
        self.playing, self.frame_idx, self.prev_rgb = False, 0, None
        self.mode_53, self.seed_53 = False, random.randint(1, 999999)
        self._build_ui()

    def _build_ui(self):
        left_col = tk.Frame(self.root, bg="#141418", width=110)
        left_col.place(x=16, y=16, width=110, height=688)
        for i in range(7):
            k = HybridGlitchKnob(left_col, FX_NAMES[i], self._on_knob_change, color="red")
            k.place(x=11, y=10 + i * 80); self.knobs.append(k)
        tk.Button(left_col, text="⚡ RANDOM", bg="#dc2626", fg="white", activebackground="#b91c1c", font=("Arial", 8, "bold"), relief="flat", cursor="hand2", command=self.randomize_fx).place(x=11, y=584, width=88, height=44)
        self.btn_53 = tk.Button(left_col, text="⚡ 53", bg="#0284c7", fg="white", activebackground="#0369a1", font=("Arial", 9, "bold"), relief="flat", cursor="hand2", command=self.trigger_53)
        self.btn_53.place(x=11, y=634, width=88, height=44)

        right_col = tk.Frame(self.root, bg="#141418", width=110)
        right_col.place(x=794, y=16, width=110, height=688)
        for i in range(7, 15):
            k = HybridGlitchKnob(right_col, FX_NAMES[i], self._on_knob_change, color="red")
            k.place(x=11, y=12 + (i - 7) * 82); self.knobs.append(k)

        top_bar = tk.Frame(self.root, bg="#141418")
        top_bar.place(x=140, y=16, width=640, height=84)
        for i, m_name in enumerate(MOVE_NAMES):
            mk = HybridGlitchKnob(top_bar, m_name, self._on_knob_change, color="blue")
            mk.place(x=10 + i * 102, y=5); self.move_knobs.append(mk)
        tk.Button(top_bar, text="⚡ RND\nMOVE", bg="#0284c7", fg="white", activebackground="#0369a1", font=("Arial", 8, "bold"), relief="flat", cursor="hand2", command=self.randomize_move).place(x=526, y=16, width=102, height=50)

        mon_frame = tk.Frame(self.root, bg="#18181d", highlightbackground="#2e2e36", highlightthickness=2)
        mon_frame.place(x=140, y=110, width=640, height=486)
        self.canvas = tk.Canvas(mon_frame, bg="#09090b", highlightthickness=0, cursor="hand2")
        self.canvas.place(x=6, y=6, width=624, height=470)
        self.canvas.bind("<Button-1>", lambda e: self.load_file())
        self.canvas.create_text(312, 222, text="ПЕРЕТАЩИ СЮДА КАРТИНКУ ИЛИ ВИДЕО", fill="#71717a", font=("Arial", 13, "bold"))
        self.canvas.create_text(312, 250, text="(или кликни по экрану для выбора файла)", fill="#52525b", font=("Arial", 10))

        bot = tk.Frame(self.root, bg="#141418")
        bot.place(x=140, y=608, width=640, height=96)
        self.dur_btns = {}
        for idx, (val, lbl) in enumerate([("0", "PNG / ФОТО"), ("3", "3 СЕК"), ("5", "5 СЕК"), ("10", "10 СЕК"), ("15", "15 СЕК")]):
            b = tk.Button(bot, text=lbl, font=("Arial", 8, "bold"), relief="flat", cursor="hand2", command=lambda v=val: self.set_dur(v))
            b.place(x=12 + idx * 124, y=10, width=118, height=32); self.dur_btns[val] = b

        self.play_btn = tk.Button(bot, text="▶ PLAY / ANIMATE", bg="#27272e", fg="white", font=("Arial", 9, "bold"), relief="flat", cursor="hand2", command=self.toggle_play)
        self.play_btn.place(x=12, y=52, width=190, height=34)
        tk.Button(bot, text="СБРОС ВСЁ", bg="#27272e", fg="#a1a1aa", font=("Arial", 9, "bold"), relief="flat", cursor="hand2", command=self.reset_fx).place(x=212, y=52, width=110, height=34)
        self.save_btn = tk.Button(bot, text="СОХРАНИТЬ РЕЗУЛЬТАТ", bg="#10b981", fg="white", font=("Arial", 10, "bold"), relief="flat", cursor="hand2", command=self.save_result)
        self.save_btn.place(x=332, y=52, width=296, height=34)
        self.set_dur("3")
        if windnd: windnd.hook_dropfiles(self.root, func=self._on_drop)

    def set_dur(self, val):
        self.dur_mode = val
        for k, b in self.dur_btns.items(): b.configure(bg="#dc2626" if k == val else "#222228", fg="white" if k == val else "#a1a1aa")

    def trigger_53(self):
        self.mode_53, self.seed_53 = True, random.randint(1, 999999)
        for k in self.knobs + self.move_knobs: k.set_state(False, k.value)
        self.btn_53.configure(bg="#38bdf8", text="⚡ 53 ON")
        if self.base_img is not None: self._render_current()

    def randomize_fx(self):
        self.mode_53 = False; self.btn_53.configure(bg="#0284c7", text="⚡ 53")
        chosen = random.sample(range(15), random.randint(2, 5))
        for i, k in enumerate(self.knobs): k.set_state(i in chosen, random.uniform(0.3, 0.95) if i in chosen else k.value)
        self._on_knob_change()

    def randomize_move(self):
        self.mode_53 = False; self.btn_53.configure(bg="#0284c7", text="⚡ 53")
        chosen = random.sample(range(5), random.randint(1, 3))
        for i, mk in enumerate(self.move_knobs): mk.set_state(i in chosen, random.uniform(0.3, 0.9) if i in chosen else mk.value)
        self._on_knob_change()

    def reset_fx(self):
        self.mode_53 = False; self.btn_53.configure(bg="#0284c7", text="⚡ 53")
        for k in self.knobs + self.move_knobs: k.set_state(False, 0.5)
        self._on_knob_change()

    def _on_drop(self, files):
        if files: self.load_file(files[0].decode("mbcs", errors="ignore") if isinstance(files[0], bytes) else str(files[0]))

    def load_file(self, p=None):
        if not p: p = filedialog.askopenfilename(filetypes=[("Media", "*.png *.jpg *.jpeg *.webp *.mp4 *.mov *.mkv *.avi"), ("All", "*.*")])
        if not p: return
        self.playing = False; self.play_btn.configure(text="▶ PLAY / ANIMATE"); self.orig_path, self.prev_rgb, self.frame_idx = p, None, 0
        if p.lower().endswith(VIDEO_EXTS):
            self.is_video = True; self.video_frames = extract_preview_frames(p); self.base_img = self.video_frames[0] if self.video_frames else None
        else:
            self.is_video, self.video_frames = False, []; self.base_img = Image.open(p).convert("RGBA")
        self._render_current()

    def _on_knob_change(self):
        self.mode_53 = False; self.btn_53.configure(bg="#0284c7", text="⚡ 53")
        if not self.playing: self._render_current()

    def _render_current(self):
        if self.base_img is None: return
        src = self.video_frames[self.frame_idx % len(self.video_frames)] if (self.is_video and self.video_frames) else self.base_img
        if self.mode_53:
            max_f = len(self.video_frames) if (self.is_video and self.video_frames) else max(24, int(self.dur_mode) * 24)
            res_img = apply_glitch_53(src, self.seed_53, progress=self.frame_idx / max(1, max_f))
        else:
            res_img, self.prev_rgb = apply_glitch_stack(src, [k.get_weight() for k in self.knobs], self.frame_idx, self.prev_rgb, [mk.get_weight() for mk in self.move_knobs])
        disp = res_img.copy(); disp.thumbnail((616, 462), Image.Resampling.BILINEAR)
        self.tk_img = ImageTk.PhotoImage(disp); self.canvas.delete("all"); self.canvas.create_image(312, 235, image=self.tk_img, anchor="center")

    def toggle_play(self):
        if self.base_img is None: return
        if self.playing: self.playing = False; self.play_btn.configure(text="▶ PLAY / ANIMATE")
        else:
            if self.dur_mode == "0" and not self.is_video: self.set_dur("3")
            self.playing = True; self.play_btn.configure(text="■ STOP"); self._play_loop()

    def _play_loop(self):
        if not self.playing: return
        max_f = len(self.video_frames) if (self.is_video and self.video_frames) else int(self.dur_mode) * 24
        self.frame_idx = (self.frame_idx + 1) % max(1, max_f); self._render_current(); self.root.after(42, self._play_loop)

    def save_result(self):
        if self.base_img is None: return
        self.playing = False; self.play_btn.configure(text="▶ PLAY / ANIMATE")
        if self.dur_mode == "0" and not self.is_video:
            p = filedialog.asksaveasfilename(defaultextension=".png", filetypes=[("PNG с прозрачностью", "*.png")])
            if p:
                out = apply_glitch_53(self.base_img, self.seed_53, 0.5) if self.mode_53 else apply_glitch_stack(self.base_img, [k.get_weight() for k in self.knobs], 0, None, [mk.get_weight() for mk in self.move_knobs])[0]
                out.save(p, "PNG")
        else:
            p = filedialog.asksaveasfilename(defaultextension=".mov", filetypes=[("MOV с прозрачностью (ProRes 4444)", "*.mov"), ("MP4 (H.264)", "*.mp4")])
            if p:
                self.save_btn.configure(state="disabled", text="РЕНДЕР...")
                threading.Thread(target=export_any_mosh, args=(self, p), daemon=True).start()

if __name__ == "__main__":
    root = tk.Tk(); MoshStudioApp(root); root.mainloop()
