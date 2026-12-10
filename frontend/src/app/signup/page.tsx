"use client";

import React, { Suspense, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Clapperboard, ArrowRight, Sparkles } from "lucide-react";
import { api, setSession, WorkspaceSummary } from "@/lib/api";

function SignupForm() {
  const router = useRouter();
  const params = useSearchParams();
  const preset = params.get("preset") || "";
  const [fullName, setFullName] = useState("");
  const [workspaceName, setWorkspaceName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr("");
    setBusy(true);
    try {
      const res = await api<{ access_token: string; workspaces: WorkspaceSummary[] }>("/auth/signup", {
        method: "POST",
        body: JSON.stringify({
          email,
          password,
          full_name: fullName,
          workspace_name: workspaceName,
        }),
      });
      setSession(res.access_token, res.workspaces[0]?.id);
      router.push(preset ? `/app/sources?preset=${encodeURIComponent(preset)}` : "/app/sources");
    } catch (ex: unknown) {
      setErr(ex instanceof Error ? ex.message : "Signup failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#06070b] px-4 studio-grid">
      <div className="glass-card w-full max-w-md rounded-3xl p-8">
        <Link href="/" className="inline-flex items-center gap-2 font-display text-lg font-bold text-white">
          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#ff3d7f]">
            <Clapperboard className="h-4 w-4 text-white" />
          </span>
          ClipForge Studio
        </Link>
        <h1 className="mt-6 font-display text-2xl font-bold text-white">Create your workspace</h1>
        <p className="mt-1 text-sm text-slate-400">
          Includes 100 free AI credits, 7 niche content profiles, and team collaboration.
        </p>

        {preset && (
          <div className="mt-4 inline-flex items-center gap-1.5 rounded-full border border-cyan-400/30 bg-cyan-400/10 px-3 py-1 text-xs font-medium text-cyan-300">
            <Sparkles className="h-3.5 w-3.5" /> Selected template: {preset}
          </div>
        )}

        {err && <div className="mt-4 rounded-xl border border-red-500/40 bg-red-500/10 px-4 py-2.5 text-sm text-red-300">{err}</div>}

        <form onSubmit={submit} className="mt-6 space-y-4">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-medium text-slate-300">Your name</label>
              <input
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Alex Rivera"
                className="mt-1.5 w-full rounded-xl border border-white/10 bg-black/50 px-3.5 py-2.5 text-sm text-white outline-none focus:border-[#ff3d7f]"
              />
            </div>
            <div>
              <label className="text-xs font-medium text-slate-300">Workspace name</label>
              <input
                type="text"
                value={workspaceName}
                onChange={(e) => setWorkspaceName(e.target.value)}
                placeholder="Nova Media"
                className="mt-1.5 w-full rounded-xl border border-white/10 bg-black/50 px-3.5 py-2.5 text-sm text-white outline-none focus:border-[#ff3d7f]"
              />
            </div>
          </div>
          <div>
            <label className="text-xs font-medium text-slate-300">Email</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="alex@novamedia.io"
              className="mt-1.5 w-full rounded-xl border border-white/10 bg-black/50 px-3.5 py-2.5 text-sm text-white outline-none focus:border-[#ff3d7f]"
            />
          </div>
          <div>
            <label className="text-xs font-medium text-slate-300">Password (min 6 chars)</label>
            <input
              type="password"
              required
              minLength={6}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              className="mt-1.5 w-full rounded-xl border border-white/10 bg-black/50 px-3.5 py-2.5 text-sm text-white outline-none focus:border-[#ff3d7f]"
            />
          </div>
          <button
            type="submit"
            disabled={busy}
            className="glow-coral inline-flex w-full items-center justify-center gap-2 rounded-xl bg-[#ff3d7f] py-3 text-sm font-semibold text-white transition hover:bg-[#ff5690] disabled:opacity-50"
          >
            {busy ? "Creating studio…" : "Create Free Workspace"} <ArrowRight className="h-4 w-4" />
          </button>
        </form>

        <p className="mt-6 text-center text-xs text-slate-400">
          Already have an account?{" "}
          <Link href="/login" className="font-semibold text-[#ff79a6] hover:underline">
            Sign in
          </Link>
        </p>
      </div>
    </div>
  );
}

export default function SignupPage() {
  return (
    <Suspense fallback={<div className="min-h-screen bg-[#06070b]" />}>
      <SignupForm />
    </Suspense>
  );
}
