"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  CheckCircle2,
  Copy,
  Download,
  ExternalLink,
  MessageSquare,
  RefreshCw,
  Search,
  Send,
  Share2,
  Sparkles,
  Star,
  Trash2,
  UploadCloud,
  Wand2,
  X,
} from "lucide-react";
import AppShell from "@/components/AppShell";
import { api, ClipItem, ContentProfile, WorkspaceSummary } from "@/lib/api";

interface SocialAccount {
  id: string;
  platform: string;
  account_name: string;
  account_handle: string;
  status: string;
}

interface CommentItem {
  id: string;
  author_name: string;
  timestamp_sec: number | null;
  body: string;
  created_at: string;
}

function ClipsStudioInner({ workspace }: { workspace: WorkspaceSummary }) {
  const [clips, setClips] = useState<ClipItem[]>([]);
  const [profiles, setProfiles] = useState<ContentProfile[]>([]);
  const [accounts, setAccounts] = useState<SocialAccount[]>([]);
  const [filterStatus, setFilterStatus] = useState("");
  const [filterStar, setFilterStar] = useState(false);
  const [filterProfile, setFilterProfile] = useState("");
  const [sortBy, setSortBy] = useState("newest");
  const [search, setSearch] = useState("");
  const [selected, setSelected] = useState<ClipItem | null>(null);
  const [comments, setComments] = useState<CommentItem[]>([]);

  // Editor state
  const [title, setTitle] = useState("");
  const [desc, setDesc] = useState("");
  const [tagsText, setTagsText] = useState("");
  const [thumbPrompt, setThumbPrompt] = useState("");
  const [trimStart, setTrimStart] = useState(0);
  const [trimEnd, setTrimEnd] = useState(30);
  const [aspect, setAspect] = useState("9:16");
  const [layoutMode, setLayoutMode] = useState("blur_fill");
  const [captionStyle, setCaptionStyle] = useState("bold_yellow");
  const [transcriptEdit, setTranscriptEdit] = useState("");
  const [safeZone, setSafeZone] = useState(false);
  const [pubAccountId, setPubAccountId] = useState("");
  const [pubPrivacy, setPubPrivacy] = useState("private");
  const [pubSchedule, setPubSchedule] = useState("");
  const [commentText, setCommentText] = useState("");
  const [busyMsg, setBusyMsg] = useState("");

  const loadAll = async () => {
    const params = new URLSearchParams({ sort: sortBy });
    if (filterStatus) params.set("status", filterStatus);
    if (filterStar) params.set("starred", "true");
    if (filterProfile) params.set("profile_id", filterProfile);
    if (search.trim()) params.set("q", search.trim());

    const [cl, pr, ac] = await Promise.all([
      api<ClipItem[]>(`/workspaces/${workspace.id}/clips?${params.toString()}`),
      api<ContentProfile[]>(`/workspaces/${workspace.id}/profiles`),
      api<SocialAccount[]>(`/workspaces/${workspace.id}/social/accounts`),
    ]);
    setClips(cl);
    setProfiles(pr);
    setAccounts(ac);
    if (ac[0] && !pubAccountId) setPubAccountId(ac[0].id);
  };

  useEffect(() => {
    loadAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [workspace.id, filterStatus, filterStar, filterProfile, sortBy, search]);

  const openClip = async (c: ClipItem) => {
    setSelected(c);
    setTitle(c.title);
    setDesc(c.description);
    setTagsText((c.tags || []).join(", "));
    setThumbPrompt(c.thumb_prompt || "");
    setTrimStart(c.start_sec);
    setTrimEnd(c.end_sec);
    setAspect(c.aspect_ratio || "9:16");
    setLayoutMode(c.layout_mode || "blur_fill");
    setCaptionStyle(c.caption_style || "bold_yellow");
    setTranscriptEdit(c.transcript || "");
    const cmts = await api<CommentItem[]>(`/workspaces/${workspace.id}/clips/${c.id}/comments`);
    setComments(cmts);
  };

  const refreshSelected = async (cid: string) => {
    const updated = await api<ClipItem>(`/workspaces/${workspace.id}/clips/${cid}`);
    setSelected(updated);
    setTitle(updated.title);
    setDesc(updated.description);
    setTagsText((updated.tags || []).join(", "));
    setThumbPrompt(updated.thumb_prompt || "");
    await loadAll();
  };

  const saveMeta = async () => {
    if (!selected) return;
    setBusyMsg("Saving metadata…");
    await api(`/workspaces/${workspace.id}/clips/${selected.id}`, {
      method: "PATCH",
      body: JSON.stringify({
        title,
        description: desc,
        tags: tagsText.split(",").map((s) => s.trim()).filter(Boolean),
        thumb_prompt: thumbPrompt,
      }),
    });
    await refreshSelected(selected.id);
    setBusyMsg("");
  };

  const rerenderClip = async () => {
    if (!selected) return;
    setBusyMsg("Re-rendering video & captions with ffmpeg…");
    try {
      const segs = transcriptEdit.trim()
        ? [{ start: 0.2, end: Math.max(1, trimEnd - trimStart - 0.2), text: transcriptEdit.trim(), words: [] }]
        : selected.segments;
      await api(`/workspaces/${workspace.id}/clips/${selected.id}/rerender`, {
        method: "POST",
        body: JSON.stringify({
          start_sec: trimStart,
          end_sec: trimEnd,
          aspect_ratio: aspect,
          layout_mode: layoutMode,
          caption_style: captionStyle,
          segments: segs,
          captions: true,
        }),
      });
      await refreshSelected(selected.id);
    } finally {
      setBusyMsg("");
    }
  };

  const runGenerate = async () => {
    if (!selected) return;
    setBusyMsg("Generating SEO, A/B hooks, verdict & thumbnail…");
    try {
      await saveMeta();
      await api(`/workspaces/${workspace.id}/clips/${selected.id}/generate`, { method: "POST" });
      await refreshSelected(selected.id);
    } finally {
      setBusyMsg("");
    }
  };

  const runThumb = async () => {
    if (!selected) return;
    setBusyMsg("Generating thumbnail…");
    try {
      await api(`/workspaces/${workspace.id}/clips/${selected.id}/thumbnail`, {
        method: "POST",
        body: JSON.stringify({ prompt: thumbPrompt || null }),
      });
      await refreshSelected(selected.id);
    } finally {
      setBusyMsg("");
    }
  };

  const toggleStar = async (c: ClipItem, e?: React.MouseEvent) => {
    e?.stopPropagation();
    await api(`/workspaces/${workspace.id}/clips/${c.id}/star?value=${!c.starred}`, { method: "POST" });
    await loadAll();
    if (selected?.id === c.id) await refreshSelected(c.id);
  };

  const toggleApprove = async () => {
    if (!selected) return;
    await api(`/workspaces/${workspace.id}/clips/${selected.id}/approve?value=${!selected.approved}`, { method: "POST" });
    await refreshSelected(selected.id);
  };

  const copyShareLink = async () => {
    if (!selected) return;
    const res = await api<{ share_token: string }>(`/workspaces/${workspace.id}/clips/${selected.id}/share`, {
      method: "POST",
    });
    const url = `${window.location.origin}/review/${res.share_token}`;
    await navigator.clipboard.writeText(url);
    setBusyMsg(`Copied client review link!`);
    setTimeout(() => setBusyMsg(""), 2500);
  };

  const publishNow = async () => {
    if (!selected || !pubAccountId) return;
    setBusyMsg("Submitting publish job…");
    try {
      await saveMeta();
      await api(`/workspaces/${workspace.id}/clips/${selected.id}/publish`, {
        method: "POST",
        body: JSON.stringify({
          social_account_id: pubAccountId,
          privacy: pubPrivacy,
          scheduled_at: pubSchedule ? new Date(pubSchedule).toISOString() : null,
        }),
      });
      await refreshSelected(selected.id);
    } finally {
      setBusyMsg("");
    }
  };

  const sendComment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected || !commentText.trim()) return;
    await api(`/workspaces/${workspace.id}/clips/${selected.id}/comments`, {
      method: "POST",
      body: JSON.stringify({ body: commentText }),
    });
    setCommentText("");
    setComments(await api<CommentItem[]>(`/workspaces/${workspace.id}/clips/${selected.id}/comments`));
  };

  const deleteClip = async () => {
    if (!selected || !confirm("Delete this clip permanently?")) return;
    await api(`/workspaces/${workspace.id}/clips/${selected.id}`, { method: "DELETE" });
    setSelected(null);
    await loadAll();
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold text-white">Clips Studio</h1>
          <p className="text-sm text-slate-400">
            Review, trim, restyle captions, generate A/B hooks, collaborate with clients, and publish.
          </p>
        </div>
        <Link
          href="/app/sources"
          className="glow-coral inline-flex items-center gap-2 rounded-xl bg-[#ff3d7f] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#ff5690]"
        >
          <UploadCloud className="h-4 w-4" /> New Video / Stream
        </Link>
      </div>

      {/* Filters */}
      <div className="glass-card flex flex-wrap items-center gap-3 rounded-2xl p-4">
        <div className="relative min-w-[200px] flex-1">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search titles or spoken transcript…"
            className="w-full rounded-xl border border-white/10 bg-black/40 py-2 pl-9 pr-3 text-sm text-white outline-none focus:border-[#ff3d7f]"
          />
        </div>
        <button
          onClick={() => setFilterStar(!filterStar)}
          className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-semibold ${
            filterStar ? "border-amber-400 bg-amber-400/15 text-amber-300" : "border-white/10 text-slate-300"
          }`}
        >
          <Star className="h-3.5 w-3.5" /> Starred
        </button>
        <select
          value={filterStatus}
          onChange={(e) => setFilterStatus(e.target.value)}
          className="rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-xs text-white"
        >
          <option value="">All statuses</option>
          <option value="new">New</option>
          <option value="in_review">In Review</option>
          <option value="approved">Approved</option>
          <option value="scheduled">Scheduled</option>
          <option value="posted">Posted</option>
        </select>
        <select
          value={filterProfile}
          onChange={(e) => setFilterProfile(e.target.value)}
          className="rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-xs text-white"
        >
          <option value="">All Content Profiles</option>
          {profiles.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name}
            </option>
          ))}
        </select>
        <select
          value={sortBy}
          onChange={(e) => setSortBy(e.target.value)}
          className="rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-xs text-white"
        >
          <option value="newest">Sort: Newest</option>
          <option value="score">Sort: Signal Score</option>
          <option value="hype">Sort: AI Hype Score</option>
          <option value="starred">Sort: Starred First</option>
        </select>
      </div>

      {/* Clips Grid */}
      {clips.length === 0 ? (
        <div className="glass-card rounded-3xl p-12 text-center">
          <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-[#ff3d7f]/15 text-[#ff5c93]">
            <UploadCloud className="h-7 w-7" />
          </div>
          <h2 className="mt-4 font-display text-xl font-bold text-white">No clips yet in this workspace</h2>
          <p className="mx-auto mt-2 max-w-md text-sm text-slate-400">
            Upload a video, paste a VOD link, or watch a livestream in Ingest &amp; Live to generate your first batch of multi-format clips.
          </p>
          <Link
            href="/app/sources"
            className="mt-6 inline-flex items-center gap-2 rounded-xl bg-[#ff3d7f] px-5 py-2.5 text-sm font-semibold text-white"
          >
            Go to Ingest &amp; Live
          </Link>
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-5">
          {clips.map((c) => {
            const img = c.thumbnail_url || c.preview_url;
            return (
              <div
                key={c.id}
                onClick={() => openClip(c)}
                className="glass-card group cursor-pointer overflow-hidden rounded-2xl transition hover:-translate-y-0.5 hover:border-[#ff3d7f]/50"
              >
                <div
                  className="relative aspect-[9/14] bg-black bg-cover bg-center"
                  style={img ? { backgroundImage: `url('${img}')` } : undefined}
                >
                  <div className="absolute inset-0 bg-gradient-to-t from-black/80 via-transparent to-black/40" />
                  <div className="absolute left-2.5 top-2.5 flex items-center gap-1.5">
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${
                        c.status === "posted"
                          ? "bg-emerald-500 text-black"
                          : c.approved
                            ? "bg-cyan-400 text-black"
                            : "bg-black/70 text-white"
                      }`}
                    >
                      {c.status}
                    </span>
                    <span className="rounded-full bg-black/70 px-2 py-0.5 font-mono text-[10px] text-slate-200">
                      {c.aspect_ratio}
                    </span>
                  </div>
                  <button
                    onClick={(e) => toggleStar(c, e)}
                    className={`absolute right-2.5 top-2.5 rounded-full p-1.5 backdrop-blur ${
                      c.starred ? "bg-amber-400 text-black" : "bg-black/60 text-white hover:bg-black"
                    }`}
                  >
                    <Star className="h-3.5 w-3.5" />
                  </button>
                  <div className="absolute bottom-2.5 left-2.5 right-2.5 flex items-center justify-between text-[11px] font-mono text-slate-200">
                    <span>{c.duration_sec}s</span>
                    <span>Score {c.score}</span>
                  </div>
                </div>
                <div className="p-3">
                  <div className="line-clamp-2 text-xs font-semibold text-white">{c.title}</div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Interactive Clip Studio Editor Modal */}
      {selected && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 p-3 backdrop-blur-sm sm:p-6">
          <div className="glass-card relative grid max-h-[94vh] w-full max-w-6xl overflow-y-auto rounded-3xl lg:grid-cols-12">
            <button
              onClick={() => setSelected(null)}
              className="absolute right-4 top-4 z-10 rounded-xl border border-white/10 bg-black/60 p-2 text-slate-300 hover:text-white"
            >
              <X className="h-4 w-4" />
            </button>

            {/* Left Video + Timeline/Layout Controls */}
            <div className="border-b border-white/10 p-6 lg:col-span-5 lg:border-b-0 lg:border-r">
              <div className="relative overflow-hidden rounded-2xl bg-black">
                <video controls src={selected.video_url} className="max-h-[420px] w-full" />
                {safeZone && (
                  <div className="pointer-events-none absolute inset-0 border-2 border-dashed border-cyan-400/70">
                    <div className="absolute bottom-14 right-3 flex flex-col gap-2 text-[10px] font-mono text-cyan-300">
                      <span className="rounded bg-black/70 px-1.5 py-0.5">UI SAFE ZONE</span>
                    </div>
                  </div>
                )}
              </div>

              <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-400">
                <label className="inline-flex cursor-pointer items-center gap-1.5">
                  <input type="checkbox" checked={safeZone} onChange={(e) => setSafeZone(e.target.checked)} />
                  Show Shorts/Reels UI Safe Zone
                </label>
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={async () => {
                      const txt = await api<string>(`/workspaces/${workspace.id}/clips/${selected.id}/export/srt`);
                      const blob = new Blob([txt], { type: "text/plain" });
                      const u = URL.createObjectURL(blob);
                      const a = document.createElement("a");
                      a.href = u;
                      a.download = `${selected.id}.srt`;
                      a.click();
                      URL.revokeObjectURL(u);
                    }}
                    className="inline-flex items-center gap-1 rounded-lg border border-white/10 px-2 py-1 text-slate-300 hover:text-white"
                  >
                    <Download className="h-3 w-3" /> SRT
                  </button>
                  <button
                    type="button"
                    onClick={async () => {
                      const txt = await api<string>(`/workspaces/${workspace.id}/clips/${selected.id}/export/vtt`);
                      const blob = new Blob([txt], { type: "text/vtt" });
                      const u = URL.createObjectURL(blob);
                      const a = document.createElement("a");
                      a.href = u;
                      a.download = `${selected.id}.vtt`;
                      a.click();
                      URL.revokeObjectURL(u);
                    }}
                    className="inline-flex items-center gap-1 rounded-lg border border-white/10 px-2 py-1 text-slate-300 hover:text-white"
                  >
                    <Download className="h-3 w-3" /> VTT
                  </button>
                </div>
              </div>

              {/* Studio Re-Render Panel */}
              <div className="mt-5 space-y-3 rounded-2xl border border-white/10 bg-black/40 p-4">
                <div className="flex items-center justify-between">
                  <span className="font-display text-sm font-bold text-white">Studio Trim, Layout &amp; Captions</span>
                  <span className="font-mono text-[11px] text-cyan-300">{selected.duration_sec}s</span>
                </div>
                <div className="grid grid-cols-2 gap-2.5 text-xs">
                  <div>
                    <label className="text-slate-400">Start (sec)</label>
                    <input
                      type="number"
                      step="0.5"
                      value={trimStart}
                      onChange={(e) => setTrimStart(Number(e.target.value))}
                      className="mt-1 w-full rounded-lg border border-white/10 bg-black/60 px-2.5 py-1.5 text-white"
                    />
                  </div>
                  <div>
                    <label className="text-slate-400">End (sec)</label>
                    <input
                      type="number"
                      step="0.5"
                      value={trimEnd}
                      onChange={(e) => setTrimEnd(Number(e.target.value))}
                      className="mt-1 w-full rounded-lg border border-white/10 bg-black/60 px-2.5 py-1.5 text-white"
                    />
                  </div>
                </div>

                <div className="grid grid-cols-3 gap-2 text-xs">
                  <div>
                    <label className="text-slate-400">Aspect</label>
                    <select
                      value={aspect}
                      onChange={(e) => setAspect(e.target.value)}
                      className="mt-1 w-full rounded-lg border border-white/10 bg-black/60 px-2 py-1.5 text-white"
                    >
                      <option value="9:16">9:16</option>
                      <option value="1:1">1:1</option>
                      <option value="4:5">4:5</option>
                      <option value="16:9">16:9</option>
                    </select>
                  </div>
                  <div>
                    <label className="text-slate-400">Layout</label>
                    <select
                      value={layoutMode}
                      onChange={(e) => setLayoutMode(e.target.value)}
                      className="mt-1 w-full rounded-lg border border-white/10 bg-black/60 px-2 py-1.5 text-white"
                    >
                      <option value="blur_fill">Blur Fill</option>
                      <option value="gaming_facecam">Gaming Facecam</option>
                      <option value="podcast_split">Podcast Split</option>
                      <option value="talking_head">Talking Head</option>
                      <option value="screen_pip">Screen + PiP</option>
                      <option value="landscape">Landscape</option>
                    </select>
                  </div>
                  <div>
                    <label className="text-slate-400">Captions</label>
                    <select
                      value={captionStyle}
                      onChange={(e) => setCaptionStyle(e.target.value)}
                      className="mt-1 w-full rounded-lg border border-white/10 bg-black/60 px-2 py-1.5 text-white"
                    >
                      <option value="bold_yellow">Bold Yellow</option>
                      <option value="neon_pop">Neon Pop</option>
                      <option value="minimal_clean">Minimal Clean</option>
                      <option value="podcast_box">Podcast Box</option>
                      <option value="karaoke_glow">Karaoke Glow</option>
                    </select>
                  </div>
                </div>

                <div className="text-xs">
                  <label className="text-slate-400">Editable Transcript / Captions</label>
                  <textarea
                    rows={2}
                    value={transcriptEdit}
                    onChange={(e) => setTranscriptEdit(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-white/10 bg-black/60 px-2.5 py-1.5 text-xs text-white"
                  />
                </div>

                <button
                  onClick={rerenderClip}
                  disabled={!!busyMsg}
                  className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-cyan-400 py-2 text-xs font-bold text-black hover:bg-cyan-300 disabled:opacity-50"
                >
                  <RefreshCw className="h-3.5 w-3.5" /> Apply &amp; Re-Render Clip
                </button>
              </div>
            </div>

            {/* Right Metadata, AI Hooks, Comments & Publish */}
            <div className="space-y-5 p-6 lg:col-span-7">
              {busyMsg && (
                <div className="rounded-xl border border-cyan-400/30 bg-cyan-400/10 px-4 py-2 text-xs font-semibold text-cyan-300">
                  {busyMsg}
                </div>
              )}

              <div className="flex flex-wrap items-center gap-2 pr-8">
                <button
                  onClick={runGenerate}
                  disabled={!!busyMsg}
                  className="glow-coral inline-flex items-center gap-1.5 rounded-xl bg-[#ff3d7f] px-4 py-2 text-xs font-semibold text-white hover:bg-[#ff5690]"
                >
                  <Sparkles className="h-3.5 w-3.5" /> Generate AI SEO, Hooks &amp; Thumbnail
                </button>
                <button
                  onClick={toggleApprove}
                  className={`inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-semibold ${
                    selected.approved ? "bg-emerald-500 text-black" : "border border-white/15 bg-white/5 text-white"
                  }`}
                >
                  <CheckCircle2 className="h-3.5 w-3.5" /> {selected.approved ? "Approved ✓" : "Approve"}
                </button>
                <button
                  onClick={copyShareLink}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-white/15 bg-white/5 px-3 py-2 text-xs font-semibold text-white hover:bg-white/10"
                >
                  <Share2 className="h-3.5 w-3.5" /> Client Link <Copy className="h-3 w-3 text-slate-400" />
                </button>
                <button
                  onClick={deleteClip}
                  className="inline-flex items-center gap-1 rounded-xl border border-red-500/30 px-3 py-2 text-xs font-semibold text-red-400 hover:bg-red-500/10"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>

              {/* A/B Hooks */}
              {selected.hooks?.length > 0 && (
                <div>
                  <div className="text-xs font-semibold text-slate-300">AI A/B Hook Variants (click to apply)</div>
                  <div className="mt-2 grid gap-2 sm:grid-cols-3">
                    {selected.hooks.map((hk, idx) => (
                      <button
                        key={idx}
                        onClick={() => setTitle(hk.title)}
                        className="rounded-xl border border-white/10 bg-black/40 p-2.5 text-left transition hover:border-[#ff3d7f]/50"
                      >
                        <div className="font-mono text-[10px] uppercase text-[#ff79a6]">{hk.angle}</div>
                        <div className="mt-1 line-clamp-2 text-xs font-medium text-white">{hk.title}</div>
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {/* Title, Description, Tags */}
              <div className="space-y-3 text-xs">
                <div>
                  <label className="text-slate-400">Title ({title.length}/200)</label>
                  <input
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-sm text-white"
                  />
                </div>
                <div>
                  <label className="text-slate-400">Description</label>
                  <textarea
                    rows={3}
                    value={desc}
                    onChange={(e) => setDesc(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-xs text-white"
                  />
                </div>
                <div className="grid gap-3 sm:grid-cols-2">
                  <div>
                    <label className="text-slate-400">Tags (comma separated)</label>
                    <input
                      value={tagsText}
                      onChange={(e) => setTagsText(e.target.value)}
                      className="mt-1 w-full rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-xs text-white"
                    />
                  </div>
                  <div className="flex items-end">
                    <button
                      onClick={saveMeta}
                      className="w-full rounded-xl border border-white/15 bg-white/10 py-2 text-xs font-semibold text-white hover:bg-white/20"
                    >
                      Save Metadata Changes
                    </button>
                  </div>
                </div>
              </div>

              {/* Thumbnail + Brief */}
              <div className="grid items-start gap-4 rounded-2xl border border-white/10 bg-black/40 p-4 sm:grid-cols-12">
                <div className="sm:col-span-4">
                  {selected.thumbnail_url ? (
                    <img src={selected.thumbnail_url} alt="Thumbnail" className="w-full rounded-xl border border-white/10" />
                  ) : (
                    <div className="flex aspect-[9/14] items-center justify-center rounded-xl border border-dashed border-white/15 text-xs text-slate-500">
                      No thumbnail yet
                    </div>
                  )}
                </div>
                <div className="space-y-2 text-xs sm:col-span-8">
                  <label className="text-slate-400">Thumbnail Art-Director Brief</label>
                  <textarea
                    rows={3}
                    value={thumbPrompt}
                    onChange={(e) => setThumbPrompt(e.target.value)}
                    placeholder="Leave blank for automatic AI brief, or write custom visual direction…"
                    className="w-full rounded-xl border border-white/10 bg-black/50 p-2.5 text-xs text-white"
                  />
                  <button
                    onClick={runThumb}
                    disabled={!!busyMsg}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-white/15 bg-white/5 px-3 py-2 text-xs font-semibold text-white hover:bg-white/10"
                  >
                    <Wand2 className="h-3.5 w-3.5 text-cyan-300" /> Re-make Thumbnail
                  </button>
                </div>
              </div>

              {/* Multi-Platform Publish & Schedule */}
              <div className="rounded-2xl border border-white/10 bg-black/40 p-4">
                <div className="flex items-center justify-between">
                  <span className="font-display text-sm font-bold text-white">Publish &amp; Schedule</span>
                  <Link href="/app/settings" className="text-xs text-cyan-300 hover:underline">
                    Connect channels
                  </Link>
                </div>
                {accounts.length === 0 ? (
                  <p className="mt-2 text-xs text-slate-400">
                    No social channels connected yet. Connect YouTube, TikTok, Instagram, LinkedIn, or X in Team &amp; Settings.
                  </p>
                ) : (
                  <div className="mt-3 grid gap-2 sm:grid-cols-4">
                    <select
                      value={pubAccountId}
                      onChange={(e) => setPubAccountId(e.target.value)}
                      className="rounded-xl border border-white/10 bg-black/60 px-2.5 py-2 text-xs text-white"
                    >
                      {accounts.map((a) => (
                        <option key={a.id} value={a.id}>
                          {a.platform.toUpperCase()} · {a.account_name}
                        </option>
                      ))}
                    </select>
                    <select
                      value={pubPrivacy}
                      onChange={(e) => setPubPrivacy(e.target.value)}
                      className="rounded-xl border border-white/10 bg-black/60 px-2.5 py-2 text-xs text-white"
                    >
                      <option value="private">Private</option>
                      <option value="unlisted">Unlisted</option>
                      <option value="public">Public</option>
                    </select>
                    <input
                      type="datetime-local"
                      value={pubSchedule}
                      onChange={(e) => setPubSchedule(e.target.value)}
                      className="rounded-xl border border-white/10 bg-black/60 px-2.5 py-2 text-xs text-white"
                    />
                    <button
                      onClick={publishNow}
                      disabled={!!busyMsg}
                      className="rounded-xl bg-emerald-500 px-3 py-2 text-xs font-bold text-black hover:bg-emerald-400"
                    >
                      {pubSchedule ? "Schedule Post" : "Publish Now"}
                    </button>
                  </div>
                )}

                {selected.posts?.length > 0 && (
                  <div className="mt-3 space-y-1.5 text-xs">
                    {selected.posts.map((p) => (
                      <div key={p.id} className="flex items-center justify-between rounded-lg bg-white/5 px-3 py-1.5">
                        <span>
                          {p.platform.toUpperCase()} · <b className="text-white">{p.status}</b>
                        </span>
                        {p.external_url && (
                          <a href={p.external_url} target="_blank" className="inline-flex items-center gap-1 text-cyan-300">
                            View <ExternalLink className="h-3 w-3" />
                          </a>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Team Comments */}
              <div className="rounded-2xl border border-white/10 bg-black/40 p-4">
                <div className="flex items-center gap-2 text-xs font-bold text-white">
                  <MessageSquare className="h-3.5 w-3.5 text-cyan-300" /> Team Notes ({comments.length})
                </div>
                <div className="mt-2 max-h-36 space-y-2 overflow-y-auto">
                  {comments.map((cm) => (
                    <div key={cm.id} className="rounded-lg bg-white/5 px-3 py-2 text-xs">
                      <span className="font-semibold text-white">{cm.author_name}: </span>
                      <span className="text-slate-300">{cm.body}</span>
                    </div>
                  ))}
                </div>
                <form onSubmit={sendComment} className="mt-2.5 flex gap-2">
                  <input
                    value={commentText}
                    onChange={(e) => setCommentText(e.target.value)}
                    placeholder="Add review comment…"
                    className="flex-1 rounded-xl border border-white/10 bg-black/60 px-3 py-1.5 text-xs text-white"
                  />
                  <button type="submit" className="inline-flex items-center gap-1 rounded-xl bg-white/10 px-3 py-1.5 text-xs font-semibold text-white">
                    <Send className="h-3 w-3" /> Post
                  </button>
                </form>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default function AppPage() {
  return <AppShell>{({ workspace }) => <ClipsStudioInner workspace={workspace} />}</AppShell>;
}
