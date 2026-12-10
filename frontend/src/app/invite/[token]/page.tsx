"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { CheckCircle2, Clapperboard } from "lucide-react";
import { api, getToken, setActiveWorkspaceId } from "@/lib/api";

export default function AcceptInvitePage() {
  const { token } = useParams<{ token: string }>();
  const router = useRouter();
  const [status, setStatus] = useState<"checking" | "needs_auth" | "done" | "error">("checking");
  const [msg, setMsg] = useState("");

  useEffect(() => {
    const tok = getToken();
    if (!tok) {
      setStatus("needs_auth");
      return;
    }
    api<{ workspace_id: string; role: string }>(`/invites/${token}/accept`, { method: "POST" })
      .then((res) => {
        setActiveWorkspaceId(res.workspace_id);
        setMsg(`Joined workspace as ${res.role}!`);
        setStatus("done");
        setTimeout(() => router.push("/app"), 1200);
      })
      .catch((ex: unknown) => {
        setMsg(ex instanceof Error ? ex.message : "Invite could not be accepted");
        setStatus("error");
      });
  }, [token, router]);

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#06070b] px-4 text-slate-100 studio-grid">
      <div className="glass-card w-full max-w-md rounded-3xl p-8 text-center">
        <div className="mx-auto flex h-10 w-10 items-center justify-center rounded-xl bg-[#ff3d7f]">
          <Clapperboard className="h-5 w-5 text-white" />
        </div>
        <h1 className="mt-5 font-display text-xl font-bold text-white">Workspace Invitation</h1>

        {status === "checking" && <p className="mt-3 text-sm text-slate-400">Accepting your invite…</p>}
        {status === "done" && (
          <div className="mt-4 inline-flex items-center gap-2 text-sm font-semibold text-emerald-300">
            <CheckCircle2 className="h-4 w-4" /> {msg}
          </div>
        )}
        {status === "error" && <p className="mt-4 text-sm text-red-300">{msg}</p>}
        {status === "needs_auth" && (
          <div className="mt-4 space-y-4">
            <p className="text-sm text-slate-300">Sign in or create an account first, then revisit this invite link to join.</p>
            <div className="flex justify-center gap-3">
              <Link href="/login" className="rounded-xl bg-[#ff3d7f] px-4 py-2 text-sm font-semibold text-white">
                Sign In
              </Link>
              <Link href="/signup" className="rounded-xl border border-white/15 px-4 py-2 text-sm font-semibold text-white">
                Sign Up
              </Link>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
