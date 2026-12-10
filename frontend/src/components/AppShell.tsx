"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  BarChart3,
  Calendar,
  Clapperboard,
  Film,
  Layers,
  LogOut,
  Plus,
  Settings,
  UploadCloud,
  Zap,
} from "lucide-react";
import {
  api,
  clearSession,
  getActiveWorkspaceId,
  getToken,
  setActiveWorkspaceId,
  UserProfile,
  WorkspaceSummary,
} from "@/lib/api";

interface AppShellProps {
  children: (ctx: {
    user: UserProfile | null;
    workspace: WorkspaceSummary;
    workspaces: WorkspaceSummary[];
    refreshSession: () => Promise<void>;
  }) => React.ReactNode;
}

export default function AppShell({ children }: AppShellProps) {
  const pathname = usePathname();
  const router = useRouter();
  const [user, setUser] = useState<UserProfile | null>(null);
  const [workspaces, setWorkspaces] = useState<WorkspaceSummary[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [newWsName, setNewWsName] = useState("");
  const [showNewWs, setShowNewWs] = useState(false);

  const loadMe = async () => {
    const tok = getToken();
    if (!tok) {
      router.replace("/login");
      return;
    }
    try {
      const res = await api<{ user: UserProfile | null; workspaces: WorkspaceSummary[] }>("/auth/me");
      setUser(res.user);
      setWorkspaces(res.workspaces);
      const saved = getActiveWorkspaceId();
      const valid = res.workspaces.find((w) => w.id === saved) || res.workspaces[0];
      if (valid) {
        setActiveId(valid.id);
        setActiveWorkspaceId(valid.id);
      }
    } catch {
      clearSession();
      router.replace("/login");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadMe();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const createWorkspace = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newWsName.trim()) return;
    const ws = await api<{ id: string }>("/workspaces", {
      method: "POST",
      body: JSON.stringify({ name: newWsName }),
    });
    setActiveWorkspaceId(ws.id);
    setNewWsName("");
    setShowNewWs(false);
    await loadMe();
  };

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#06070b] text-sm text-slate-400">
        Loading ClipForge Studio…
      </div>
    );
  }

  const workspace = workspaces.find((w) => w.id === activeId) || workspaces[0];
  if (!workspace) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#06070b] text-sm text-slate-400">
        No workspace found.{" "}
        <Link href="/signup" className="ml-2 text-[#ff3d7f] underline">
          Create one
        </Link>
      </div>
    );
  }

  const navItems = [
    { href: "/app", label: "Clips Studio", icon: Film },
    { href: "/app/sources", label: "Ingest & Live", icon: UploadCloud },
    { href: "/app/profiles", label: "Content Profiles", icon: Layers },
    { href: "/app/calendar", label: "Publish Calendar", icon: Calendar },
    { href: "/app/analytics", label: "Analytics", icon: BarChart3 },
    { href: "/app/settings", label: "Team & Settings", icon: Settings },
  ];

  const renderPct = Math.min(
    100,
    Math.round((workspace.monthly_render_seconds_used / Math.max(1, workspace.monthly_render_seconds_limit)) * 100),
  );

  return (
    <div className="flex min-h-screen bg-[#06070b] text-slate-100">
      {/* Sidebar */}
      <aside className="hidden w-64 shrink-0 flex-col justify-between border-r border-white/10 bg-[#090b11] p-4 md:flex">
        <div>
          <Link href="/" className="flex items-center gap-2.5 px-2 py-2 font-display text-base font-bold text-white">
            <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-[#ff3d7f]">
              <Clapperboard className="h-4 w-4 text-white" />
            </span>
            ClipForge Studio
          </Link>

          {/* Workspace Switcher */}
          <div className="mt-5 rounded-xl border border-white/10 bg-black/40 p-2.5">
            <div className="flex items-center justify-between text-[10px] font-mono uppercase text-slate-400">
              <span>Workspace · {workspace.plan}</span>
              <button onClick={() => setShowNewWs(!showNewWs)} title="New Workspace" className="hover:text-white">
                <Plus className="h-3.5 w-3.5" />
              </button>
            </div>
            <select
              value={workspace.id}
              onChange={(e) => {
                setActiveId(e.target.value);
                setActiveWorkspaceId(e.target.value);
              }}
              className="mt-1.5 w-full rounded-lg border border-white/10 bg-[#0d1017] px-2 py-1.5 text-xs font-semibold text-white outline-none"
            >
              {workspaces.map((w) => (
                <option key={w.id} value={w.id}>
                  {w.name} ({w.role})
                </option>
              ))}
            </select>

            {showNewWs && (
              <form onSubmit={createWorkspace} className="mt-2 flex gap-1.5">
                <input
                  value={newWsName}
                  onChange={(e) => setNewWsName(e.target.value)}
                  placeholder="Workspace name"
                  className="min-w-0 flex-1 rounded-lg border border-white/10 bg-black px-2 py-1 text-xs text-white"
                />
                <button type="submit" className="rounded-lg bg-[#ff3d7f] px-2.5 py-1 text-xs font-semibold text-white">
                  Add
                </button>
              </form>
            )}
          </div>

          <nav className="mt-6 space-y-1">
            {navItems.map((item) => {
              const Icon = item.icon;
              const active = pathname === item.href;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={`flex items-center gap-2.5 rounded-xl px-3 py-2.5 text-sm font-medium transition ${
                    active ? "bg-[#ff3d7f]/15 text-white border border-[#ff3d7f]/30" : "text-slate-400 hover:bg-white/5 hover:text-white"
                  }`}
                >
                  <Icon className={`h-4 w-4 ${active ? "text-[#ff3d7f]" : ""}`} />
                  {item.label}
                </Link>
              );
            })}
          </nav>
        </div>

        {/* Credits + User Footer */}
        <div className="space-y-3">
          <div className="rounded-xl border border-white/10 bg-white/[0.03] p-3 text-xs">
            <div className="flex items-center justify-between font-semibold text-white">
              <span className="inline-flex items-center gap-1 text-amber-300">
                <Zap className="h-3.5 w-3.5" /> {workspace.credits_balance} credits
              </span>
              <Link href="/app/settings" className="text-[11px] text-cyan-300 hover:underline">
                Upgrade
              </Link>
            </div>
            <div className="mt-2.5 flex justify-between text-[11px] text-slate-400">
              <span>Render quota</span>
              <span>{renderPct}%</span>
            </div>
            <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-white/10">
              <div className="h-full rounded-full bg-gradient-to-r from-[#ff3d7f] to-cyan-400" style={{ width: `${renderPct}%` }} />
            </div>
          </div>

          <div className="flex items-center justify-between px-1 text-xs text-slate-400">
            <span className="truncate">{user?.email || "API Session"}</span>
            <button
              onClick={() => {
                clearSession();
                router.push("/login");
              }}
              className="inline-flex items-center gap-1 text-slate-400 hover:text-white"
              title="Sign out"
            >
              <LogOut className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <main className="min-w-0 flex-1 overflow-y-auto p-5 sm:p-8">
        {/* Mobile Nav Bar */}
        <div className="mb-5 flex flex-wrap items-center gap-2 border-b border-white/10 pb-3 md:hidden">
          {navItems.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className={`rounded-lg px-2.5 py-1.5 text-xs font-semibold ${
                pathname === item.href ? "bg-[#ff3d7f] text-white" : "bg-white/5 text-slate-300"
              }`}
            >
              {item.label}
            </Link>
          ))}
        </div>
        {children({ user, workspace, workspaces, refreshSession: loadMe })}
      </main>
    </div>
  );
}
