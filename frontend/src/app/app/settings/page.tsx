"use client";

import React, { useEffect, useState } from "react";
import { Check, CreditCard, Key, Link2, Plus, Trash2, Users, Webhook } from "lucide-react";
import AppShell from "@/components/AppShell";
import { api, WorkspaceSummary } from "@/lib/api";

interface MemberRow {
  id: string;
  email: string;
  full_name: string;
  role: string;
}

interface PlatformInfo {
  platform: string;
  label: string;
  oauth_configured: boolean;
}

interface SocialAcct {
  id: string;
  platform: string;
  account_name: string;
  account_handle: string;
  status: string;
}

interface KeyRow {
  id: string;
  name: string;
  provider: string;
  key_prefix: string;
}

interface WebhookRow {
  id: string;
  url: string;
  events: string[];
  enabled: boolean;
}

function SettingsInner({
  workspace,
  refreshSession,
}: {
  workspace: WorkspaceSummary;
  refreshSession: () => Promise<void>;
}) {
  const [tab, setTab] = useState<"team" | "social" | "api" | "billing">(() => {
    if (typeof window !== "undefined") {
      const t = new URLSearchParams(window.location.search).get("tab");
      if (t === "social" || t === "api" || t === "billing") return t;
    }
    return "team";
  });
  const [members, setMembers] = useState<MemberRow[]>([]);
  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteRole, setInviteRole] = useState("editor");
  const [inviteToken, setInviteToken] = useState("");

  const [platforms, setPlatforms] = useState<PlatformInfo[]>([]);
  const [accounts, setAccounts] = useState<SocialAcct[]>([]);
  const [keys, setKeys] = useState<KeyRow[]>([]);
  const [newKeyName, setNewKeyName] = useState("");
  const [newKeyProvider, setNewKeyProvider] = useState("clipforge");
  const [newKeySecret, setNewKeySecret] = useState("");
  const [revealedKey, setRevealedKey] = useState("");

  const [webhooks, setWebhooks] = useState<WebhookRow[]>([]);
  const [whUrl, setWhUrl] = useState("");
  const [plans, setPlans] = useState<Record<string, { name: string; price_monthly_usd: number; credits: number; features: string[] }>>({});
  const [msg, setMsg] = useState("");

  const loadAll = async () => {
    const [m, pl, ac, ks, wh, bp] = await Promise.all([
      api<{ members: MemberRow[] }>(`/workspaces/${workspace.id}/members`),
      api<PlatformInfo[]>(`/workspaces/${workspace.id}/social/platforms`),
      api<SocialAcct[]>(`/workspaces/${workspace.id}/social/accounts`),
      api<KeyRow[]>(`/workspaces/${workspace.id}/api-keys`).catch(() => []),
      api<WebhookRow[]>(`/workspaces/${workspace.id}/webhooks`).catch(() => []),
      api<{ plans: Record<string, { name: string; price_monthly_usd: number; credits: number; features: string[] }> }>("/billing/plans"),
    ]);
    setMembers(m.members);
    setPlatforms(pl);
    setAccounts(ac);
    setKeys(ks);
    setWebhooks(wh);
    setPlans(bp.plans);
  };

  useEffect(() => {
    loadAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [workspace.id]);

  const sendInvite = async (e: React.FormEvent) => {
    e.preventDefault();
    const res = await api<{ token: string }>(`/workspaces/${workspace.id}/invites`, {
      method: "POST",
      body: JSON.stringify({ email: inviteEmail, role: inviteRole }),
    });
    setInviteToken(res.token);
    setInviteEmail("");
    setMsg("Invite created! Share the invite token with your teammate.");
    loadAll();
  };

  const connectPlatform = async (p: PlatformInfo) => {
    if (p.oauth_configured) {
      const res = await api<{ url: string }>(`/workspaces/${workspace.id}/social/oauth/${p.platform}/start`, {
        method: "POST",
      });
      if (res.url) window.location.href = res.url;
    } else {
      await api(`/workspaces/${workspace.id}/social/oauth/${p.platform}/sandbox`, {
        method: "POST",
        body: JSON.stringify({ account_name: `${workspace.name} ${p.platform}`, account_handle: `@${workspace.slug}` }),
      });
      setMsg(`Connected ${p.label} in sandbox mode.`);
      loadAll();
    }
  };

  const createKey = async (e: React.FormEvent) => {
    e.preventDefault();
    const res = await api<{ api_key?: string }>(`/workspaces/${workspace.id}/api-keys`, {
      method: "POST",
      body: JSON.stringify({ name: newKeyName, provider: newKeyProvider, secret: newKeySecret }),
    });
    if (res.api_key) setRevealedKey(res.api_key);
    setNewKeyName("");
    setNewKeySecret("");
    loadAll();
  };

  const addWebhook = async (e: React.FormEvent) => {
    e.preventDefault();
    await api(`/workspaces/${workspace.id}/webhooks`, {
      method: "POST",
      body: JSON.stringify({ url: whUrl, events: ["*"] }),
    });
    setWhUrl("");
    loadAll();
  };

  const upgradePlan = async (planKey: string) => {
    const res = await api<{ mode: string; checkout_url: string }>(`/workspaces/${workspace.id}/billing/checkout`, {
      method: "POST",
      body: JSON.stringify({ plan: planKey }),
    });
    if (res.mode === "stripe" && res.checkout_url) {
      window.location.href = res.checkout_url;
    } else {
      setMsg(`Workspace upgraded to ${planKey} plan!`);
      await refreshSession();
      loadAll();
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-2xl font-bold text-white">Team, Integrations &amp; Billing</h1>
        <p className="text-sm text-slate-400">Manage workspace members, social channels, API keys, webhooks, and subscription plans.</p>
      </div>

      {msg && <div className="rounded-xl border border-emerald-500/40 bg-emerald-500/10 px-4 py-2.5 text-sm text-emerald-300">{msg}</div>}

      <div className="flex flex-wrap gap-2 border-b border-white/10 pb-3">
        {[
          { id: "team", label: "Team & RBAC", icon: Users },
          { id: "social", label: "Social Channels", icon: Link2 },
          { id: "api", label: "API Keys & Webhooks", icon: Key },
          { id: "billing", label: "Plans & Credits", icon: CreditCard },
        ].map((t) => {
          const Icon = t.icon;
          return (
            <button
              key={t.id}
              onClick={() => setTab(t.id as typeof tab)}
              className={`inline-flex items-center gap-2 rounded-xl px-4 py-2 text-xs font-semibold transition ${
                tab === t.id ? "bg-[#ff3d7f] text-white" : "bg-white/5 text-slate-300 hover:bg-white/10"
              }`}
            >
              <Icon className="h-3.5 w-3.5" /> {t.label}
            </button>
          );
        })}
      </div>

      {tab === "team" && (
        <div className="grid gap-6 lg:grid-cols-2">
          <div className="glass-card rounded-2xl p-6">
            <h2 className="font-display text-base font-bold text-white">Invite Teammate</h2>
            <form onSubmit={sendInvite} className="mt-4 flex flex-wrap gap-2 text-xs">
              <input
                type="email"
                required
                value={inviteEmail}
                onChange={(e) => setInviteEmail(e.target.value)}
                placeholder="editor@agency.com"
                className="flex-1 rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-white"
              />
              <select
                value={inviteRole}
                onChange={(e) => setInviteRole(e.target.value)}
                className="rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-white"
              >
                <option value="admin">Admin</option>
                <option value="editor">Editor</option>
                <option value="reviewer">Reviewer</option>
                <option value="viewer">Viewer</option>
              </select>
              <button type="submit" className="rounded-xl bg-[#ff3d7f] px-4 py-2 font-semibold text-white">
                Invite
              </button>
            </form>
            {inviteToken && (
              <div className="mt-3 space-y-1 rounded-xl border border-cyan-400/30 bg-cyan-400/10 p-3 font-mono text-xs text-cyan-200">
                <div>Share Invite Link:</div>
                <div className="break-all text-white">{`${typeof window !== "undefined" ? window.location.origin : ""}/invite/${inviteToken}`}</div>
              </div>
            )}
          </div>

          <div className="glass-card rounded-2xl p-6">
            <h2 className="font-display text-base font-bold text-white">Workspace Members ({members.length})</h2>
            <div className="mt-4 space-y-2 text-xs">
              {members.map((m) => (
                <div key={m.id} className="flex items-center justify-between rounded-xl bg-black/40 px-3 py-2.5">
                  <div>
                    <div className="font-semibold text-white">{m.full_name}</div>
                    <div className="text-slate-400">{m.email}</div>
                  </div>
                  <span className="rounded-full border border-white/15 px-2.5 py-0.5 font-mono uppercase text-cyan-300">
                    {m.role}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {tab === "social" && (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
            {platforms.map((p) => (
              <div key={p.platform} className="glass-card flex flex-col justify-between rounded-2xl p-5 text-xs">
                <div>
                  <div className="font-display text-base font-bold text-white uppercase">{p.platform}</div>
                  <p className="mt-1 text-slate-400">{p.label}</p>
                </div>
                <button
                  onClick={() => connectPlatform(p)}
                  className="mt-4 inline-flex items-center justify-center gap-1.5 rounded-xl bg-white/10 py-2 font-semibold text-white hover:bg-[#ff3d7f]"
                >
                  <Plus className="h-3.5 w-3.5" /> {p.oauth_configured ? "Connect OAuth" : "Connect Sandbox"}
                </button>
              </div>
            ))}
          </div>

          <div className="glass-card rounded-2xl p-6">
            <h2 className="font-display text-base font-bold text-white">Connected Accounts ({accounts.length})</h2>
            <div className="mt-4 space-y-2 text-xs">
              {accounts.map((a) => (
                <div key={a.id} className="flex items-center justify-between rounded-xl bg-black/40 px-4 py-3">
                  <div>
                    <span className="mr-2 font-mono uppercase text-cyan-300">{a.platform}</span>
                    <span className="font-semibold text-white">{a.account_name}</span>
                    <span className="ml-2 text-slate-400">{a.account_handle}</span>
                  </div>
                  <button
                    onClick={async () => {
                      await api(`/workspaces/${workspace.id}/social/accounts/${a.id}`, { method: "DELETE" });
                      loadAll();
                    }}
                    className="text-red-400"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {tab === "api" && (
        <div className="grid gap-6 lg:grid-cols-2">
          <div className="glass-card rounded-2xl p-6 text-xs">
            <h2 className="font-display text-base font-bold text-white">API Keys &amp; BYOK AI Secrets</h2>
            <form onSubmit={createKey} className="mt-4 space-y-2.5">
              <div className="flex gap-2">
                <input
                  required
                  value={newKeyName}
                  onChange={(e) => setNewKeyName(e.target.value)}
                  placeholder="Key label"
                  className="flex-1 rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-white"
                />
                <select
                  value={newKeyProvider}
                  onChange={(e) => setNewKeyProvider(e.target.value)}
                  className="rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-white"
                >
                  <option value="clipforge">ClipForge API Key</option>
                  <option value="gemini">BYOK Gemini Key</option>
                  <option value="anthropic">BYOK Claude Key</option>
                </select>
              </div>
              {newKeyProvider !== "clipforge" && (
                <input
                  value={newKeySecret}
                  onChange={(e) => setNewKeySecret(e.target.value)}
                  placeholder="Paste encrypted provider API key"
                  className="w-full rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-white"
                />
              )}
              <button type="submit" className="rounded-xl bg-[#ff3d7f] px-4 py-2 font-semibold text-white">
                Create Key
              </button>
            </form>
            {revealedKey && (
              <div className="mt-3 rounded-xl border border-emerald-400/40 bg-emerald-400/10 p-3 font-mono text-emerald-200">
                Copy now (shown once): {revealedKey}
              </div>
            )}
            <div className="mt-4 space-y-2">
              {keys.map((k) => (
                <div key={k.id} className="flex items-center justify-between rounded-xl bg-black/40 px-3 py-2">
                  <span>
                    <b className="text-white">{k.name}</b> · {k.provider} ({k.key_prefix})
                  </span>
                  <button
                    onClick={async () => {
                      await api(`/workspaces/${workspace.id}/api-keys/${k.id}`, { method: "DELETE" });
                      loadAll();
                    }}
                    className="text-red-400"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))}
            </div>
          </div>

          <div className="glass-card rounded-2xl p-6 text-xs">
            <h2 className="flex items-center gap-2 font-display text-base font-bold text-white">
              <Webhook className="h-4 w-4 text-cyan-300" /> Signed Webhooks
            </h2>
            <form onSubmit={addWebhook} className="mt-4 flex gap-2">
              <input
                required
                value={whUrl}
                onChange={(e) => setWhUrl(e.target.value)}
                placeholder="https://hooks.yourdomain.com/clipforge"
                className="flex-1 rounded-xl border border-white/10 bg-black/50 px-3 py-2 text-white"
              />
              <button type="submit" className="rounded-xl bg-cyan-400 px-4 py-2 font-bold text-black">
                Add
              </button>
            </form>
            <div className="mt-4 space-y-2">
              {webhooks.map((w) => (
                <div key={w.id} className="flex items-center justify-between rounded-xl bg-black/40 px-3 py-2">
                  <span className="truncate text-white">{w.url}</span>
                  <button
                    onClick={async () => {
                      await api(`/workspaces/${workspace.id}/webhooks/${w.id}`, { method: "DELETE" });
                      loadAll();
                    }}
                    className="text-red-400"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {tab === "billing" && (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
          {Object.entries(plans).map(([key, p]) => {
            const current = workspace.plan === key;
            return (
              <div
                key={key}
                className={`glass-card flex flex-col justify-between rounded-2xl p-5 ${
                  current ? "border-[#ff3d7f]" : ""
                }`}
              >
                <div>
                  <div className="font-display text-lg font-bold text-white">{p.name}</div>
                  <div className="mt-2 font-display text-3xl font-bold text-white">
                    ${p.price_monthly_usd}
                    <span className="text-xs font-normal text-slate-400">/mo</span>
                  </div>
                  <ul className="mt-4 space-y-1.5 text-xs text-slate-300">
                    <li className="flex items-center gap-1.5">
                      <Check className="h-3.5 w-3.5 text-emerald-400" /> {p.credits} AI credits / mo
                    </li>
                    {p.features.map((f) => (
                      <li key={f} className="flex items-center gap-1.5">
                        <Check className="h-3.5 w-3.5 text-emerald-400" /> {f}
                      </li>
                    ))}
                  </ul>
                </div>
                <button
                  disabled={current || key === "free"}
                  onClick={() => upgradePlan(key)}
                  className={`mt-6 w-full rounded-xl py-2 text-xs font-bold ${
                    current
                      ? "bg-white/10 text-slate-400"
                      : "bg-[#ff3d7f] text-white hover:bg-[#ff5690]"
                  }`}
                >
                  {current ? "Current Plan" : `Switch to ${p.name}`}
                </button>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

export default function SettingsPage() {
  return (
    <AppShell>
      {({ workspace, refreshSession }) => <SettingsInner workspace={workspace} refreshSession={refreshSession} />}
    </AppShell>
  );
}
