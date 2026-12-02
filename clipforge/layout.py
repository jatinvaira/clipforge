"""Smart layout inference: detects streamer face-cam, talking-head primary face, or dual-speaker podcast regions."""
from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from . import config


def probe(path: str | Path) -> tuple[int, int, float]:
    r = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height:format=duration",
            "-of",
            "json",
            str(path),
        ],
        capture_output=True,
        text=True,
    )
    j = json.loads(r.stdout)
    w = int(j["streams"][0]["width"])
    h = int(j["streams"][0]["height"])
    dur = float(j.get("format", {}).get("duration") or 10.0)
    return w, h, max(0.5, dur)


def _sample_faces(path: str | Path, n: int = 8) -> tuple[int, int, list[list[float]]]:
    import cv2

    W, H, dur = probe(path)
    casc = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    tmp = Path(tempfile.mkdtemp())
    boxes: list[list[float]] = []
    try:
        for i in range(n):
            t = dur * (i + 0.5) / n
            f = tmp / f"{i}.jpg"
            subprocess.run(
                [config.FFMPEG, "-y", "-v", "error", "-ss", str(t), "-i", str(path), "-frames:v", "1", "-vf", "scale=960:-2", str(f)],
                capture_output=True,
            )
            img = cv2.imread(str(f))
            if img is None:
                continue
            g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            sc = W / img.shape[1]
            for (x, y, w, h) in casc.detectMultiScale(g, 1.1, 5, minSize=(28, 28)):
                boxes.append([x * sc, y * sc, w * sc, h * sc])
    finally:
        for p in tmp.glob("*"):
            p.unlink(missing_ok=True)
        tmp.rmdir()
    return W, H, boxes


def detect_cam(path: str | Path, n: int = 10) -> list[int] | None:
    """Detect a persistent small face-cam overlay."""
    W, H, boxes = _sample_faces(path, n=n)
    small = [b for b in boxes if b[3] < 0.30 * H]
    if len(small) < 3:
        return None
    b = np.array(small)
    cx, cy = b[:, 0] + b[:, 2] / 2, b[:, 1] + b[:, 3] / 2
    mx, my = np.median(cx), np.median(cy)
    keep = b[(abs(cx - mx) < 0.06 * W) & (abs(cy - my) < 0.08 * H)]
    if len(keep) < max(3, n // 3):
        return None
    fx, fy, fw, fh = np.median(keep, axis=0)
    bw = min(W, fw * 2.0)
    bh = min(fh * 2.5, H * 0.45)
    x = min(max(0.0, fx + fw / 2 - bw / 2), max(0.0, W - bw))
    y = min(max(0.0, fy + fh / 2 - bh * 0.5), max(0.0, H - bh))
    return [int(x) // 2 * 2, int(y) // 2 * 2, max(2, int(bw) // 2 * 2), max(2, int(bh) // 2 * 2)]


def detect_primary_face(path: str | Path) -> list[int] | None:
    """Detect the dominant speaker/subject face anywhere in the frame."""
    W, H, boxes = _sample_faces(path, n=6)
    if not boxes:
        return None
    b = np.array(boxes)
    fx, fy, fw, fh = np.median(b, axis=0)
    return [int(fx) // 2 * 2, int(fy) // 2 * 2, max(2, int(fw) // 2 * 2), max(2, int(fh) // 2 * 2)]


def detect_podcast_speakers(path: str | Path) -> list[list[int]]:
    """Return left/right speaker boxes for 2-person podcast split layout."""
    W, H, boxes = _sample_faces(path, n=6)
    left = [b for b in boxes if (b[0] + b[2] / 2) < W * 0.48]
    right = [b for b in boxes if (b[0] + b[2] / 2) >= W * 0.52]
    half_w = (W // 2) // 2 * 2
    even_h = H // 2 * 2
    if left and right:
        lb = np.median(np.array(left), axis=0)
        rb = np.median(np.array(right), axis=0)
        lw = min(W, max(half_w, int(lb[2] * 3.0) // 2 * 2))
        rw = min(W, max(half_w, int(rb[2] * 3.0) // 2 * 2))
        lx = max(0, min(W - lw, int(lb[0] + lb[2] / 2 - lw / 2) // 2 * 2))
        rx = max(0, min(W - rw, int(rb[0] + rb[2] / 2 - rw / 2) // 2 * 2))
        return [[lx, 0, lw, even_h], [rx, 0, rw, even_h]]
    return [[0, 0, half_w, even_h], [half_w, 0, half_w, even_h]]


def get(path: str | Path, layout_mode: str = "gaming_facecam") -> dict:
    """Infer or load cached layout metadata for a source video."""
    p = Path(path)
    f = p.with_suffix(".layout.json")
    W, H, dur = probe(p)
    d: dict = {}
    if f.exists():
        try:
            d = json.loads(f.read_text())
        except Exception:
            d = {}
    if "cam" not in d:
        try:
            d["cam"] = detect_cam(p)
        except Exception:
            d["cam"] = None
    if layout_mode == "talking_head" and not d.get("primary_face"):
        try:
            d["primary_face"] = detect_primary_face(p) or d.get("cam")
        except Exception:
            d["primary_face"] = d.get("cam")
    if layout_mode == "podcast_split" and not d.get("speakers"):
        try:
            d["speakers"] = detect_podcast_speakers(p)
        except Exception:
            hw = (W // 2) // 2 * 2
            eh = H // 2 * 2
            d["speakers"] = [[0, 0, hw, eh], [hw, 0, hw, eh]]
    try:
        f.write_text(json.dumps(d))
    except Exception:
        pass
    d["size"] = [W, H]
    d["duration"] = dur
    d["mode"] = layout_mode
    return d
