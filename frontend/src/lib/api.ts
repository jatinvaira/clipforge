"use client";

export interface WorkspaceSummary {
  id: string;
  name: string;
  slug: string;
  plan: string;
  role: string;
  credits_balance: number;
  monthly_render_seconds_used: number;
  monthly_render_seconds_limit: number;
  storage_bytes_used: number;
  storage_bytes_limit: number;
}

export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  avatar_url: string;
}

export interface ContentProfile {
  id: string;
  workspace_id: string | null;
  slug: string;
  name: string;
  category: string;
  description: string;
  language: string;
  is_system: boolean;
  keywords: string[];
  weights: Record<string, number>;
  clip_settings: Record<string, unknown>;
  seo_prompt_template: string;
  hype_prompt_template: string;
  judge_prompt_template: string;
  thumbnail_prompt_template: string;
  brand_kit: Record<string, unknown>;
}

export interface ClipItem {
  id: string;
  workspace_id: string;
  source_id: string | null;
  job_id: string | null;
  profile_id: string | null;
  title: string;
  description: string;
  tags: string[];
  hooks: { angle: string; title: string; thumb_text: string }[];
  thumb_text: string;
  thumb_prompt: string;
  thumb_version: number;
  video_url: string;
  clean_video_url: string;
  preview_url: string;
  thumbnail_url: string;
  duration_sec: number;
  start_sec: number;
  end_sec: number;
  peak_sec: number;
  aspect_ratio: string;
  layout_mode: string;
  caption_style: string;
  score: number;
  signal_score: number;
  kw_score: number;
  hype_score: number | null;
  hype_label: string;
  ai_verdict: { relevant?: boolean; viral_score?: number; safe?: boolean; reason?: string } | null;
  transcript: string;
  segments: { start: number; end: number; text: string; words?: { w: string; start: number; end: number }[] }[];
  layout: Record<string, unknown>;
  status: string;
  starred: boolean;
  approved: boolean;
  generated: boolean;
  share_token: string | null;
  posts: {
    id: string;
    platform: string;
    status: string;
    privacy: string;
    external_url: string;
    scheduled_at: string | null;
    published_at: string | null;
    error_message: string;
  }[];
  created_at: string;
}

export interface JobItem {
  id: string;
  kind: string;
  target: string;
  status: string;
  progress_pct: number;
  stage: string;
  log: string[];
  error_message: string;
  created_at: string;
}

export interface SourceItem {
  id: string;
  kind: string;
  title: string;
  channel_name: string;
  source_url: string;
  duration_sec: number;
  status: string;
  live_enabled: boolean;
  live_agent_enabled: boolean;
  created_at: string;
}

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("cf_token");
}

export function setSession(token: string, workspaceId?: string) {
  localStorage.setItem("cf_token", token);
  if (workspaceId) localStorage.setItem("cf_ws", workspaceId);
}

export function clearSession() {
  localStorage.removeItem("cf_token");
  localStorage.removeItem("cf_ws");
}

export function getActiveWorkspaceId(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("cf_ws");
}

export function setActiveWorkspaceId(wsId: string) {
  localStorage.setItem("cf_ws", wsId);
}

export async function api<T = unknown>(path: string, opts: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers = new Headers(opts.headers || {});
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (!(opts.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const res = await fetch(`/api/v1${path}`, { ...opts, headers });
  if (!res.ok) {
    let msg = res.statusText;
    try {
      const j = await res.json();
      msg = j.detail || JSON.stringify(j);
    } catch {
      // keep statusText
    }
    throw new Error(msg);
  }
  const ct = res.headers.get("content-type") || "";
  if (ct.includes("application/json")) return res.json();
  return (await res.text()) as unknown as T;
}

export function uploadWithProgress(
  wsId: string,
  formData: FormData,
  onProgress: (pct: number) => void,
): Promise<{ source: SourceItem; job: JobItem | null }> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `/api/v1/workspaces/${wsId}/uploads`);
    const token = getToken();
    if (token) xhr.setRequestHeader("Authorization", `Bearer ${token}`);
    xhr.upload.onprogress = (ev) => {
      if (ev.lengthComputable) onProgress(Math.round((ev.loaded / ev.total) * 100));
    };
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(JSON.parse(xhr.responseText));
      } else {
        try {
          reject(new Error(JSON.parse(xhr.responseText).detail || xhr.statusText));
        } catch {
          reject(new Error(xhr.statusText));
        }
      }
    };
    xhr.onerror = () => reject(new Error("Upload network error"));
    xhr.send(formData);
  });
}
