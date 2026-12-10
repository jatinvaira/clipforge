"use client";

import React, { useEffect, useState } from "react";
import { Copy, Layers, Plus, Trash2 } from "lucide-react";
import AppShell from "@/components/AppShell";
import { api, ContentProfile, WorkspaceSummary } from "@/lib/api";

function ProfilesInner({ workspace }: { workspace: WorkspaceSummary }) {
  const [profiles, setProfiles] = useState<ContentProfile[]>([]);
  const [editing, setEditing] = useState<ContentProfile | null>(null);
  const [creating, setCreating] = useState(false);

  const [name, setName] = useState("");
  const [category, setCategory] = useState("custom");
  const [description, setDescription] = useState("");
  const [language, setLanguage] = useState("en");
  const [keywordsText, setKeywordsText] = useState("");
  const [aspectRatio, setAspectRatio] = useState("9:16");
  const [layoutMode, setLayoutMode] = useState("blur_fill");
  const [captionStyle, setCaptionStyle] = useState("bold_yellow");
  const [seoPrompt, setSeoPrompt] = useState("");
  const [hypePrompt, setHypePrompt] = useState("");
  const [thumbPrompt, setThumbPrompt] = useState("");

  const load = async () => {
    setProfiles(await api<ContentProfile[]>(`/workspaces/${workspace.id}/profiles`));
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [workspace.id]);

  const startCreate = () => {
    setEditing(null);
    setCreating(true);
    setName("");
    setCategory("custom");
    setDescription("");
    setLanguage("en");
    setKeywordsText("");
    setAspectRatio("9:16");
    setLayoutMode("blur_fill");
    setCaptionStyle("bold_yellow");
    setSeoPrompt("Write compelling short-form metadata matching our brand voice.");
    setHypePrompt("Rate moments 0-10 for standalone hook strength and value.");
    setThumbPrompt("Design a clean, high-contrast thumbnail focusing on the main subject.\n{format_spec}");
  };

  const startEdit = (p: ContentProfile) => {
    setCreating(false);
    setEditing(p);
    setName(p.name);
    setCategory(p.category);
    setDescription(p.description);
    setLanguage(p.language);
    setKeywordsText((p.keywords || []).join(", "));
    const cs = p.clip_settings || {};
    setAspectRatio(String(cs.aspect_ratio || "9:16"));
    setLayoutMode(String(cs.layout_mode || "blur_fill"));
    setCaptionStyle(String(cs.caption_style || "bold_yellow"));
    setSeoPrompt(p.seo_prompt_template || "");
    setHypePrompt(p.hype_prompt_template || "");
    setThumbPrompt(p.thumbnail_prompt_template || "");
  };

  const saveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    const payload = {
      name,
      category,
      description,
      language,
      keywords: keywordsText.split(",").map((s) => s.trim()).filter(Boolean),
      clip_settings: {
        ...(editing?.clip_settings || {}),
        min_seconds: 15,
        target_seconds: 35,
        max_seconds: 60,
        max_per_source: 8,
        min_score: 0.2,
        aspect_ratio: aspectRatio,
        layout_mode: layoutMode,
        caption_style: captionStyle,
        captions: true,
        analysis_mode: "hybrid",
      },
      seo_prompt_template: seoPrompt,
      hype_prompt_template: hypePrompt,
      thumbnail_prompt_template: thumbPrompt,
    };
    if (editing) {
      await api(`/workspaces/${workspace.id}/profiles/${editing.id}`, { method: "PUT", body: JSON.stringify(payload) });
    } else {
      await api(`/workspaces/${workspace.id}/profiles`, { method: "POST", body: JSON.stringify(payload) });
    }
    setCreating(false);
    setEditing(null);
    load();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold text-white">Content Profiles &amp; Prompt Studio</h1>
          <p className="text-sm text-slate-400">
            Configure niche-specific moment weights, layouts, caption styles, and AI art-director prompts.
          </p>
        </div>
        <button
          onClick={startCreate}
          className="glow-coral inline-flex items-center gap-2 rounded-xl bg-[#ff3d7f] px-4 py-2.5 text-sm font-semibold text-white"
        >
          <Plus className="h-4 w-4" /> New Custom Profile
        </button>
      </div>

      {(creating || editing) && (
        <form onSubmit={saveProfile} className="glass-card space-y-4 rounded-2xl p-6 text-xs">
          <div className="font-display text-base font-bold text-white">
            {editing ? `Editing: ${editing.name}` : "Create Custom Content Profile"}
          </div>
          <div className="grid gap-3 sm:grid-cols-3">
            <div>
              <label className="text-slate-400">Profile Name</label>
              <input
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                className="mt-1 w-full rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-white"
              />
            </div>
            <div>
              <label className="text-slate-400">Category</label>
              <input
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="mt-1 w-full rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-white"
              />
            </div>
            <div>
              <label className="text-slate-400">Language</label>
              <input
                value={language}
                onChange={(e) => setLanguage(e.target.value)}
                className="mt-1 w-full rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-white"
              />
            </div>
          </div>
          <div className="grid gap-3 sm:grid-cols-3">
            <div>
              <label className="text-slate-400">Default Aspect</label>
              <select
                value={aspectRatio}
                onChange={(e) => setAspectRatio(e.target.value)}
                className="mt-1 w-full rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-white"
              >
                <option value="9:16">9:16</option>
                <option value="1:1">1:1</option>
                <option value="4:5">4:5</option>
                <option value="16:9">16:9</option>
              </select>
            </div>
            <div>
              <label className="text-slate-400">Default Layout</label>
              <select
                value={layoutMode}
                onChange={(e) => setLayoutMode(e.target.value)}
                className="mt-1 w-full rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-white"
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
              <label className="text-slate-400">Caption Preset</label>
              <select
                value={captionStyle}
                onChange={(e) => setCaptionStyle(e.target.value)}
                className="mt-1 w-full rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-white"
              >
                <option value="bold_yellow">Bold Yellow</option>
                <option value="neon_pop">Neon Pop</option>
                <option value="minimal_clean">Minimal Clean</option>
                <option value="podcast_box">Podcast Box</option>
                <option value="karaoke_glow">Karaoke Glow</option>
              </select>
            </div>
          </div>
          <div>
            <label className="text-slate-400">Trigger Keywords (comma separated)</label>
            <input
              value={keywordsText}
              onChange={(e) => setKeywordsText(e.target.value)}
              className="mt-1 w-full rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-white"
            />
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="text-slate-400">SEO Prompt Directive</label>
              <textarea
                rows={3}
                value={seoPrompt}
                onChange={(e) => setSeoPrompt(e.target.value)}
                className="mt-1 w-full rounded-xl border border-white/10 bg-black/50 p-2.5 text-white"
              />
            </div>
            <div>
              <label className="text-slate-400">Thumbnail Art-Director Template (keep {"{format_spec}"})</label>
              <textarea
                rows={3}
                value={thumbPrompt}
                onChange={(e) => setThumbPrompt(e.target.value)}
                className="mt-1 w-full rounded-xl border border-white/10 bg-black/50 p-2.5 text-white"
              />
            </div>
          </div>
          <div className="flex gap-2">
            <button type="submit" className="rounded-xl bg-[#ff3d7f] px-5 py-2 font-semibold text-white">
              Save Profile
            </button>
            <button
              type="button"
              onClick={() => {
                setCreating(false);
                setEditing(null);
              }}
              className="rounded-xl border border-white/15 px-4 py-2 text-slate-300"
            >
              Cancel
            </button>
          </div>
        </form>
      )}

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {profiles.map((p) => (
          <div key={p.id} className="glass-card flex flex-col justify-between rounded-2xl p-5">
            <div>
              <div className="flex items-center justify-between gap-2">
                <span className="inline-flex items-center gap-1.5 font-display text-base font-bold text-white">
                  <Layers className="h-4 w-4 text-[#ff3d7f]" /> {p.name}
                </span>
                <span className="rounded-full border border-white/10 bg-white/5 px-2.5 py-0.5 text-[10px] uppercase text-cyan-300">
                  {p.is_system ? "System Preset" : "Custom"}
                </span>
              </div>
              <p className="mt-2 text-xs leading-relaxed text-slate-400">{p.description}</p>
              <div className="mt-3 flex flex-wrap gap-1.5 text-[10px] font-mono">
                <span className="rounded bg-white/5 px-2 py-0.5 text-slate-300">
                  {String(p.clip_settings?.aspect_ratio || "9:16")}
                </span>
                <span className="rounded bg-white/5 px-2 py-0.5 text-slate-300">
                  {String(p.clip_settings?.layout_mode || "blur_fill")}
                </span>
                <span className="rounded bg-white/5 px-2 py-0.5 text-slate-300">
                  {String(p.clip_settings?.caption_style || "bold_yellow")}
                </span>
              </div>
            </div>

            <div className="mt-5 flex items-center gap-2 border-t border-white/10 pt-3 text-xs">
              <button
                onClick={async () => {
                  await api(`/workspaces/${workspace.id}/profiles/${p.id}/clone`, { method: "POST" });
                  load();
                }}
                className="inline-flex items-center gap-1 rounded-lg border border-white/15 px-3 py-1.5 text-slate-200 hover:bg-white/10"
              >
                <Copy className="h-3.5 w-3.5" /> Clone
              </button>
              {!p.is_system && (
                <>
                  <button
                    onClick={() => startEdit(p)}
                    className="rounded-lg bg-white/10 px-3 py-1.5 font-semibold text-white hover:bg-white/20"
                  >
                    Edit
                  </button>
                  <button
                    onClick={async () => {
                      await api(`/workspaces/${workspace.id}/profiles/${p.id}`, { method: "DELETE" });
                      load();
                    }}
                    className="ml-auto text-red-400 hover:text-red-300"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export default function ProfilesPage() {
  return <AppShell>{({ workspace }) => <ProfilesInner workspace={workspace} />}</AppShell>;
}
