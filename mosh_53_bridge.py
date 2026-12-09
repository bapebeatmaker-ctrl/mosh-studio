import os
import tempfile
import subprocess
import imageio_ffmpeg
from glitch53_fx import apply_glitch_53
from mosh_io import render_video_export

def render_53_video(src_img, video_frames, is_video, dur_sec, seed, out_path):
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    fps = 24
    total_f = len(video_frames) if (is_video and video_frames) else max(24, int(dur_sec) * fps)
    tmp_dir = tempfile.mkdtemp()
    for i in range(total_f):
        base = video_frames[i % len(video_frames)] if (is_video and video_frames) else src_img
        apply_glitch_53(base, seed, progress=i / max(1, total_f)).save(os.path.join(tmp_dir, f"f_{i:05d}.png"), "PNG")
    if out_path.lower().endswith(".mov"):
        cmd = [ffmpeg, "-y", "-framerate", str(fps), "-i", os.path.join(tmp_dir, "f_%05d.png"), "-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le", out_path]
    else:
        cmd = [ffmpeg, "-y", "-framerate", str(fps), "-i", os.path.join(tmp_dir, "f_%05d.png"), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", out_path]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)

def export_any_mosh(app, out_path):
    if app.mode_53:
        render_53_video(app.base_img, app.video_frames, app.is_video, int(app.dur_mode), app.seed_53, out_path)
    else:
        render_video_export(app.orig_path, app.base_img, app.is_video, int(app.dur_mode), [k.get_weight() for k in app.knobs], [mk.get_weight() for mk in app.move_knobs], out_path)
    app.root.after(0, lambda: app.save_btn.configure(state="normal", text="СОХРАНИТЬ РЕЗУЛЬТАТ"))
