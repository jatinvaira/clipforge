"use client";

import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import Lenis from "lenis";
import {
  ArrowRight,
  Calendar,
  Check,
  ChevronDown,
  Clapperboard,
  Cpu,
  Gamepad2,
  Globe,
  GraduationCap,
  Layers,
  Mic,
  Newspaper,
  Play,
  ShieldCheck,
  ShoppingBag,
  Sparkles,
  Trophy,
  UploadCloud,
  Users,
  Wand2,
} from "lucide-react";

gsap.registerPlugin(ScrollTrigger);

const USE_CASES = [
  {
    id: "gaming",
    label: "Gaming Streams",
    icon: Gamepad2,
    layout: "Top Gameplay + Bottom Face-Cam",
    aspect: "9:16",
    captionStyle: "Bold Yellow Highlight",
    hook: "NO WAY HE HIT THAT 1v4 CLUTCH!",
    score: "9.4 / 10 Hype",
    accent: "#ff3d7f",
    desc: "Auto-detects face-cam overlays, loudness spikes, chat surges, and hype keywords across Twitch, Kick, and YouTube VODs.",
  },
  {
    id: "podcast",
    label: "Video Podcasts",
    icon: Mic,
    layout: "2-Speaker Vertical Split",
    aspect: "9:16",
    captionStyle: "Podcast Box",
    hook: "The pricing mistake 90% of founders make",
    score: "Semantic Topic Match",
    accent: "#7c5cff",
    desc: "LLM semantic segmentation extracts complete stories, debates, and Q&A clips with dual-speaker framing.",
  },
  {
    id: "education",
    label: "Courses & Tutorials",
    icon: GraduationCap,
    layout: "Screen Share + Instructor PiP",
    aspect: "9:16",
    captionStyle: "Minimal Clean",
    hook: "3-step system architecture explained in 40s",
    score: "Concept Clarity 9.2",
    accent: "#10b981",
    desc: "Turns 2-hour workshops and code walkthroughs into crisp micro-lessons with SRT/VTT & clean-feed exports.",
  },
  {
    id: "tech",
    label: "SaaS & Product Demos",
    icon: Cpu,
    layout: "16:9 Crisp Landscape / 4:5 Feed",
    aspect: "16:9",
    captionStyle: "Minimal Clean",
    hook: "Automate 12 hours of editing in one click",
    score: "B2B Hook Ready",
    accent: "#22d3ee",
    desc: "Re-purpose launch keynotes, webinars, and customer calls into LinkedIn, X, and YouTube product spotlights.",
  },
  {
    id: "ugc",
    label: "E-Commerce & UGC",
    icon: ShoppingBag,
    layout: "Talking-Head Face Tracking",
    aspect: "4:5",
    captionStyle: "Neon Pop",
    hook: "WAIT—WAS THIS ACTUALLY WORTH IT?",
    score: "Ad Hook 9.1",
    accent: "#f59e0b",
    desc: "Generates 3 A/B opening hooks, high-CTR thumbnails, and 4:5 ad-ready exports from creator review footage.",
  },
];

const PIPELINE_STEPS = [
  {
    num: "01",
    title: "Multi-Source Ingest",
    desc: "Direct drag-and-drop MP4/MOV uploads, SSRF-hardened YouTube/Twitch/Kick URLs, and multi-channel live stream recording.",
    icon: UploadCloud,
    tag: "Direct + Live",
  },
  {
    num: "02",
    title: "Hybrid AI Moment Brain",
    desc: "Combines acoustic energy jumps, heatmaps, multi-language Whisper word timestamps, and natural-language LLM topic search.",
    icon: Sparkles,
    tag: "Signal + Semantic",
  },
  {
    num: "03",
    title: "6 Smart Studio Layouts",
    desc: "Auto-switches between Gaming Face-Cam, 2-Speaker Podcast Split, Talking-Head Reframe, Screen+PiP, Blur Fill, or 16:9.",
    icon: Layers,
    tag: "9:16 · 1:1 · 4:5 · 16:9",
  },
  {
    num: "04",
    title: "Interactive Studio & Thumbnails",
    desc: "Trim timeline handles, edit transcript words, swap between 5 animated caption styles, generate A/B hooks & Art-Director thumbnails.",
    icon: Wand2,
    tag: "Live Re-Render",
  },
  {
    num: "05",
    title: "Team Review & Scheduled Publish",
    desc: "Role-based team workspaces, timestamped comments, no-login client review links, and scheduled posting to YouTube, TikTok, IG, LinkedIn & X.",
    icon: Calendar,
    tag: "RBAC + Webhooks",
  },
];

const FAQS = [
  {
    q: "Is ClipForge Studio only for gaming clips?",
    a: "No! Every workspace includes 7 starter Content Profiles (Gaming, Podcasts, Education, Tech/SaaS Demos, News/Finance, Sports/IRL, and E-Commerce UGC), plus unlimited custom profiles with your own prompts, keywords, aspect ratios, and caption presets.",
  },
  {
    q: "Can multiple editors, reviewers, and clients collaborate?",
    a: "Yes. Workspaces support Role-Based Access Control (Owner, Admin, Editor, Reviewer, Viewer), timestamped comments on every clip, and zero-login guest share links so clients can approve cuts in one click.",
  },
  {
    q: "Can I edit clips and captions after AI generates them?",
    a: "Yes. Inside the interactive Clip Studio you can adjust start/end trim timestamps, change aspect ratio (9:16, 1:1, 4:5, 16:9), switch layout modes, fix transcript text, pick from 5 caption styles, and trigger an instant ffmpeg re-render or export SRT/VTT/clean video.",
  },
  {
    q: "Do I have to bring my own AI API keys?",
    a: "No — workspaces include metered AI credits out of the box, and power teams/agencies can optionally store encrypted Bring-Your-Own-Key (BYOK) Gemini, Anthropic, or OpenAI credentials.",
  },
];

export default function LandingExperience() {
  const rootRef = useRef<HTMLDivElement>(null);
  const lenisRef = useRef<Lenis | null>(null);
  const [activeCaseIdx, setActiveCaseIdx] = useState(0);
  const [hoursPerWeek, setHoursPerWeek] = useState(8);
  const [annualBilling, setAnnualBilling] = useState(true);
  const [openFaq, setOpenFaq] = useState<number | null>(0);

  const activeCase = USE_CASES[activeCaseIdx];

  useEffect(() => {
    const lenis = new Lenis({
      duration: 1.15,
      easing: (t) => Math.min(1, 1.001 - Math.pow(2, -10 * t)),
      smoothWheel: true,
    });
    lenisRef.current = lenis;
    lenis.on("scroll", ScrollTrigger.update);

    const tick = (time: number) => {
      lenis.raf(time * 1000);
    };
    gsap.ticker.add(tick);
    gsap.ticker.lagSmoothing(0);

    const ctx = gsap.context(() => {
      gsap.from(".hero-stagger", {
        y: 36,
        opacity: 0,
        duration: 0.9,
        stagger: 0.1,
        ease: "power3.out",
      });

      gsap.to(".hero-float", {
        y: -12,
        duration: 2.8,
        repeat: -1,
        yoyo: true,
        ease: "sine.inOut",
      });

      gsap.from(".pipeline-card", {
        scrollTrigger: {
          trigger: "#pipeline",
          start: "top 75%",
        },
        y: 44,
        opacity: 0,
        duration: 0.75,
        stagger: 0.12,
        ease: "power3.out",
      });

      gsap.to(".pipeline-progress", {
        scaleY: 1,
        ease: "none",
        scrollTrigger: {
          trigger: "#pipeline",
          start: "top 65%",
          end: "bottom 75%",
          scrub: true,
        },
      });

      gsap.from(".niche-card", {
        scrollTrigger: {
          trigger: "#use-cases",
          start: "top 78%",
        },
        scale: 0.94,
        y: 32,
        opacity: 0,
        duration: 0.65,
        stagger: 0.08,
        ease: "power2.out",
      });

      gsap.from(".pricing-card", {
        scrollTrigger: {
          trigger: "#pricing",
          start: "top 78%",
        },
        y: 36,
        opacity: 0,
        duration: 0.7,
        stagger: 0.1,
        ease: "power3.out",
      });
    }, rootRef);

    return () => {
      ctx.revert();
      gsap.ticker.remove(tick);
      lenis.destroy();
    };
  }, []);

  const scrollTo = (selector: string) => {
    const target = document.querySelector(selector);
    if (target && lenisRef.current) {
      lenisRef.current.scrollTo(target as HTMLElement, { offset: -76 });
    } else if (target) {
      target.scrollIntoView({ behavior: "smooth" });
    }
  };

  const estimatedClips = hoursPerWeek * 11;
  const hoursSaved = Math.round(hoursPerWeek * 3.4);

  return (
    <div ref={rootRef} className="relative min-h-screen bg-[#06070b] text-slate-100">
      {/* Ambient background glow + grid */}
      <div className="pointer-events-none fixed inset-0 studio-grid opacity-60" />
      <div className="pointer-events-none fixed -top-40 left-1/4 h-[520px] w-[520px] rounded-full bg-[#ff3d7f]/15 blur-[140px]" />
      <div className="pointer-events-none fixed top-1/3 -right-24 h-[460px] w-[460px] rounded-full bg-cyan-400/10 blur-[140px]" />

      {/* Sticky Glass Header */}
      <header className="sticky top-0 z-50 border-b border-white/10 bg-[#06070b]/80 backdrop-blur-xl">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-4">
          <Link href="/" className="flex items-center gap-2.5 font-display text-lg font-bold tracking-tight">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-br from-[#ff3d7f] to-violet-600 shadow-lg shadow-[#ff3d7f]/30">
              <Clapperboard className="h-4 w-4 text-white" />
            </span>
            <span>
              Clip<span className="text-[#ff3d7f]">Forge</span>{" "}
              <span className="rounded bg-white/10 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-widest text-cyan-300">
                Studio
              </span>
            </span>
          </Link>

          <nav className="hidden items-center gap-7 text-sm font-medium text-slate-300 md:flex">
            <button onClick={() => scrollTo("#pipeline")} className="transition hover:text-white">
              Pipeline
            </button>
            <button onClick={() => scrollTo("#use-cases")} className="transition hover:text-white">
              Use Cases
            </button>
            <button onClick={() => scrollTo("#studio")} className="transition hover:text-white">
              ROI Calculator
            </button>
            <button onClick={() => scrollTo("#pricing")} className="transition hover:text-white">
              Pricing
            </button>
            <button onClick={() => scrollTo("#faq")} className="transition hover:text-white">
              FAQ
            </button>
          </nav>

          <div className="flex items-center gap-3">
            <Link
              href="/login"
              className="rounded-lg px-3.5 py-2 text-sm font-medium text-slate-300 transition hover:bg-white/5 hover:text-white"
            >
              Sign in
            </Link>
            <Link
              href="/signup"
              className="glow-coral inline-flex items-center gap-1.5 rounded-xl bg-[#ff3d7f] px-4 py-2 text-sm font-semibold text-white transition hover:bg-[#ff5690]"
            >
              Start Free <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="relative mx-auto max-w-7xl px-6 pb-24 pt-16 lg:pt-24">
        <div className="grid items-center gap-12 lg:grid-cols-12">
          <div className="lg:col-span-6">
            <div className="hero-stagger inline-flex items-center gap-2 rounded-full border border-[#ff3d7f]/30 bg-[#ff3d7f]/10 px-3.5 py-1.5 text-xs font-semibold uppercase tracking-wider text-[#ff79a6]">
              <Sparkles className="h-3.5 w-3.5" /> Multi-Creator & Agency Video SaaS
            </div>

            <h1 className="hero-stagger mt-6 font-display text-4xl font-bold leading-[1.06] tracking-tight text-white sm:text-6xl">
              Turn any raw video or stream into{" "}
              <span className="bg-gradient-to-r from-[#ff3d7f] via-fuchsia-400 to-cyan-300 bg-clip-text text-transparent">
                publish-ready clips.
              </span>
            </h1>

            <p className="hero-stagger mt-6 max-w-xl text-base leading-relaxed text-slate-300 sm:text-lg">
              Podcasts, livestreams, tutorials, SaaS demos, sports, or UGC — upload or paste a link, let AI detect high-retention moments, auto-frame every speaker, edit captions in-browser, and schedule across 5 platforms with your team.
            </p>

            <div className="hero-stagger mt-8 flex flex-wrap items-center gap-4">
              <Link
                href="/signup"
                className="glow-coral inline-flex items-center gap-2 rounded-xl bg-[#ff3d7f] px-6 py-3.5 text-base font-semibold text-white transition hover:-translate-y-0.5 hover:bg-[#ff558f]"
              >
                Launch Workspace Free <ArrowRight className="h-4 w-4" />
              </Link>
              <button
                onClick={() => scrollTo("#pipeline")}
                className="inline-flex items-center gap-2 rounded-xl border border-white/15 bg-white/5 px-5 py-3.5 text-base font-semibold text-white transition hover:bg-white/10"
              >
                <Play className="h-4 w-4 text-cyan-300" /> See How It Works
              </button>
            </div>

            <div className="hero-stagger mt-10 grid grid-cols-3 gap-4 border-t border-white/10 pt-6">
              <div>
                <div className="font-display text-2xl font-bold text-white">6 Layouts</div>
                <div className="text-xs text-slate-400">Face-cam, split, PiP &amp; more</div>
              </div>
              <div>
                <div className="font-display text-2xl font-bold text-white">99+ Langs</div>
                <div className="text-xs text-slate-400">Word-exact Whisper captions</div>
              </div>
              <div>
                <div className="font-display text-2xl font-bold text-white">5 Platforms</div>
                <div className="text-xs text-slate-400">YT, TikTok, IG, LinkedIn, X</div>
              </div>
            </div>
          </div>

          {/* Interactive Morphing Studio Preview */}
          <div className="hero-stagger lg:col-span-6">
            <div className="hero-float glass-card glow-cyan rounded-3xl p-5 sm:p-6">
              <div className="flex flex-wrap items-center gap-2 border-b border-white/10 pb-4">
                {USE_CASES.map((uc, idx) => {
                  const Icon = uc.icon;
                  const active = idx === activeCaseIdx;
                  return (
                    <button
                      key={uc.id}
                      onClick={() => setActiveCaseIdx(idx)}
                      className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                        active
                          ? "bg-white text-slate-950 shadow"
                          : "bg-white/5 text-slate-300 hover:bg-white/10 hover:text-white"
                      }`}
                    >
                      <Icon className="h-3.5 w-3.5" />
                      {uc.label}
                    </button>
                  );
                })}
              </div>

              <div className="mt-5 grid gap-5 sm:grid-cols-12">
                {/* Simulated Framed Output Monitor */}
                <div className="sm:col-span-5">
                  <div
                    className="relative flex aspect-[9/14] flex-col justify-between overflow-hidden rounded-2xl border border-white/15 bg-gradient-to-b from-slate-900 to-black p-3"
                    style={{ boxShadow: `inset 0 0 40px -15px ${activeCase.accent}` }}
                  >
                    <div className="flex items-center justify-between text-[10px] font-mono">
                      <span className="rounded bg-black/70 px-2 py-0.5 text-white">{activeCase.aspect}</span>
                      <span
                        className="rounded px-2 py-0.5 font-semibold text-black"
                        style={{ backgroundColor: activeCase.accent }}
                      >
                        {activeCase.score}
                      </span>
                    </div>

                    {/* Visual Layout Blocks */}
                    <div className="my-auto space-y-2 py-2">
                      <div className="flex h-28 items-center justify-center rounded-xl border border-white/10 bg-white/5 text-center text-xs font-medium text-slate-300 px-2">
                        {activeCase.layout}
                      </div>
                      <div className="rounded-lg bg-black/80 px-2.5 py-2 text-center font-display text-xs font-extrabold uppercase tracking-wide text-white shadow">
                        <span style={{ color: activeCase.accent }}>{activeCase.hook.split(" ").slice(0, 2).join(" ")}</span>{" "}
                        {activeCase.hook.split(" ").slice(2).join(" ")}
                      </div>
                    </div>

                    {/* Waveform EQ */}
                    <div className="flex h-7 items-end justify-center gap-1">
                      {[0.4, 0.9, 0.6, 1, 0.5, 0.85, 0.7, 0.95, 0.45, 0.8, 0.6, 0.9].map((h, i) => (
                        <span
                          key={i}
                          className="eq-bar w-1.5 rounded-full"
                          style={{
                            height: `${h * 100}%`,
                            backgroundColor: activeCase.accent,
                            animationDelay: `${i * 0.09}s`,
                          }}
                        />
                      ))}
                    </div>
                  </div>
                </div>

                {/* Metadata + Controls Telemetry */}
                <div className="flex flex-col justify-between space-y-4 sm:col-span-7">
                  <div>
                    <div className="text-xs font-mono uppercase tracking-wider text-slate-400">
                      Active Content Profile
                    </div>
                    <h3 className="mt-1 font-display text-xl font-bold text-white">{activeCase.label}</h3>
                    <p className="mt-2 text-sm leading-relaxed text-slate-300">{activeCase.desc}</p>
                  </div>

                  <div className="space-y-2 rounded-2xl border border-white/10 bg-black/40 p-3.5 text-xs">
                    <div className="flex justify-between">
                      <span className="text-slate-400">Auto Layout</span>
                      <span className="font-mono text-white">{activeCase.layout}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-400">Caption Preset</span>
                      <span className="font-mono text-cyan-300">{activeCase.captionStyle}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-400">Exports Included</span>
                      <span className="font-mono text-emerald-300">MP4 · Clean · SRT · VTT</span>
                    </div>
                  </div>

                  <Link
                    href={`/signup?preset=${activeCase.id}`}
                    className="inline-flex items-center justify-center gap-2 rounded-xl border border-white/15 bg-white/10 px-4 py-2.5 text-xs font-semibold text-white transition hover:bg-white/20"
                  >
                    Use {activeCase.label} Template <ArrowRight className="h-3.5 w-3.5" />
                  </Link>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ScrollTrigger Pipeline Section */}
      <section id="pipeline" className="relative mx-auto max-w-6xl px-6 py-24">
        <div className="text-center">
          <span className="text-xs font-mono uppercase tracking-widest text-cyan-300">End-to-End Architecture</span>
          <h2 className="mt-3 font-display text-3xl font-bold text-white sm:text-5xl">
            From raw footage to scheduled growth — in 5 automated stages.
          </h2>
        </div>

        <div className="relative mt-16 pl-6 sm:pl-10">
          <div className="absolute left-2 top-2 bottom-2 w-0.5 bg-white/10 sm:left-4">
            <div className="pipeline-progress h-full w-full origin-top scale-y-0 bg-gradient-to-b from-[#ff3d7f] via-violet-500 to-cyan-400" />
          </div>

          <div className="space-y-8">
            {PIPELINE_STEPS.map((st) => {
              const Icon = st.icon;
              return (
                <div key={st.num} className="pipeline-card glass-card relative rounded-2xl p-6 sm:p-7">
                  <div className="flex flex-wrap items-start justify-between gap-4">
                    <div className="flex items-start gap-4">
                      <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-white/10 text-[#ff3d7f]">
                        <Icon className="h-6 w-6" />
                      </div>
                      <div>
                        <div className="flex items-center gap-3">
                          <span className="font-mono text-xs text-slate-400">STAGE {st.num}</span>
                          <span className="rounded-full border border-cyan-400/30 bg-cyan-400/10 px-2.5 py-0.5 text-[11px] font-medium text-cyan-300">
                            {st.tag}
                          </span>
                        </div>
                        <h3 className="mt-1 font-display text-xl font-bold text-white">{st.title}</h3>
                        <p className="mt-2 max-w-2xl text-sm leading-relaxed text-slate-300">{st.desc}</p>
                      </div>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* Multi-Niche Use Cases Grid */}
      <section id="use-cases" className="mx-auto max-w-7xl px-6 py-24">
        <div className="flex flex-col justify-between gap-4 md:flex-row md:items-end">
          <div>
            <span className="text-xs font-mono uppercase tracking-widest text-[#ff79a6]">7 Starter Content Profiles</span>
            <h2 className="mt-2 font-display text-3xl font-bold text-white sm:text-4xl">
              Built for every creator, team, and niche.
            </h2>
          </div>
          <p className="max-w-md text-sm text-slate-400">
            Clone any preset or author custom profiles with your own detection keywords, LLM prompts, caption typography, and brand colors.
          </p>
        </div>

        <div className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {[
            { icon: Gamepad2, title: "Gaming & Esports", desc: "Face-cam detection, acoustic peak & chat/heatmap scoring for Twitch, Kick & YouTube VODs." },
            { icon: Mic, title: "Podcasts & Interviews", desc: "Dual-speaker vertical split, topic segmentation, and quote-driven SEO metadata." },
            { icon: GraduationCap, title: "Education & Courses", desc: "Extract step-by-step explanations with Screen+PiP framing, SRT/VTT & clean exports." },
            { icon: Cpu, title: "SaaS & Product Demos", desc: "Turn webinars and walkthroughs into crisp 16:9 / 4:5 LinkedIn & X feature spotlights." },
            { icon: Newspaper, title: "News & Finance", desc: "Talking-head auto-reframe with urgent neon captions and brand-safety verification." },
            { icon: Trophy, title: "Sports, IRL & UGC", desc: "High-action vertical framing, A/B title hooks, and multi-platform calendar publishing." },
          ].map((item) => {
            const Icon = item.icon;
            return (
              <div
                key={item.title}
                className="niche-card glass-card group rounded-2xl p-6 transition hover:-translate-y-1 hover:border-[#ff3d7f]/40"
              >
                <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-[#ff3d7f]/15 text-[#ff5c93] transition group-hover:bg-[#ff3d7f] group-hover:text-white">
                  <Icon className="h-5 w-5" />
                </div>
                <h3 className="mt-4 font-display text-lg font-bold text-white">{item.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-slate-300">{item.desc}</p>
              </div>
            );
          })}
        </div>
      </section>

      {/* Interactive ROI / Studio Calculator + Collaboration Highlights */}
      <section id="studio" className="mx-auto max-w-7xl px-6 py-20">
        <div className="glass-card grid gap-10 rounded-3xl p-8 lg:grid-cols-12 lg:p-12">
          <div className="lg:col-span-6">
            <span className="text-xs font-mono uppercase tracking-widest text-emerald-300">Production Scale</span>
            <h2 className="mt-2 font-display text-3xl font-bold text-white">
              Calculate your weekly studio output.
            </h2>
            <p className="mt-3 text-sm leading-relaxed text-slate-300">
              Slide your weekly raw footage hours to estimate how many ready-to-publish short clips and manual editing hours ClipForge saves your team.
            </p>

            <div className="mt-8 space-y-5">
              <div>
                <div className="flex justify-between text-sm font-medium">
                  <span className="text-slate-300">Raw video / stream hours per week</span>
                  <span className="font-mono text-cyan-300">{hoursPerWeek} hrs / wk</span>
                </div>
                <input
                  type="range"
                  min={1}
                  max={40}
                  value={hoursPerWeek}
                  onChange={(e) => setHoursPerWeek(Number(e.target.value))}
                  className="mt-3 w-full accent-[#ff3d7f]"
                />
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div className="rounded-2xl border border-white/10 bg-black/40 p-4">
                  <div className="text-xs text-slate-400">Clips Generated / Week</div>
                  <div className="mt-1 font-display text-3xl font-bold text-white">{estimatedClips}</div>
                </div>
                <div className="rounded-2xl border border-white/10 bg-black/40 p-4">
                  <div className="text-xs text-slate-400">Editing Hours Saved</div>
                  <div className="mt-1 font-display text-3xl font-bold text-emerald-400">{hoursSaved} hrs</div>
                </div>
              </div>
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2 lg:col-span-6">
            {[
              { icon: Users, title: "Multi-User Workspaces", desc: "Owner, Admin, Editor, Reviewer & Viewer roles with full audit logs." },
              { icon: ShieldCheck, title: "Client Review Portal", desc: "Share zero-login review links for timestamped feedback & 1-click approvals." },
              { icon: Globe, title: "Webhooks & REST API", desc: "Connect Zapier, n8n, or custom pipelines with signed HMAC webhooks." },
              { icon: Sparkles, title: "BYOK or Credits", desc: "Use built-in AI credits or plug in your own encrypted Gemini/Claude keys." },
            ].map((b) => {
              const Icon = b.icon;
              return (
                <div key={b.title} className="rounded-2xl border border-white/10 bg-white/[0.03] p-5">
                  <Icon className="h-5 w-5 text-cyan-300" />
                  <h3 className="mt-3 font-display text-base font-bold text-white">{b.title}</h3>
                  <p className="mt-1.5 text-xs leading-relaxed text-slate-400">{b.desc}</p>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* Pricing Section */}
      <section id="pricing" className="mx-auto max-w-7xl px-6 py-24">
        <div className="text-center">
          <span className="text-xs font-mono uppercase tracking-widest text-[#ff79a6]">Transparent Plans</span>
          <h2 className="mt-2 font-display text-3xl font-bold text-white sm:text-4xl">
            Start free, scale with your studio.
          </h2>
          <div className="mt-6 inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/5 p-1 text-xs font-semibold">
            <button
              onClick={() => setAnnualBilling(false)}
              className={`rounded-full px-4 py-1.5 transition ${!annualBilling ? "bg-white text-black" : "text-slate-300"}`}
            >
              Monthly
            </button>
            <button
              onClick={() => setAnnualBilling(true)}
              className={`rounded-full px-4 py-1.5 transition ${annualBilling ? "bg-[#ff3d7f] text-white" : "text-slate-300"}`}
            >
              Annual (Save 20%)
            </button>
          </div>
        </div>

        <div className="mt-12 grid gap-6 md:grid-cols-2 lg:grid-cols-4">
          {[
            {
              name: "Starter Free",
              price: 0,
              desc: "Try the full AI clipping & editor pipeline.",
              features: ["100 AI credits / mo", "30 render minutes", "2 team seats", "1 social channel", "MP4 + SRT export"],
            },
            {
              name: "Creator",
              price: annualBilling ? 23 : 29,
              desc: "Solo creators posting daily Shorts & Reels.",
              features: ["1,500 AI credits / mo", "300 render minutes", "All 6 layouts & 4 ratios", "5 social channels", "AI thumbnails + A/B hooks"],
            },
            {
              name: "Pro Studio",
              price: annualBilling ? 63 : 79,
              popular: true,
              desc: "Growing channels, podcasts & production teams.",
              features: ["6,000 AI credits / mo", "1,200 render minutes", "10 team seats + client links", "Semantic prompt clipping", "15 social channels + calendar"],
            },
            {
              name: "Agency Scale",
              price: annualBilling ? 159 : 199,
              desc: "Multi-client agencies & automated networks.",
              features: ["20,000 AI credits / mo", "4,000 render minutes", "50 team seats + audit logs", "100 social channels", "REST API + signed webhooks"],
            },
          ].map((plan) => (
            <div
              key={plan.name}
              className={`pricing-card glass-card flex flex-col justify-between rounded-2xl p-6 ${
                plan.popular ? "border-[#ff3d7f]/60 ring-1 ring-[#ff3d7f]/40" : ""
              }`}
            >
              <div>
                <div className="flex items-center justify-between">
                  <h3 className="font-display text-lg font-bold text-white">{plan.name}</h3>
                  {plan.popular && (
                    <span className="rounded-full bg-[#ff3d7f]/20 px-2.5 py-0.5 text-[10px] font-bold uppercase text-[#ff79a6]">
                      Popular
                    </span>
                  )}
                </div>
                <div className="mt-4 flex items-baseline gap-1">
                  <span className="font-display text-4xl font-bold text-white">${plan.price}</span>
                  <span className="text-xs text-slate-400">/month</span>
                </div>
                <p className="mt-2 text-xs text-slate-400">{plan.desc}</p>
                <ul className="mt-6 space-y-2.5 text-sm text-slate-200">
                  {plan.features.map((f) => (
                    <li key={f} className="flex items-center gap-2">
                      <Check className="h-4 w-4 shrink-0 text-emerald-400" />
                      <span>{f}</span>
                    </li>
                  ))}
                </ul>
              </div>
              <Link
                href="/signup"
                className={`mt-8 block rounded-xl py-2.5 text-center text-sm font-semibold transition ${
                  plan.popular
                    ? "bg-[#ff3d7f] text-white hover:bg-[#ff5690]"
                    : "border border-white/15 bg-white/5 text-white hover:bg-white/10"
                }`}
              >
                Get Started
              </Link>
            </div>
          ))}
        </div>
      </section>

      {/* FAQ Accordion */}
      <section id="faq" className="mx-auto max-w-3xl px-6 py-20">
        <h2 className="text-center font-display text-3xl font-bold text-white">Frequently Asked Questions</h2>
        <div className="mt-10 space-y-3">
          {FAQS.map((item, i) => {
            const isOpen = openFaq === i;
            return (
              <div key={item.q} className="glass-card rounded-2xl">
                <button
                  onClick={() => setOpenFaq(isOpen ? null : i)}
                  className="flex w-full items-center justify-between px-6 py-4 text-left font-display text-base font-semibold text-white"
                >
                  <span>{item.q}</span>
                  <ChevronDown className={`h-4 w-4 text-slate-400 transition ${isOpen ? "rotate-180" : ""}`} />
                </button>
                {isOpen && <div className="px-6 pb-5 text-sm leading-relaxed text-slate-300">{item.a}</div>}
              </div>
            );
          })}
        </div>
      </section>

      {/* Final Footer CTA */}
      <footer className="border-t border-white/10 bg-black/50 py-16">
        <div className="mx-auto flex max-w-7xl flex-col items-center justify-between gap-6 px-6 md:flex-row">
          <div>
            <div className="font-display text-2xl font-bold text-white">Ready to launch your AI clipping studio?</div>
            <p className="mt-1 text-sm text-slate-400">
              Create a free workspace in seconds — upload a video, pick any niche profile, and publish.
            </p>
          </div>
          <div className="flex items-center gap-3">
            <Link
              href="/login"
              className="rounded-xl border border-white/15 px-5 py-3 text-sm font-semibold text-white hover:bg-white/5"
            >
              Sign In
            </Link>
            <Link
              href="/signup"
              className="glow-coral rounded-xl bg-[#ff3d7f] px-6 py-3 text-sm font-semibold text-white hover:bg-[#ff5690]"
            >
              Create Free Workspace
            </Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
