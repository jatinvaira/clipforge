"""Profile-aware thumbnail generation (two-step Gemini art director + frame fallback)."""
from __future__ import annotations

import subprocess
import tempfile
import time
from pathlib import Path

from . import ai, config

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
SPEC = {
    "9:16": dict(
        w=1080,
        h=1920,
        aspect="9:16",
        ref="720:1280",
        fmt="Aspect ratio: PORTRAIT 9:16 (1080x1920). Keep headline inside the top 60% and away from bottom-right UI buttons.",
    ),
    "1:1": dict(
        w=1080,
        h=1080,
        aspect="1:1",
        ref="720:720",
        fmt="Aspect ratio: SQUARE 1:1 (1080x1080). Keep focal subject centered and text punchy.",
    ),
    "4:5": dict(
        w=1080,
        h=1350,
        aspect="4:5",
        ref="720:900",
        fmt="Aspect ratio: PORTRAIT FEED 4:5 (1080x1350). Bold focal subject and clean top-third headline.",
    ),
    "16:9": dict(
        w=1920,
        h=1080,
        aspect="16:9",
        ref="1280:720",
        fmt="Aspect ratio: LANDSCAPE 16:9 (1920x1080).",
    ),
}
RULES = (
    "Hard rules: {fmt} Keep the bottom-right corner (12% width/height) clean and uncluttered. "
    "No borders, watermarks, or collage grids. Stay faithful to the reference frames."
)


def extract_frames(
    source_path: str | Path | None,
    clip_video_path: str | Path,
    start: float,
    duration: float,
    peak: float,
    aspect_ratio: str = "9:16",
    cam: list[int] | None = None,
    source_size: tuple[int, int] | None = None,
) -> list[Path]:
    spec = SPEC.get(aspect_ratio, SPEC["9:16"])
    d = Path(tempfile.mkdtemp())
    out: list[Path] = []
    if source_path and Path(source_path).exists():
        times = [start + duration * 0.2, peak, start + duration * 0.8]
        inp = str(source_path)
        if aspect_ratio in ("9:16", "4:5", "1:1"):
            vf = f"scale={spec['ref']}:force_original_aspect_ratio=increase,crop={spec['ref']}"
        else:
            vf = f"scale={spec['ref']}:force_original_aspect_ratio=increase,crop={spec['ref']}"
            if cam and source_size:
                W, H = source_size
                x, y, w, _h = cam
                x0, x1 = (0, x) if x + w / 2 > W / 2 else (x + w, W)
                cw = max(2, (x1 - x0) // 2 * 2)
                ch = max(2, min(H, int(cw * 9 / 16)) // 2 * 2)
                if cw > 100 and ch > 100:
                    vf = f"crop={cw}:{ch}:{x0}:{(H - ch) // 2},scale={spec['ref']}"
    else:
        inp = str(clip_video_path)
        times = [duration * f for f in (0.2, 0.5, 0.8)]
        vf = f"scale={spec['ref']}:force_original_aspect_ratio=increase,crop={spec['ref']}"

    for i, t in enumerate(times):
        f = d / f"{i}.jpg"
        subprocess.run(
            [config.FFMPEG, "-y", "-v", "error", "-ss", str(max(0.0, t)), "-i", inp, "-frames:v", "1", "-vf", vf, str(f)],
            check=True,
        )
        out.append(f)
    return out


def write_brief(
    meta: dict,
    frames: list[Path],
    spec: dict,
    cfg: dict,
    api_key: str | None = None,
    usage_cb=None,
) -> tuple[str, str]:
    tmpl = (cfg.get("thumbnail", {}).get("prompt_template") or config.prompt("thumbnail_director")).replace(
        "{format_spec}", spec["fmt"]
    )
    ask = (
        f"{tmpl}\n\n---\nCLIP CONTEXT\nProfile: {cfg.get('profile_name', 'Creator')}\n"
        f"Title: {meta.get('title', '')}\nSource: {meta.get('source', {}).get('title', '')}\n"
        f"Transcript: {(meta.get('transcript') or '')[:900] or '(no speech)'}\n"
        "Three screenshots are attached in chronological order.\n"
        'Return ONLY JSON: {"text": "<headline in ALL CAPS or empty>", "image_prompt": "<complete image brief>"}'
    )
    j = ai.text_json(
        cfg.get("ai", {}).get("gemini_text_model", "gemini-2.5-flash"),
        ask,
        [f.read_bytes() for f in frames],
        tag="thumb_brief",
        cfg=cfg,
        api_key=api_key,
        usage_cb=usage_cb,
    )
    return j["image_prompt"].strip(), (j.get("text") or "").strip().upper()


def _finish(raw_path: Path, dest: Path, crop: float, spec: dict) -> None:
    vf = f"crop=iw*{crop}:ih*{crop}:0:0,scale={spec['w']}:{spec['h']}" if crop < 1 else f"scale={spec['w']}:{spec['h']}"
    subprocess.run([config.FFMPEG, "-y", "-v", "error", "-i", str(raw_path), "-vf", vf, "-q:v", "2", str(dest)], check=True)


def make_thumbnail(
    dest: Path,
    meta: dict,
    frames: list[Path],
    cfg: dict,
    prompt_override: str | None = None,
    aspect_ratio: str = "9:16",
    api_key: str | None = None,
    usage_cb=None,
) -> dict:
    """Create thumbnail at `dest` via Gemini or frame+drawtext fallback."""
    tcfg = cfg.get("thumbnail", {})
    spec = SPEC.get(aspect_ratio, SPEC["9:16"])
    fallback_text = tcfg.get("fallback_headline") or cfg.get("profile_name", "HIGHLIGHT").upper()[:16]
    text = (meta.get("thumb_text") or fallback_text).upper()
    used = "frame"
    prompt = prompt_override

    if tcfg.get("provider", "auto") != "template" and ai.key(api_key):
        try:
            if not prompt:
                prompt, t2 = write_brief(meta, frames, spec, cfg, api_key=api_key, usage_cb=usage_cb)
                if t2:
                    text = t2
            raw = Path(tempfile.mkdtemp()) / "g.png"
            img_bytes = ai.image(
                tcfg.get("model", "gemini-2.5-flash-image"),
                f"{prompt}\n\n{RULES.format(fmt=spec['fmt'])}",
                [f.read_bytes() for f in frames],
                spec["aspect"],
                cfg=cfg,
                api_key=api_key,
                usage_cb=usage_cb,
            )
            raw.write_bytes(img_bytes)
            _finish(raw, dest, float(tcfg.get("corner_crop", 0.92)), spec)
            used = "gemini"
        except Exception as e:
            print("gemini thumbnail failed, using frame fallback:", e)

    if used == "frame":
        tmp_dir = Path(tempfile.mkdtemp())
        base = tmp_dir / "b.jpg"
        subprocess.run(
            [config.FFMPEG, "-y", "-v", "error", "-i", str(frames[min(1, len(frames) - 1)]), "-vf", f"scale={spec['w']}:{spec['h']}", str(base)],
            check=True,
        )
        tf = tmp_dir / "t.txt"
        wds = (text or fallback_text)[:28].split()
        half = (len(wds) + 1) // 2
        tf.write_text(" ".join(wds[:half]) + ("\n" + " ".join(wds[half:]) if wds[half:] else ""))
        pos = "y=150" if spec["h"] >= spec["w"] else "y=h-text_h-80"
        fsize = 110 if spec["h"] >= spec["w"] else 96
        if Path(FONT).exists():
            vf = (
                f"drawtext=fontfile={FONT}:textfile={tf}:fontsize={fsize}:fontcolor=white:borderw=8:"
                f"bordercolor=black:line_spacing=10:x=(w-text_w)/2:{pos},eq=saturation=1.22:contrast=1.06"
            )
        else:
            vf = "eq=saturation=1.22:contrast=1.06"
        subprocess.run([config.FFMPEG, "-y", "-v", "error", "-i", str(base), "-vf", vf, "-q:v", "2", str(dest)], check=True)

    return {"used": used, "thumb_text": text, "thumb_prompt": prompt or "", "thumb_v": int(time.time())}


def make(cid: str, prompt: str | None = None) -> str:
    """Legacy single-user wrapper retained for backward compatibility."""
    from . import store

    cfg = config.load()
    meta = store.load(cid)
    dest = store.folder(cid) / "thumbnail.jpg"
    clip_mp4 = store.folder(cid) / "clip.mp4"
    orient = "16:9" if cfg.get("clip", {}).get("mode") == "landscape" else "9:16"
    frames = extract_frames(
        meta.get("source_file"),
        clip_mp4,
        meta.get("start", 0.0),
        meta.get("duration", 15.0),
        meta.get("peak", 7.5),
        aspect_ratio=orient,
    )
    res = make_thumbnail(dest, meta, frames, cfg, prompt_override=prompt, aspect_ratio=orient)
    store.update(
        cid,
        thumbnail=True,
        thumbnail_by=res["used"],
        thumb_v=res["thumb_v"],
        thumb_text=res["thumb_text"],
        thumb_prompt=res["thumb_prompt"] or meta.get("thumb_prompt"),
    )
    return res["used"]
