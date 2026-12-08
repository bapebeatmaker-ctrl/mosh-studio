import os
import subprocess
import tempfile
from PIL import Image
import imageio_ffmpeg
from glitch_fx import apply_glitch_stack

def extract_preview_frames(path):
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    tmp_dir = tempfile.mkdtemp()
    cmd = [ffmpeg, "-y", "-i", path, "-t", "15", "-vf", "fps=24,scale=640:-2", os.path.join(tmp_dir, "f_%04d.png")]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                   creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
    return [Image.open(os.path.join(tmp_dir, f)).convert("RGBA") for f in sorted(os.listdir(tmp_dir))]

def render_video_export(orig_path, out_path, is_video, base_img, dur_sec, weights, move_weights):
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    tmp_dir = tempfile.mkdtemp()
    prev = None

    if is_video:
        in_dir = tempfile.mkdtemp()
        subprocess.run([ffmpeg, "-y", "-i", orig_path, "-r", "24", os.path.join(in_dir, "in_%05d.png")],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        for idx, fn in enumerate(sorted(os.listdir(in_dir))):
            im = Image.open(os.path.join(in_dir, fn)).convert("RGBA")
            out_im, prev = apply_glitch_stack(im, weights, idx, prev, move_weights)
            out_im.save(os.path.join(tmp_dir, f"out_{idx:05d}.png"))
    else:
        for idx in range(int(dur_sec) * 24):
            out_im, prev = apply_glitch_stack(base_img, weights, idx, prev, move_weights)
            out_im.save(os.path.join(tmp_dir, f"out_{idx:05d}.png"))

    if out_path.lower().endswith(".mov"):
        cmd = [ffmpeg, "-y", "-framerate", "24", "-i", os.path.join(tmp_dir, "out_%05d.png"),
               "-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le", out_path]
    elif is_video:
        cmd = [ffmpeg, "-y", "-framerate", "24", "-i", os.path.join(tmp_dir, "out_%05d.png"),
               "-i", orig_path, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
               "-map", "0:v:0", "-map", "1:a?", "-shortest", out_path]
    else:
        cmd = [ffmpeg, "-y", "-framerate", "24", "-i", os.path.join(tmp_dir, "out_%05d.png"),
               "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", out_path]

    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                   creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
