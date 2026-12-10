"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { FileVideo, Link2, Radio, Sparkles, Trash2, UploadCloud } from "lucide-react";
import AppShell from "@/components/AppShell";
import { api, ContentProfile, getToken, JobItem, SourceItem, uploadWithProgress, WorkspaceSummary } from "@/lib/api";

function SourcesInner({ workspace }: { workspace: WorkspaceSummary }) {
  const [profiles, setProfiles] = useState<ContentProfile[]>([]);
  const [jobs, setJobs] = useState<JobItem[]>([]);
  const [sources, setSources] = useState<SourceItem[]>([]);

  const [profileId, setProfileId] = useState("");
  const [aspectRatio, setAspectRatio] = useState("9:16");
  const [layoutMode, setLayoutMode] = useState("blur_fill");
  const [captionStyle, setCaptionStyle] = useState("bold_yellow");
  const [language, setLanguage] = useState("en");
  const [analysisMode, setAnalysisMode] = useState("hybrid");
  const [customPrompt, setCustomPrompt] = useState("");
  const [cleanFeed, setCleanFeed] = useState(false);

  const [urlInput, setUrlInput] = useState("");
  const [urlTitle, setUrlTitle] = useState("");
  const [liveUrl, setLiveUrl] = useState("");
  const [liveName, setLiveName] = useState("");
  const [uploadPct, setUploadPct] = useState<number | null>(null);
  const [err, setErr] = useState("");
  const [notice, setNotice] = useState("");

  const loadData = async () => {
    const [pr, jb, sr] = await Promise.all([
      api<ContentProfile[]>(`/workspaces/${workspace.id}/profiles`),
      api<JobItem[]>(`/workspaces/${workspace.id}/jobs`),
      api<SourceItem[]>(`/workspaces/${workspace.id}/sources`),
    ]);
    setProfiles(pr);
    setJobs(jb);
    setSources(sr);
    if (!profileId && pr.length > 0) {
      const preset = new URLSearchParams(window.location.search).get("preset") || "";
      const matched = preset
        ? pr.find((p) => p.slug.includes(preset) || p.category.includes(preset))
        : undefined;
      const chosen = matched || pr[0];
      setProfileId(chosen.id);
      const cs = chosen.clip_settings || {};
      if (cs.aspect_ratio) setAspectRatio(String(cs.aspect_ratio));
      if (cs.layout_mode) setLayoutMode(String(cs.layout_mode));
      if (cs.caption_style) setCaptionStyle(String(cs.caption_style));
      if (cs.analysis_mode) setAnalysisMode(String(cs.analysis_mode));
      if (chosen.language) setLanguage(chosen.language);
    }
  };

  useEffect(() => {
    loadData();
    const tok = getToken();
    const es = new EventSource(`/api/v1/workspaces/${workspace.id}/events?token=${encodeURIComponent(tok || "")}`);
    es.onmessage = () => {
      loadData();
    };
    return () => es.close();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [workspace.id]);

  const handleProfileChange = (pid: string) => {
    setProfileId(pid);
    const p = profiles.find((x) => x.id === pid);
    if (p) {
      const cs = p.clip_settings || {};
      if (cs.aspect_ratio) setAspectRatio(String(cs.aspect_ratio));
      if (cs.layout_mode) setLayoutMode(String(cs.layout_mode));
      if (cs.caption_style) setCaptionStyle(String(cs.caption_style));
      if (cs.analysis_mode) setAnalysisMode(String(cs.analysis_mode));
      if (p.language) setLanguage(p.language);
    }
  };

  const handleFileUpload = async (file: File) => {
    setErr("");
    setNotice("");
    setUploadPct(0);
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("title", file.name.replace(/\.[^.]+$/, ""));
      fd.append("profile_id", profileId);
      fd.append("aspect_ratio", aspectRatio);
      fd.append("layout_mode", layoutMode);
      fd.append("caption_style", captionStyle);
      fd.append("language", language);
      fd.append("analysis_mode", analysisMode);
      fd.append("custom_prompt", customPrompt);
      fd.append("clean_feed", String(cleanFeed));
      await uploadWithProgress(workspace.id, fd, setUploadPct);
      setNotice("Video uploaded and queued for AI clipping!");
      await loadData();
    } catch (ex: unknown) {
      setErr(ex instanceof Error ? ex.message : "Upload failed");
    } finally {
      setUploadPct(null);
    }
  };

  const submitUrlJob = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!urlInput.trim()) return;
    setErr("");
    setNotice("");
    try {
      await api(`/workspaces/${workspace.id}/jobs`, {
        method: "POST",
        body: JSON.stringify({
          url: urlInput,
          title: urlTitle,
          profile_id: profileId || null,
          aspect_ratio: aspectRatio,
          layout_mode: layoutMode,
          caption_style: captionStyle,
          language,
          analysis_mode: analysisMode,
          custom_prompt: customPrompt,
          clean_feed: cleanFeed,
        }),
      });
      setUrlInput("");
      setUrlTitle("");
      setNotice("URL job queued!");
      await loadData();
    } catch (ex: unknown) {
      setErr(ex instanceof Error ? ex.message : "Failed to queue URL");
    }
  };

  const addLiveStream = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!liveUrl.trim()) return;
    setErr("");
    try {
      await api(`/workspaces/${workspace.id}/sources/live`, {
        method: "POST",
        body: JSON.stringify({ url: liveUrl, name: liveName, profile_id: profileId || null }),
      });
      setLiveUrl("");
      setLiveName("");
      await loadData();
    } catch (ex: unknown) {
      setErr(ex instanceof Error ? ex.message : "Failed to add livestream");
    }
  };

  const liveSources = sources.filter((s) => s.kind === "live");

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-2xl font-bold text-white">Ingest &amp; Live Streams</h1>
        <p className="text-sm text-slate-400">
          Upload raw files, import VOD URLs with custom AI prompts, or monitor livestreams automatically.
        </p>
      </div>

      {err && <div className="rounded-xl border border-red-500/40 bg-red-500/10 px-4 py-2.5 text-sm text-red-300">{err}</div>}
      {notice && (
        <div className="flex items-center justify-between rounded-xl border border-emerald-500/40 bg-emerald-500/10 px-4 py-2.5 text-sm text-emerald-300">
          <span>{notice}</span>
          <Link href="/app" className="font-semibold underline">
            View Clips →
          </Link>
        </div>
      )}

      {/* Universal Job Options Bar */}
      <div className="glass-card rounded-2xl p-5">
        <div className="flex items-center gap-2 font-display text-sm font-bold text-white">
          <Sparkles className="h-4 w-4 text-[#ff3d7f]" /> Output &amp; AI Profile Configuration
        </div>
        <div className="mt-4 grid gap-3 sm:grid-cols-3 lg:grid-cols-6 text-xs">
          <div>
            <label className="text-slate-400">Content Profile</label>
            <select
              value={profileId}
              onChange={(e) => handleProfileChange(e.target.value)}
              className="mt-1 w-full rounded-xl border border-white/10 bg-black/50 px-2.5 py-2 text-white"
            >
              {profiles.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="text-slate-400">Aspect Ratio</label>
            <select
              value={aspectRatio}
              onChange={(e) => setAspectRatio(e.target.value)}
              className="mt-1 w-full rounded-xl border border-white/10 bg-black/50 px-2.5 py-2 text-white"
            >
              <option value="9:16">9:16 Vertical</option>
              <option value="1:1">1:1 Square</option>
              <option value="4:5">4:5 Feed</option>
              <option value="16:9">16:9 Landscape</option>
            </select>
          </div>
          <div>
            <label className="text-slate-400">Layout Mode</label>
            <select
              value={layoutMode}
              onChange={(e) => setLayoutMode(e.target.value)}
              className="mt-1 w-full rounded-xl border border-white/10 bg-black/50 px-2.5 py-2 text-white"
            >
              <option value="blur_fill">Blur Fill</option>
              <option value="gaming_facecam">Gaming Facecam</option>
              <option value="podcast_split">2-Speaker Split</option>
              <option value="talking_head">Talking Head</option>
              <option value="screen_pip">Screen + PiP</option>
              <option value="landscape">Landscape Fit</option>
            </select>
          </div>
          <div>
            <label className="text-slate-400">Caption Style</label>
            <select
              value={captionStyle}
              onChange={(e) => setCaptionStyle(e.target.value)}
              className="mt-1 w-full rounded-xl border border-white/10 bg-black/50 px-2.5 py-2 text-white"
            >
              <option value="bold_yellow">Bold Yellow</option>
              <option value="neon_pop">Neon Pop</option>
              <option value="minimal_clean">Minimal Clean</option>
              <option value="podcast_box">Podcast Box</option>
              <option value="karaoke_glow">Karaoke Glow</option>
            </select>
          </div>
          <div>
            <label className="text-slate-400">Language</label>
            <select
              value={language}
              onChange={(e) => setLanguage(e.target.value)}
              className="mt-1 w-full rounded-xl border border-white/10 bg-black/50 px-2.5 py-2 text-white"
            >
              <option value="en">English</option>
              <option value="auto">Auto-Detect (99+)</option>
              <option value="es">Spanish</option>
              <option value="fr">French</option>
              <option value="de">German</option>
              <option value="hi">Hindi</option>
              <option value="ja">Japanese</option>
            </select>
          </div>
          <div>
            <label className="text-slate-400">AI Detection Mode</label>
            <select
              value={analysisMode}
              onChange={(e) => setAnalysisMode(e.target.value)}
              className="mt-1 w-full rounded-xl border border-white/10 bg-black/50 px-2.5 py-2 text-white"
            >
              <option value="hybrid">Hybrid (Signal + AI)</option>
              <option value="semantic">Semantic Topic AI</option>
              <option value="signal">Acoustic Peaks</option>
            </select>
          </div>
        </div>

        <div className="mt-3 grid gap-3 sm:grid-cols-12">
          <input
            value={customPrompt}
            onChange={(e) => setCustomPrompt(e.target.value)}
            placeholder="Optional custom AI clip prompt (e.g. 'Extract every moment discussing pricing or product roadmap')"
            className="rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-xs text-white sm:col-span-9"
          />
          <label className="flex items-center gap-2 text-xs text-slate-300 sm:col-span-3">
            <input type="checkbox" checked={cleanFeed} onChange={(e) => setCleanFeed(e.target.checked)} />
            Also export Clean MP4 (no captions)
          </label>
        </div>
      </div>

      {/* Upload + URL Import */}
      <div className="grid gap-6 lg:grid-cols-2">
        {/* Drag-and-drop direct upload */}
        <label className="glass-card flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed border-white/15 p-8 text-center transition hover:border-[#ff3d7f]/60">
          <input
            type="file"
            accept="video/*,audio/*"
            className="hidden"
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) handleFileUpload(f);
            }}
          />
          <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-[#ff3d7f]/15 text-[#ff5c93]">
            <UploadCloud className="h-6 w-6" />
          </div>
          <div className="mt-3 font-display text-base font-bold text-white">Direct Video / Audio Upload</div>
          <p className="mt-1 text-xs text-slate-400">
            Click to choose MP4, MOV, MKV, or WAV/MP3 (podcasts, tutorials, recordings, raw footage).
          </p>
          {uploadPct !== null && (
            <div className="mt-4 w-full max-w-xs">
              <div className="h-2 overflow-hidden rounded-full bg-white/10">
                <div className="h-full bg-[#ff3d7f]" style={{ width: `${uploadPct}%` }} />
              </div>
              <div className="mt-1 font-mono text-xs text-cyan-300">Uploading {uploadPct}%</div>
            </div>
          )}
        </label>

        {/* VOD URL Form */}
        <form onSubmit={submitUrlJob} className="glass-card flex flex-col justify-between rounded-2xl p-6">
          <div>
            <div className="flex items-center gap-2 font-display text-base font-bold text-white">
              <Link2 className="h-4 w-4 text-cyan-300" /> Import from VOD URL
            </div>
            <p className="mt-1 text-xs text-slate-400">YouTube, Twitch VODs, or Kick links (SSRF-shielded ingestion).</p>
            <div className="mt-4 space-y-3">
              <input
                value={urlInput}
                onChange={(e) => setUrlInput(e.target.value)}
                placeholder="https://www.youtube.com/watch?v=..."
                className="w-full rounded-xl border border-white/10 bg-black/50 px-3.5 py-2.5 text-sm text-white"
              />
              <input
                value={urlTitle}
                onChange={(e) => setUrlTitle(e.target.value)}
                placeholder="Custom title (optional)"
                className="w-full rounded-xl border border-white/10 bg-black/50 px-3.5 py-2 text-xs text-white"
              />
            </div>
          </div>
          <button
            type="submit"
            className="mt-4 w-full rounded-xl bg-cyan-400 py-2.5 text-sm font-bold text-black hover:bg-cyan-300"
          >
            Start AI Clipping Job
          </button>
        </form>
      </div>

      {/* Live Streams + Active Job Queue */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="glass-card rounded-2xl p-6">
          <div className="flex items-center gap-2 font-display text-base font-bold text-white">
            <Radio className="h-4 w-4 text-[#ff3d7f]" /> Live Stream Watchlist
          </div>
          <form onSubmit={addLiveStream} className="mt-4 flex flex-wrap gap-2">
            <input
              value={liveUrl}
              onChange={(e) => setLiveUrl(e.target.value)}
              placeholder="https://twitch.tv/channel"
              className="min-w-[180px] flex-1 rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-xs text-white"
            />
            <input
              value={liveName}
              onChange={(e) => setLiveName(e.target.value)}
              placeholder="Label"
              className="w-28 rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-xs text-white"
            />
            <button type="submit" className="rounded-xl bg-[#ff3d7f] px-4 py-2 text-xs font-semibold text-white">
              Watch
            </button>
          </form>
          <div className="mt-4 space-y-2">
            {liveSources.length === 0 ? (
              <p className="text-xs text-slate-400">No live channels added yet.</p>
            ) : (
              liveSources.map((s) => (
                <div key={s.id} className="flex items-center justify-between rounded-xl border border-white/10 bg-black/40 px-3 py-2 text-xs">
                  <div>
                    <div className="font-semibold text-white">{s.title}</div>
                    <div className="text-[11px] text-slate-400">{s.status}</div>
                  </div>
                  <button
                    onClick={async () => {
                      await api(`/workspaces/${workspace.id}/sources/${s.id}`, { method: "DELETE" });
                      loadData();
                    }}
                    className="text-red-400 hover:text-red-300"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              ))
            )}
          </div>
        </div>

        {/* Live Job Queue */}
        <div className="glass-card rounded-2xl p-6">
          <div className="flex items-center gap-2 font-display text-base font-bold text-white">
            <FileVideo className="h-4 w-4 text-emerald-400" /> Processing Queue ({jobs.length})
          </div>
          <div className="mt-4 max-h-72 space-y-2.5 overflow-y-auto">
            {jobs.length === 0 ? (
              <p className="text-xs text-slate-400">No jobs yet.</p>
            ) : (
              jobs.map((j) => (
                <div key={j.id} className="rounded-xl border border-white/10 bg-black/40 p-3 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="truncate font-semibold text-white">{j.target}</span>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${
                        j.status === "done"
                          ? "bg-emerald-500/20 text-emerald-300"
                          : j.status === "error"
                            ? "bg-red-500/20 text-red-300"
                            : "bg-amber-500/20 text-amber-300"
                      }`}
                    >
                      {j.status} · {j.progress_pct}%
                    </span>
                  </div>
                  <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-white/10">
                    <div className="h-full bg-cyan-400 transition-all" style={{ width: `${j.progress_pct}%` }} />
                  </div>
                  <div className="mt-1.5 text-[11px] text-slate-400">{j.error_message || j.log.slice(-1)[0] || j.stage}</div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

export default function SourcesPage() {
  return <AppShell>{({ workspace }) => <SourcesInner workspace={workspace} />}</AppShell>;
}
