"use client";

import React, { useEffect, useState } from "react";
import { Calendar as CalIcon, ExternalLink } from "lucide-react";
import AppShell from "@/components/AppShell";
import { api, WorkspaceSummary } from "@/lib/api";

interface CalendarRow {
  id: string;
  clip_id: string;
  clip_title: string;
  platform: string;
  privacy: string;
  status: string;
  scheduled_at: string | null;
  published_at: string | null;
  external_url: string;
  error_message: string;
}

function CalendarInner({ workspace }: { workspace: WorkspaceSummary }) {
  const [rows, setRows] = useState<CalendarRow[]>([]);

  useEffect(() => {
    api<CalendarRow[]>(`/workspaces/${workspace.id}/calendar`).then(setRows);
  }, [workspace.id]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-2xl font-bold text-white">Multi-Platform Publish Calendar</h1>
        <p className="text-sm text-slate-400">
          Scheduled and published drops across YouTube, TikTok, Instagram Reels, LinkedIn, and X.
        </p>
      </div>

      <div className="glass-card overflow-hidden rounded-2xl">
        {rows.length === 0 ? (
          <div className="p-12 text-center text-sm text-slate-400">
            <CalIcon className="mx-auto mb-3 h-8 w-8 text-slate-500" />
            No scheduled or published clips yet. Open any clip in Clips Studio to publish or schedule.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-white/10 bg-white/5 text-xs uppercase text-slate-400">
                <tr>
                  <th className="px-4 py-3">Clip</th>
                  <th className="px-4 py-3">Platform</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Privacy</th>
                  <th className="px-4 py-3">Scheduled / Published</th>
                  <th className="px-4 py-3">Link</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/10">
                {rows.map((r) => (
                  <tr key={r.id}>
                    <td className="px-4 py-3 font-medium text-white">{r.clip_title}</td>
                    <td className="px-4 py-3 font-mono text-xs uppercase text-cyan-300">{r.platform}</td>
                    <td className="px-4 py-3">
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold uppercase ${
                          r.status === "posted"
                            ? "bg-emerald-500/20 text-emerald-300"
                            : r.status === "failed"
                              ? "bg-red-500/20 text-red-300"
                              : "bg-amber-500/20 text-amber-300"
                        }`}
                      >
                        {r.status}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-300">{r.privacy}</td>
                    <td className="px-4 py-3 text-xs text-slate-400">
                      {r.published_at
                        ? new Date(r.published_at).toLocaleString()
                        : r.scheduled_at
                          ? `Scheduled: ${new Date(r.scheduled_at).toLocaleString()}`
                          : "Queued"}
                    </td>
                    <td className="px-4 py-3 text-xs">
                      {r.external_url ? (
                        <a href={r.external_url} target="_blank" className="inline-flex items-center gap-1 text-[#ff79a6]">
                          Open <ExternalLink className="h-3 w-3" />
                        </a>
                      ) : (
                        <span className="text-red-400">{r.error_message || "-"}</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}

export default function CalendarPage() {
  return <AppShell>{({ workspace }) => <CalendarInner workspace={workspace} />}</AppShell>;
}
