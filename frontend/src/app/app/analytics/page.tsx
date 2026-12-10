"use client";

import React, { useEffect, useState } from "react";
import AppShell from "@/components/AppShell";
import { api, WorkspaceSummary } from "@/lib/api";

interface AnalyticsData {
  credits_balance: number;
  render_seconds_used: number;
  render_seconds_limit: number;
  storage_bytes_used: number;
  storage_bytes_limit: number;
  counts: { sources: number; clips: number; approved: number; posted: number; starred: number; generated: number };
  estimated_ai_usd: number;
  usage_by_purpose: Record<string, { credits: number; usd: number; count: number }>;
  posts_by_platform: Record<string, number>;
}

function AnalyticsInner({ workspace }: { workspace: WorkspaceSummary }) {
  const [data, setData] = useState<AnalyticsData | null>(null);

  useEffect(() => {
    api<AnalyticsData>(`/workspaces/${workspace.id}/analytics`).then(setData);
  }, [workspace.id]);

  if (!data) return <div className="text-sm text-slate-400">Loading analytics…</div>;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-2xl font-bold text-white">Workspace Analytics &amp; Usage</h1>
        <p className="text-sm text-slate-400">Clip funnel, render minutes, AI spend, and multi-platform distribution.</p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {[
          ["Total Clips", data.counts.clips],
          ["Approved", data.counts.approved],
          ["Published", data.counts.posted],
          ["Credits Remaining", data.credits_balance],
          ["Sources Ingested", data.counts.sources],
          ["Starred Clips", data.counts.starred],
          ["Render Min Used", `${Math.round(data.render_seconds_used / 60)} / ${Math.round(data.render_seconds_limit / 60)}m`],
          ["Est. AI Spend", `$${data.estimated_ai_usd.toFixed(4)}`],
        ].map(([label, val]) => (
          <div key={String(label)} className="glass-card rounded-2xl p-5">
            <div className="text-xs text-slate-400">{label}</div>
            <div className="mt-1 font-display text-2xl font-bold text-white">{val}</div>
          </div>
        ))}
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="glass-card rounded-2xl p-6">
          <h2 className="font-display text-base font-bold text-white">Usage by Purpose</h2>
          <div className="mt-4 space-y-2 text-xs">
            {Object.entries(data.usage_by_purpose).length === 0 ? (
              <p className="text-slate-400">No usage events yet.</p>
            ) : (
              Object.entries(data.usage_by_purpose).map(([k, v]) => (
                <div key={k} className="flex items-center justify-between rounded-xl bg-black/40 px-3 py-2">
                  <span className="font-mono text-white">{k}</span>
                  <span className="text-slate-300">
                    {v.count}x · {v.credits} credits · ${v.usd.toFixed(4)}
                  </span>
                </div>
              ))
            )}
          </div>
        </div>

        <div className="glass-card rounded-2xl p-6">
          <h2 className="font-display text-base font-bold text-white">Posts by Platform</h2>
          <div className="mt-4 space-y-2 text-xs">
            {Object.entries(data.posts_by_platform).length === 0 ? (
              <p className="text-slate-400">No social publishes yet.</p>
            ) : (
              Object.entries(data.posts_by_platform).map(([k, v]) => (
                <div key={k} className="flex items-center justify-between rounded-xl bg-black/40 px-3 py-2">
                  <span className="font-mono uppercase text-cyan-300">{k}</span>
                  <span className="font-bold text-white">{v} posts</span>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

export default function AnalyticsPage() {
  return <AppShell>{({ workspace }) => <AnalyticsInner workspace={workspace} />}</AppShell>;
}
