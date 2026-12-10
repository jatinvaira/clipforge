"use client";

import React, { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { CheckCircle2, Clapperboard, MessageSquare, Send } from "lucide-react";

interface GuestClip {
  id: string;
  title: string;
  description: string;
  duration_sec: number;
  aspect_ratio: string;
  video_url: string;
  thumbnail_url: string;
  transcript: string;
  approved: boolean;
  status: string;
  comments: { id: string; author_name: string; timestamp_sec: number | null; body: string; created_at: string }[];
}

export default function GuestReviewPage() {
  const { token } = useParams<{ token: string }>();
  const [clip, setClip] = useState<GuestClip | null>(null);
  const [err, setErr] = useState("");
  const [author, setAuthor] = useState("");
  const [body, setBody] = useState("");

  const load = async () => {
    try {
      const r = await fetch(`/api/v1/review/${token}`);
      if (!r.ok) throw new Error("Review link is invalid or expired");
      setClip(await r.json());
    } catch (ex: unknown) {
      setErr(ex instanceof Error ? ex.message : "Failed to load clip");
    }
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token]);

  const toggleApprove = async () => {
    if (!clip) return;
    await fetch(`/api/v1/review/${token}/approve?value=${!clip.approved}`, { method: "POST" });
    load();
  };

  const addComment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!body.trim()) return;
    await fetch(`/api/v1/review/${token}/comments`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ author_name: author || "Client Reviewer", body }),
    });
    setBody("");
    load();
  };

  if (err) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#06070b] p-6 text-center text-red-300">{err}</div>
    );
  }
  if (!clip) {
    return <div className="flex min-h-screen items-center justify-center bg-[#06070b] text-slate-400">Loading clip review…</div>;
  }

  return (
    <div className="min-h-screen bg-[#06070b] px-4 py-10 text-slate-100">
      <div className="mx-auto max-w-5xl">
        <div className="flex flex-wrap items-center justify-between gap-4 border-b border-white/10 pb-5">
          <div className="flex items-center gap-2.5 font-display text-lg font-bold">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#ff3d7f]">
              <Clapperboard className="h-4 w-4 text-white" />
            </span>
            Client Review Portal
          </div>
          <button
            onClick={toggleApprove}
            className={`inline-flex items-center gap-2 rounded-xl px-5 py-2.5 text-sm font-semibold transition ${
              clip.approved ? "bg-emerald-500 text-black" : "bg-[#ff3d7f] text-white hover:bg-[#ff5690]"
            }`}
          >
            <CheckCircle2 className="h-4 w-4" />
            {clip.approved ? "Approved for Publishing ✓" : "Approve This Clip"}
          </button>
        </div>

        <div className="mt-8 grid gap-8 lg:grid-cols-12">
          <div className="lg:col-span-5">
            <video controls src={clip.video_url} className="w-full rounded-2xl border border-white/15 bg-black" />
            <div className="mt-3 flex justify-between text-xs text-slate-400">
              <span>{clip.duration_sec}s · {clip.aspect_ratio}</span>
              <span className="uppercase">{clip.status}</span>
            </div>
          </div>

          <div className="space-y-6 lg:col-span-7">
            <div className="glass-card rounded-2xl p-6">
              <h1 className="font-display text-xl font-bold text-white">{clip.title}</h1>
              {clip.description && <p className="mt-2 whitespace-pre-wrap text-sm text-slate-300">{clip.description}</p>}
              {clip.transcript && (
                <div className="mt-4 rounded-xl border border-white/10 bg-black/40 p-3 text-xs text-slate-300">
                  <div className="mb-1 font-mono uppercase text-slate-400">Transcript</div>
                  {clip.transcript}
                </div>
              )}
            </div>

            <div className="glass-card rounded-2xl p-6">
              <div className="flex items-center gap-2 font-display text-base font-bold text-white">
                <MessageSquare className="h-4 w-4 text-cyan-300" /> Feedback &amp; Comments ({clip.comments.length})
              </div>
              <div className="mt-4 space-y-3">
                {clip.comments.map((c) => (
                  <div key={c.id} className="rounded-xl border border-white/10 bg-black/40 p-3 text-sm">
                    <div className="flex justify-between text-xs text-slate-400">
                      <span className="font-semibold text-white">{c.author_name}</span>
                      <span>{new Date(c.created_at).toLocaleString()}</span>
                    </div>
                    <p className="mt-1 text-slate-200">{c.body}</p>
                  </div>
                ))}
              </div>
              <form onSubmit={addComment} className="mt-4 space-y-2.5">
                <input
                  value={author}
                  onChange={(e) => setAuthor(e.target.value)}
                  placeholder="Your name (optional)"
                  className="w-full rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-xs text-white outline-none focus:border-cyan-400"
                />
                <div className="flex gap-2">
                  <input
                    value={body}
                    onChange={(e) => setBody(e.target.value)}
                    placeholder="Leave timestamped notes or approval feedback…"
                    className="flex-1 rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-sm text-white outline-none focus:border-cyan-400"
                  />
                  <button
                    type="submit"
                    className="inline-flex items-center gap-1.5 rounded-xl bg-cyan-400 px-4 py-2 text-sm font-semibold text-black hover:bg-cyan-300"
                  >
                    <Send className="h-3.5 w-3.5" /> Send
                  </button>
                </div>
              </form>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
