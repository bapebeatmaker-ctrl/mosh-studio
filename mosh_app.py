import random
import threading
import tkinter as tk
from tkinter import filedialog, messagebox
from PIL import Image, ImageTk
from glitch_fx import FX_NAMES, apply_glitch_stack
from mosh_knobs import HybridGlitchKnob
from mosh_io import extract_preview_frames, render_video_export

try:
    import windnd
except Exception:
    windnd = None

VIDEO_EXTS = (".mp4", ".mov", ".mkv", ".avi", ".webm")

class MoshStudioApp:
    def __init__(self, root):
        self.root = root
        self.root.title("MOSH STUDIO — Glitch & Datamosh Synthesizer")
        self.root.geometry("920x660")
        self.root.configure(bg="#0f0f12")
        self.root.resizable(False, False)
        self.orig_path, self.is_video, self.base_img = None, False, None
        self.video_frames, self.knobs, self.dur_mode = [], [], "3"
        self.playing, self.frame_idx, self.prev_rgb = False, 0, None
        self._build_ui()

    def _build_ui(self):
        left_col = tk.Frame(self.root, bg="#141418", width=110)
        left_col.place(x=16, y=16, width=110, height=628)
        for i in range(7):
            k = HybridGlitchKnob(left_col, FX_NAMES[i], self._on_knob_change)
            k.place(x=11, y=6 + i * 76)
            self.knobs.append(k)
        tk.Button(left_col, text="⚡ RANDOM", bg="#dc2626", fg="white", activebackground="#b91c1c",
                  font=("Arial", 8, "bold"), relief="flat", cursor="hand2", command=self.randomize_fx).place(x=11, y=548, width=88, height=46)

        right_col = tk.Frame(self.root, bg="#141418", width=110)
        right_col.place(x=794, y=16, width=110, height=628)
        for i in range(7, 15):
            k = HybridGlitchKnob(right_col, FX_NAMES[i], self._on_knob_change)
            k.place(x=11, y=6 + (i - 7) * 76)
            self.knobs.append(k)

        mon_frame = tk.Frame(self.root, bg="#18181d", highlightbackground="#2e2e36", highlightthickness=2)
        mon_frame.place(x=140, y=16, width=640, height=520)
        self.canvas = tk.Canvas(mon_frame, bg="#09090b", highlightthickness=0, cursor="hand2")
        self.canvas.place(x=6, y=6, width=624, height=504)
        self.canvas.bind("<Button-1>", lambda e: self.load_file())
        self.canvas.create_text(312, 240, text="ПЕРЕТАЩИ СЮДА КАРТИНКУ ИЛИ ВИДЕО", fill="#71717a", font=("Arial", 13, "bold"))
        self.canvas.create_text(312, 268, text="(или кликни по экрану для выбора файла)", fill="#52525b", font=("Arial", 10))

        bot = tk.Frame(self.root, bg="#141418")
        bot.place(x=140, y=548, width=640, height=96)
        self.dur_btns = {}
        for idx, (val, lbl) in enumerate([("0", "PNG / ФОТО"), ("3", "3 СЕК"), ("5", "5 СЕК"), ("10", "10 СЕК"), ("15", "15 СЕК")]):
            b = tk.Button(bot, text=lbl, font=("Arial", 8, "bold"), relief="flat", cursor="hand2", command=lambda v=val: self.set_dur(v))
            b.place(x=12 + idx * 124, y=10, width=118, height=32)
            self.dur_btns[val] = b

        self.play_btn = tk.Button(bot, text="▶ PLAY / ANIMATE", bg="#27272e", fg="white", font=("Arial", 9, "bold"), relief="flat", cursor="hand2", command=self.toggle_play)
        self.play_btn.place(x=12, y=52, width=190, height=34)
        tk.Button(bot, text="СБРОС", bg="#27272e", fg="#a1a1aa", font=("Arial", 9, "bold"), relief="flat", cursor="hand2", command=self.reset_fx).place(x=212, y=52, width=110, height=34)
        self.save_btn = tk.Button(bot, text="СОХРАНИТЬ РЕЗУЛЬТАТ", bg="#10b981", fg="white", font=("Arial", 10, "bold"), relief="flat", cursor="hand2", command=self.save_result)
        self.save_btn.place(x=332, y=52, width=296, height=34)

        self.set_dur("3")
        if windnd:
            windnd.hook_dropfiles(self.root, func=self._on_drop)

    def set_dur(self, val):
        self.dur_mode = val
        for k, b in self.dur_btns.items():
            b.configure(bg="#dc2626" if k == val else "#222228", fg="white" if k == val else "#a1a1aa")

    def randomize_fx(self):
        chosen = random.sample(range(15), random.randint(2, 5))
        for i, k in enumerate(self.knobs):
            k.set_state(i in chosen, random.uniform(0.25, 0.95) if i in chosen else k.value)
        self._on_knob_change()

    def reset_fx(self):
        for k in self.knobs:
            k.set_state(False, 0.5)
        self._on_knob_change()

    def _on_drop(self, files):
        if files:
            self.load_file(files[0].decode("mbcs", errors="ignore") if isinstance(files[0], bytes) else str(files[0]))

    def load_file(self, p=None):
        if not p:
            p = filedialog.askopenfilename(filetypes=[("Media", "*.png *.jpg *.jpeg *.webp *.mp4 *.mov *.mkv *.avi"), ("All", "*.*")])
        if not p:
            return
        self.playing = False
        self.play_btn.configure(text="▶ PLAY / ANIMATE")
        self.orig_path, self.prev_rgb, self.frame_idx = p, None, 0
        if p.lower().endswith(VIDEO_EXTS):
            self.is_video = True
            self.video_frames = extract_preview_frames(p)
            self.base_img = self.video_frames[0] if self.video_frames else None
        else:
            self.is_video, self.video_frames = False, []
            self.base_img = Image.open(p).convert("RGBA")
        self._render_current()

    def _on_knob_change(self):
        if not self.playing:
            self._render_current()

    def _render_current(self):
        if self.base_img is None:
            return
        src = self.video_frames[self.frame_idx % len(self.video_frames)] if (self.is_video and self.video_frames) else self.base_img
        res_img, self.prev_rgb = apply_glitch_stack(src, [k.get_weight() for k in self.knobs], self.frame_idx, self.prev_rgb)
        disp = res_img.copy()
        disp.thumbnail((616, 496), Image.Resampling.BILINEAR)
        self.tk_img = ImageTk.PhotoImage(disp)
        self.canvas.delete("all")
        self.canvas.create_image(312, 252, image=self.tk_img, anchor="center")

    def toggle_play(self):
        if self.base_img is None:
            return
        if self.playing:
            self.playing = False
            self.play_btn.configure(text="▶ PLAY / ANIMATE")
        else:
            if self.dur_mode == "0" and not self.is_video:
                self.set_dur("3")
            self.playing = True
            self.play_btn.configure(text="■ STOP")
            self._play_loop()

    def _play_loop(self):
        if not self.playing:
            return
        max_f = len(self.video_frames) if (self.is_video and self.video_frames) else int(self.dur_mode) * 24
        self.frame_idx = (self.frame_idx + 1) % max(1, max_f)
        self._render_current()
        self.root.after(42, self._play_loop)

    def save_result(self):
        if self.base_img is None:
            return
        self.playing = False
        self.play_btn.configure(text="▶ PLAY / ANIMATE")
        weights = [k.get_weight() for k in self.knobs]
        if self.dur_mode == "0" and not self.is_video:
            p = filedialog.asksaveasfilename(defaultextension=".png", filetypes=[("PNG с прозрачностью", "*.png")])
            if p:
                out_img, _ = apply_glitch_stack(self.base_img, weights, self.frame_idx, None)
                out_img.save(p, "PNG")
                messagebox.showinfo("Готово", "Чистый PNG без водяных знаков сохранён!")
            return
        p = filedialog.asksaveasfilename(defaultextension=".mp4", filetypes=[("MP4 Видео", "*.mp4"), ("MOV с прозрачностью", "*.mov")])
        if p:
            self.save_btn.configure(state="disabled", text="РЕНДЕР ВИДЕО...")
            threading.Thread(target=self._save_w, args=(p, weights), daemon=True).start()

    def _save_w(self, p, weights):
        render_video_export(self.orig_path, p, self.is_video, self.base_img, self.dur_mode, weights)
        self.root.after(0, lambda: self.save_btn.configure(state="normal", text="СОХРАНИТЬ РЕЗУЛЬТАТ"))
        self.root.after(0, lambda: messagebox.showinfo("Готово", "Видео успешно сохранено без водяных знаков!"))

if __name__ == "__main__":
    root = tk.Tk()
    app = MoshStudioApp(root)
    root.mainloop()  
