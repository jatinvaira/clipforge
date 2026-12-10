"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Clapperboard, ArrowRight } from "lucide-react";
import { api, setSession, WorkspaceSummary } from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr("");
    setBusy(true);
    try {
      const res = await api<{ access_token: string; workspaces: WorkspaceSummary[] }>("/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      setSession(res.access_token, res.workspaces[0]?.id);
      router.push("/app");
    } catch (ex: unknown) {
      setErr(ex instanceof Error ? ex.message : "Login failed");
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
        <h1 className="mt-6 font-display text-2xl font-bold text-white">Welcome back</h1>
        <p className="mt-1 text-sm text-slate-400">Sign in to manage your workspaces, clips, and schedules.</p>

        {err && <div className="mt-4 rounded-xl border border-red-500/40 bg-red-500/10 px-4 py-2.5 text-sm text-red-300">{err}</div>}

        <form onSubmit={submit} className="mt-6 space-y-4">
          <div>
            <label className="text-xs font-medium text-slate-300">Work email</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="alex@studio.com"
              className="mt-1.5 w-full rounded-xl border border-white/10 bg-black/50 px-3.5 py-2.5 text-sm text-white outline-none focus:border-[#ff3d7f]"
            />
          </div>
          <div>
            <label className="text-xs font-medium text-slate-300">Password</label>
            <input
              type="password"
              required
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
            {busy ? "Signing in…" : "Sign in"} <ArrowRight className="h-4 w-4" />
          </button>
        </form>

        <p className="mt-6 text-center text-xs text-slate-400">
          New to ClipForge?{" "}
          <Link href="/signup" className="font-semibold text-[#ff79a6] hover:underline">
            Create a free workspace
          </Link>
        </p>
      </div>
    </div>
  );
}
