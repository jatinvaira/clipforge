"""Multi-format ffmpeg video renderer with 6 layout modes, 4 aspect ratios, and 5 caption presets."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

from .config import FFMPEG
from .saas.ssrf import sanitize_ass_text

ASPECT_DIMENSIONS: dict[str, tuple[int, int]] = {
    "9:16": (1080, 1920),
    "1:1": (1080, 1080),
    "4:5": (1080, 1350),
    "16:9": (1920, 1080),
}

# ASS colors are BGR (&H00BBGGRR&)
CAPTION_STYLES: dict[str, dict] = {
    "bold_yellow": {
        "font": "DejaVu Sans",
        "size_v": 76,
        "size_h": 56,
        "primary": "&H00FFFFFF&",
        "highlight": "&H0000E5FF&",
        "outline": "&H00000000&",
        "back": "&H80000000&",
        "border_style": 1,
        "outline_w": 5,
        "shadow": 2,
        "uppercase": True,
    },
    "neon_pop": {
        "font": "DejaVu Sans",
        "size_v": 80,
        "size_h": 58,
        "primary": "&H00FFFFFF&",
        "highlight": "&H007F3DFF&",
        "outline": "&H00200818&",
        "back": "&HA0000000&",
        "border_style": 1,
        "outline_w": 6,
        "shadow": 3,
        "uppercase": True,
    },
    "minimal_clean": {
        "font": "DejaVu Sans",
        "size_v": 64,
        "size_h": 48,
        "primary": "&H00F2F4F8&",
        "highlight": "&H00A7F3D0&",
        "outline": "&H00111827&",
        "back": "&H60000000&",
        "border_style": 1,
        "outline_w": 3,
        "shadow": 1,
        "uppercase": False,
    },
    "podcast_box": {
        "font": "DejaVu Sans",
        "size_v": 68,
        "size_h": 50,
        "primary": "&H00FFFFFF&",
        "highlight": "&H0066D1FF&",
        "outline": "&H0012131A&",
        "back": "&HC012131A&",
        "border_style": 3,
        "outline_w": 8,
        "shadow": 0,
        "uppercase": False,
    },
    "karaoke_glow": {
        "font": "DejaVu Sans",
        "size_v": 78,
        "size_h": 56,
        "primary": "&H00D1D5DB&",
        "highlight": "&H0034D399&",
        "outline": "&H00000000&",
        "back": "&H80000000&",
        "border_style": 1,
        "outline_w": 5,
        "shadow": 4,
        "uppercase": True,
    },
}


def _ts(t: float) -> str:
    cs = max(0, round(t * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def _even(v: float | int) -> int:
    return max(2, int(v) // 2 * 2)


def groups(segments: list[dict], size: int = 3, gap: float = 0.6) -> list[list[dict]]:
    words = [w for s in segments for w in s.get("words", []) if w.get("w")]
    if not words:
        # Fallback if edited transcript has segment text without word timings
        out = []
        for s in segments:
            toks = (s.get("text") or "").split()
            if not toks:
                continue
            dur = max(0.3, float(s["end"]) - float(s["start"]))
            step = dur / len(toks)
            chunk = [
                {"w": tok, "start": float(s["start"]) + i * step, "end": float(s["start"]) + (i + 1) * step}
                for i, tok in enumerate(toks)
            ]
            for i in range(0, len(chunk), size):
                out.append(chunk[i : i + size])
        return out

    out, cur = [], []
    for w in words:
        if cur and (len(cur) >= size or w["start"] - cur[-1]["end"] > gap or re.search(r"[.!?]$", cur[-1]["w"])):
            out.append(cur)
            cur = []
        cur.append(w)
    if cur:
        out.append(cur)
    return out


def write_ass(
    segments: list[dict],
    path: str | Path,
    dims: tuple[int, int] = (1080, 1920),
    caption_style: str = "bold_yellow",
    margin_v: int | None = None,
) -> None:
    """Write word-accurate ASS subtitles using one of the 5 studio caption presets."""
    W, H = dims
    vertical = H >= W
    st = CAPTION_STYLES.get(caption_style, CAPTION_STYLES["bold_yellow"])
    fs = st["size_v"] if vertical else st["size_h"]
    mv = margin_v if margin_v is not None else (int(H * 0.24) if vertical else 90)
    head = (
        f"[Script Info]\nScriptType: v4.00+\nPlayResX: {W}\nPlayResY: {H}\nWrapStyle: 2\nScaledBorderAndShadow: yes\n\n"
        "[V4+ Styles]\nFormat: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,"
        "Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,"
        "MarginL,MarginR,MarginV,Encoding\n"
        f"Style: D,{st['font']},{fs},{st['primary']},{st['primary']},{st['outline']},{st['back']},"
        f"1,0,0,0,100,100,0,0,{st['border_style']},{st['outline_w']},{st['shadow']},2,60,60,{mv},1\n\n"
        "[Events]\nFormat: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n"
    )
    gs = groups(segments)
    lines = []
    for gi, g in enumerate(gs):
        raw_texts = [sanitize_ass_text(w["w"]) for w in g]
        texts = [t.upper() if st["uppercase"] else t for t in raw_texts]
        nxt = gs[gi + 1][0]["start"] if gi + 1 < len(gs) else 1e9
        for i, w in enumerate(g):
            start = float(w["start"])
            spoken_end = min(float(w["end"]), start + max(0.35, 0.12 * max(1, len(texts[i]))))
            end = float(g[i + 1]["start"]) if i + 1 < len(g) else min(spoken_end + 0.2, nxt)
            end = max(end, start + 0.08)
            txt = " ".join(f"{{\\c{st['highlight']}}}{t}{{\\c{st['primary']}}}" if j == i else t for j, t in enumerate(texts))
            lines.append(f"Dialogue: 0,{_ts(start)},{_ts(end)},D,,0,0,0,,{txt}")
    Path(path).write_text(head + "\n".join(lines) + "\n", encoding="utf-8")


def _build_filter(
    W: int,
    H: int,
    TW: int,
    TH: int,
    layout_mode: str,
    layout: dict | None,
    sub_filter: str,
) -> str:
    cam = (layout or {}).get("cam")
    primary_face = (layout or {}).get("primary_face") or cam
    speakers = (layout or {}).get("speakers") or []

    if layout_mode == "landscape" or (TW > TH):
        return f"[0:v]scale={TW}:{TH}:force_original_aspect_ratio=decrease,pad={TW}:{TH}:(ow-iw)/2:(oh-ih)/2,setsar=1{sub_filter}[v]"

    if layout_mode == "gaming_facecam" and cam:
        top_h = _even(TH * 0.615)
        bot_h = _even(TH - top_h)
        cw = min(W, _even(H * TW / top_h))
        gx = max(0, _even((W - cw) / 2))
        cx, cy, cwid, chei = cam
        cx = max(0, min(W - 2, _even(cx)))
        cy = max(0, min(H - 2, _even(cy)))
        cwid = min(W - cx, max(2, _even(cwid)))
        chei = min(H - cy, max(2, _even(chei)))
        return (
            f"[0:v]split=3[g][c1][c2];"
            f"[g]crop={cw}:{H}:{gx}:0,scale={TW}:{top_h},setsar=1[game];"
            f"[c1]crop={cwid}:{chei}:{cx}:{cy},scale={TW}:{bot_h}:force_original_aspect_ratio=increase,crop={TW}:{bot_h},boxblur=30:6,setsar=1[cbg];"
            f"[c2]crop={cwid}:{chei}:{cx}:{cy},scale=-2:{max(64, bot_h - 40)},setsar=1[cfg];"
            f"[cbg][cfg]overlay=(W-w)/2:(H-h)/2[cam];"
            f"[game][cam]vstack{sub_filter}[v]"
        )

    if layout_mode == "podcast_split" and len(speakers) >= 2:
        top_h = _even(TH // 2)
        bot_h = _even(TH - top_h)
        s1, s2 = speakers[0], speakers[1]
        x1, y1, w1, h1 = max(0, _even(s1[0])), max(0, _even(s1[1])), min(W, _even(s1[2])), min(H, _even(s1[3]))
        x2, y2, w2, h2 = max(0, _even(s2[0])), max(0, _even(s2[1])), min(W, _even(s2[2])), min(H, _even(s2[3]))
        w1, h1 = min(w1, W - x1), min(h1, H - y1)
        w2, h2 = min(w2, W - x2), min(h2, H - y2)
        return (
            f"[0:v]split=2[p1][p2];"
            f"[p1]crop={w1}:{h1}:{x1}:{y1},scale={TW}:{top_h}:force_original_aspect_ratio=increase,crop={TW}:{top_h},setsar=1[top];"
            f"[p2]crop={w2}:{h2}:{x2}:{y2},scale={TW}:{bot_h}:force_original_aspect_ratio=increase,crop={TW}:{bot_h},setsar=1[bot];"
            f"[top][bot]vstack{sub_filter}[v]"
        )

    if layout_mode == "screen_pip":
        top_h = _even(TH * 0.68)
        bot_h = _even(TH - top_h)
        if cam:
            cx, cy, cwid, chei = cam
            cx = max(0, min(W - 2, _even(cx)))
            cy = max(0, min(H - 2, _even(cy)))
            cwid = min(W - cx, max(2, _even(cwid)))
            chei = min(H - cy, max(2, _even(chei)))
            return (
                f"[0:v]split=2[scr][cam0];"
                f"[scr]scale={TW}:{top_h}:force_original_aspect_ratio=decrease,pad={TW}:{top_h}:(ow-iw)/2:(oh-ih)/2,setsar=1[top];"
                f"[cam0]crop={cwid}:{chei}:{cx}:{cy},scale={TW}:{bot_h}:force_original_aspect_ratio=increase,crop={TW}:{bot_h},setsar=1[bot];"
                f"[top][bot]vstack{sub_filter}[v]"
            )
        return (
            f"[0:v]split=2[scr][bg];"
            f"[scr]scale={TW}:{top_h}:force_original_aspect_ratio=decrease,pad={TW}:{top_h}:(ow-iw)/2:(oh-ih)/2,setsar=1[top];"
            f"[bg]scale={TW}:{bot_h}:force_original_aspect_ratio=increase,crop={TW}:{bot_h},boxblur=28:6,setsar=1[bot];"
            f"[top][bot]vstack{sub_filter}[v]"
        )

    if layout_mode == "talking_head":
        target_ratio = TW / TH
        if W / H >= target_ratio:
            ch = _even(H)
            cw = min(W, _even(H * target_ratio))
        else:
            cw = _even(W)
            ch = min(H, _even(W / target_ratio))
        if primary_face:
            fx = primary_face[0] + primary_face[2] / 2
            fy = primary_face[1] + primary_face[3] / 2
            gx = max(0, min(W - cw, _even(fx - cw / 2)))
            gy = max(0, min(H - ch, _even(fy - ch * 0.4)))
        else:
            gx = max(0, _even((W - cw) / 2))
            gy = max(0, _even((H - ch) / 2))
        return f"[0:v]crop={cw}:{ch}:{gx}:{gy},scale={TW}:{TH},setsar=1{sub_filter}[v]"

    # Default: blur_fill (universal adaptive layout)
    if TW == TH:
        s = min(W, H)
        gx, gy = max(0, _even((W - s) / 2)), max(0, _even((H - s) / 2))
        return f"[0:v]crop={_even(s)}:{_even(s)}:{gx}:{gy},scale={TW}:{TH},setsar=1{sub_filter}[v]"
    top_h = _even(TH * 0.68)
    bot_h = _even(TH - top_h)
    cw = min(W, _even(H * TW / top_h))
    gx = max(0, _even((W - cw) / 2))
    return (
        f"[0:v]split=2[g][b];"
        f"[g]crop={cw}:{H}:{gx}:0,scale={TW}:{top_h},setsar=1[game];"
        f"[b]scale={TW}:{bot_h}:force_original_aspect_ratio=increase,crop={TW}:{bot_h},boxblur=30:6,setsar=1[bot];"
        f"[game][bot]vstack{sub_filter}[v]"
    )


def render(
    src: str | Path,
    start: float,
    end: float,
    out: str | Path,
    mode: str = "shorts",
    segments: list[dict] | None = None,
    captions: bool = True,
    layout: dict | None = None,
    aspect_ratio: str | None = None,
    layout_mode: str | None = None,
    caption_style: str = "bold_yellow",
) -> Path:
    """Render a clip with the selected aspect ratio, layout mode, and caption preset."""
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    ar = aspect_ratio or ("16:9" if mode == "landscape" else "9:16")
    TW, TH = ASPECT_DIMENSIONS.get(ar, (1080, 1920))
    lmode = layout_mode or ("landscape" if ar == "16:9" else ("gaming_facecam" if (layout or {}).get("cam") else "blur_fill"))
    W, H = (layout or {}).get("size", (1920, 1080))
    W, H = _even(W), _even(H)

    ass = None
    if captions and segments:
        ass = out.with_suffix(".ass")
        margin_v = int(TH * 0.24) if lmode in ("gaming_facecam", "blur_fill") else int(TH * 0.14)
        write_ass(segments, ass, dims=(TW, TH), caption_style=caption_style, margin_v=margin_v)
    sub_filter = f",ass={ass.name}" if ass else ""
    fc = _build_filter(W, H, TW, TH, lmode, layout, sub_filter)

    cmd = [
        FFMPEG,
        "-y",
        "-v",
        "error",
        "-ss",
        str(max(0.0, float(start))),
        "-t",
        str(max(0.5, float(end) - float(start))),
        "-i",
        str(Path(src).resolve()),
        "-filter_complex",
        fc,
        "-map",
        "[v]",
        "-map",
        "0:a?",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "21",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        "-movflags",
        "+faststart",
        out.name,
    ]
    r = subprocess.run(cmd, cwd=out.parent, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg render failed: {r.stderr[-400:]}")
    return out
