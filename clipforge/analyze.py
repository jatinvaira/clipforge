"""Multi-use-case moment detection: audio signal scoring, Whisper ASR (multi-language), and semantic LLM clipping."""
from __future__ import annotations

import threading
import subprocess
from pathlib import Path

import numpy as np

from . import ai, config

SR = 16000
_models: dict[str, object] = {}
_wlock = threading.Lock()


def audio_db(path: str | Path) -> np.ndarray:
    """Per-second loudness (dB) of the file's audio."""
    raw = subprocess.run(
        [config.FFMPEG, "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"],
        capture_output=True,
    ).stdout
    a = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768
    n = len(a) // SR
    if n == 0:
        return np.zeros(0)
    a = a[: n * SR].reshape(n, SR)
    return 20 * np.log10(np.sqrt((a**2).mean(axis=1)) + 1e-6)


def norm(x: np.ndarray) -> np.ndarray:
    if len(x) == 0:
        return x
    lo, hi = np.percentile(x, 5), np.percentile(x, 99)
    return np.clip((x - lo) / (hi - lo + 1e-9), 0, 1)


def heat_series(info: dict | None, n: int) -> np.ndarray:
    h = np.zeros(n)
    for seg in (info or {}).get("heatmap") or []:
        a, b = int(seg["start_time"]), int(np.ceil(seg["end_time"]))
        h[a : min(b, n)] = seg["value"]
    return h


def signal_score(path: str | Path, info: dict | None, w: dict) -> tuple[np.ndarray, int]:
    db = audio_db(path)
    n = len(db)
    if n == 0:
        return np.zeros(0), 0
    loud = norm(db - np.median(db))
    jump = np.zeros(n)
    for t in range(5, n):
        jump[t] = db[t] - db[t - 5 : t].mean()
    jump = norm(np.clip(jump, 0, None))
    heat = norm(heat_series(info, n))
    has_heat = heat.any()
    wl, wj, wh = w.get("loudness", 0.35), w.get("jump", 0.25), (w.get("heatmap", 0.25) if has_heat else 0)
    denom = max(1e-6, wl + wj + wh)
    s = (wl * loud + wj * jump + wh * heat) / denom
    k = np.ones(5) / 5
    return np.convolve(s, k, mode="same"), n


def pick_windows(score: np.ndarray, n: int, cc: dict, limit: int) -> list[dict]:
    lo, tgt, hi = cc["min_seconds"], cc["target_seconds"], cc["max_seconds"]
    tgt = max(lo, min(tgt, hi))
    s = score.copy()
    out = []
    for _ in range(limit * 3):
        t = int(s.argmax())
        if s[t] <= 0:
            break
        start = max(0, t - int(tgt * 0.6))
        end = min(n, start + tgt)
        start = max(0, end - tgt)
        if end - start >= lo:
            out.append({"start": float(start), "end": float(end), "peak": float(t), "signal": float(score[t])})
        s[max(0, t - tgt) : t + tgt] = 0
    if not out and n >= lo:
        end = min(n, tgt)
        out.append({"start": 0.0, "end": float(end), "peak": float(end / 2), "signal": 0.5})
    return out


def transcribe(path: str | Path, start: float, end: float, model_name: str, language: str = "en") -> list[dict]:
    """Whisper transcript of one window -> list of {start,end,text,words} (times relative to window start)."""
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        return []
    raw = subprocess.run(
        [
            config.FFMPEG,
            "-v",
            "error",
            "-ss",
            str(start),
            "-t",
            str(max(0.5, end - start)),
            "-i",
            str(path),
            "-vn",
            "-ac",
            "1",
            "-ar",
            str(SR),
            "-f",
            "s16le",
            "-",
        ],
        capture_output=True,
        check=True,
    ).stdout
    if not raw:
        return []
    audio = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768
    lang_arg = None if not language or language == "auto" else language
    with _wlock:
        model = _models.get(model_name)
        if model is None:
            model = WhisperModel(model_name, device="cpu", compute_type="int8")
            _models[model_name] = model
        segs, _ = model.transcribe(audio, vad_filter=True, language=lang_arg, word_timestamps=True)
        segs = list(segs)
    return [
        {
            "start": float(s.start),
            "end": float(s.end),
            "text": s.text.strip(),
            "words": [{"w": w.word.strip(), "start": float(w.start), "end": float(w.end)} for w in (s.words or [])],
        }
        for s in segs
    ]


def kw_score(text: str, kws: list[str]) -> float:
    t = (text or "").lower()
    if not kws:
        return 0.0
    return min(1.0, sum(1 for k in kws if k.lower() in t) / max(2, min(4, len(kws))))


def _slice_segments(full_segs: list[dict], start: float, end: float) -> list[dict]:
    out = []
    for s in full_segs:
        if s["end"] <= start or s["start"] >= end:
            continue
        words = [
            {"w": w["w"], "start": max(0.0, w["start"] - start), "end": min(end - start, w["end"] - start)}
            for w in s.get("words", [])
            if w["end"] > start and w["start"] < end
        ]
        out.append(
            {
                "start": max(0.0, s["start"] - start),
                "end": min(end - start, s["end"] - start),
                "text": s["text"],
                "words": words,
            }
        )
    return out


def _srt_ts(sec: float) -> str:
    ms = max(0, round(sec * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _vtt_ts(sec: float) -> str:
    return _srt_ts(sec).replace(",", ".")


def format_srt(segments: list[dict]) -> str:
    lines = []
    idx = 1
    for s in segments:
        txt = (s.get("text") or "").strip()
        if not txt:
            continue
        lines.append(f"{idx}\n{_srt_ts(s['start'])} --> {_srt_ts(s['end'])}\n{txt}\n")
        idx += 1
    return "\n".join(lines)


def format_vtt(segments: list[dict]) -> str:
    lines = ["WEBVTT\n"]
    for s in segments:
        txt = (s.get("text") or "").strip()
        if not txt:
            continue
        lines.append(f"{_vtt_ts(s['start'])} --> {_vtt_ts(s['end'])}\n{txt}\n")
    return "\n".join(lines)


def find_clips(
    path: str | Path,
    info: dict | None,
    cfg: dict,
    log=print,
    custom_prompt: str = "",
    api_key: str | None = None,
    usage_cb=None,
) -> list[dict]:
    cc, w = cfg["clip"], cfg["weights"]
    lang = cfg.get("language", "en")
    asr_model = cfg.get("asr", {}).get("model", "base")
    mode = cc.get("analysis_mode", "hybrid")

    log("Scanning audio for energy & heatmap signals…")
    score, n = signal_score(path, info, w)
    if n < cc["min_seconds"]:
        log(f"Video duration ({n}s) shorter than minimum ({cc['min_seconds']}s)")
        return []

    wins: list[dict] = []
    if mode in ("semantic", "hybrid") and (custom_prompt or mode == "semantic") and ai.key(api_key):
        log("Transcribing source for semantic topic detection…")
        try:
            full_segs = transcribe(path, 0, min(n, 3600), asr_model, language=lang)
        except Exception as e:
            log(f"Full transcription skipped: {e}")
            full_segs = []
        if full_segs:
            llm_wins = ai.semantic_windows(
                cfg.get("ai", {}).get("gemini_text_model", "gemini-2.5-flash"),
                full_segs,
                cfg,
                custom_prompt=custom_prompt,
                api_key=api_key,
                usage_cb=usage_cb,
            )
            for lw in llm_wins:
                try:
                    st = max(0.0, float(lw["start"]))
                    en = min(float(n), float(lw["end"]))
                    if en - st < cc["min_seconds"]:
                        en = min(float(n), st + cc["target_seconds"])
                    if en - st > cc["max_seconds"]:
                        en = st + cc["max_seconds"]
                    if en - st < cc["min_seconds"]:
                        continue
                    segs = _slice_segments(full_segs, st, en)
                    tr = " ".join(s["text"] for s in segs)
                    sig = float(score[int(min(n - 1, max(0, (st + en) / 2)))]) if len(score) else 0.5
                    kw = kw_score(tr, cfg.get("keywords", []))
                    sc = round(max(float(lw.get("score", 0.7)), sig), 3)
                    wins.append(
                        {
                            "start": round(st, 2),
                            "end": round(en, 2),
                            "peak": round((st + en) / 2, 2),
                            "signal": round(sig, 3),
                            "kw": round(kw, 3),
                            "score": sc,
                            "label": str(lw.get("label", ""))[:60],
                            "segments": segs,
                            "transcript": tr,
                        }
                    )
                except Exception:
                    continue

    if not wins:
        wins = pick_windows(score, n, cc, cc["max_per_source"] * 2)
        log(f"{len(wins)} candidate moments — transcribing them")
        wk = w.get("keywords", 0.2)
        for win in wins:
            try:
                win["segments"] = transcribe(path, win["start"], win["end"], asr_model, language=lang)
            except Exception as e:
                log(f"transcribe skipped: {e}")
                win["segments"] = []
            win["transcript"] = " ".join(s["text"] for s in win["segments"])
            win["kw"] = kw_score(win["transcript"], cfg.get("keywords", []))
            win["score"] = round((win["signal"] + wk * win["kw"]) / (1 + wk), 3)

    filtered = [x for x in wins if x["score"] >= cc["min_score"]]
    if not filtered and wins:
        filtered = wins[:1]
    filtered.sort(key=lambda x: -x["score"])
    return filtered[: cc["max_per_source"]]
