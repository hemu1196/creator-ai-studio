"use client";

import { useState, useRef } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import {
  Sparkles, ArrowRight, Video, Wand2, Download,
  Layers, CheckCircle2, Zap, Palette, Upload, Shield, Play, AlertCircle
} from "lucide-react";
import { safeFetch } from "@/lib/api";

export default function Home() {
  const router = useRouter();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);

  const handleFileDrop = async (file: File) => {
    setIsUploading(true);
    setUploadError(null);

    const formData = new FormData();
    formData.append("file", file);
    formData.append("title", file.name.replace(/\.[^/.]+$/, "").replace(/[-_]/g, " "));
    formData.append("template_name", "Podcast Shorts");
    formData.append("target_shorts_count", "5");
    formData.append("min_duration", "75.0");
    formData.append("max_duration", "90.0");
    formData.append("language", "auto");
    formData.append("caption_language", "same");
    formData.append("transcription_model", "base");

    try {
      const res = await safeFetch("/api/upload", {
        method: "POST",
        body: formData,
      }, 120000);

      if (!res.ok) {
        throw new Error(res.error || "Upload failed");
      }

      router.push(`/projects/${res.data.project_id}/processing`);
    } catch (err: any) {
      setUploadError(err.message || "Failed to process video");
      setIsUploading(false);
    }
  };

  const steps = [
    {
      num: "01",
      title: "Upload Long Video",
      desc: "Drop MP4, MOV, or MKV files up to 2GB. Analyzed securely on your local hardware.",
      icon: Video,
      gradient: "from-blue-500 to-indigo-600"
    },
    {
      num: "02",
      title: "AI Highlight Detection",
      desc: "Local Whisper generates word timestamps; AI extracts the top 75–90s high-retention moments.",
      icon: Wand2,
      gradient: "from-purple-500 to-pink-600"
    },
    {
      num: "03",
      title: "Branding & Captions",
      desc: "Apply your logo, @handle watermark, 3×3 positioning, and animated karaoke captions.",
      icon: Palette,
      gradient: "from-pink-500 to-rose-600"
    },
    {
      num: "04",
      title: "Download Full HD",
      desc: "Export crystal-clear 1080×1920 MP4 Shorts individually or in a single ZIP batch.",
      icon: Download,
      gradient: "from-emerald-500 to-teal-600"
    }
  ];

  const templates = [
    { name: "Podcast Shorts", badge: "Conversational", color: "bg-indigo-500/10 text-indigo-400 border-indigo-500/20" },
    { name: "Educational Shorts", badge: "Tutorials", color: "bg-blue-500/10 text-blue-400 border-blue-500/20" },
    { name: "Interview Highlights", badge: "Key Wisdom", color: "bg-purple-500/10 text-purple-400 border-purple-500/20" },
    { name: "Storytelling", badge: "Narrative Arc", color: "bg-pink-500/10 text-pink-400 border-pink-500/20" },
    { name: "Tech Tutorials", badge: "Code & Build", color: "bg-cyan-500/10 text-cyan-400 border-cyan-500/20" },
    { name: "Motivational", badge: "Mindset", color: "bg-amber-500/10 text-amber-400 border-amber-500/20" },
    { name: "Gaming Highlights", badge: "Action Clutches", color: "bg-emerald-500/10 text-emerald-400 border-emerald-500/20" },
  ];

  return (
    <div className="relative overflow-hidden">
      {/* Subtle Glow Backdrop */}
      <div className="pointer-events-none absolute -top-40 left-1/2 -z-10 h-[500px] w-[900px] -translate-x-1/2 rounded-full bg-gradient-to-tr from-indigo-600/15 via-purple-600/15 to-pink-600/15 blur-[140px]" />

      {/* Hero Section */}
      <section className="relative px-4 pt-16 pb-12 sm:px-6 lg:px-8">
        <div className="mx-auto max-w-4xl text-center">
          {/* Top Pill */}
          <div className="inline-flex items-center gap-2 rounded-full border border-indigo-500/30 bg-indigo-500/10 px-4 py-1.5 text-xs font-semibold text-indigo-300 backdrop-blur-md mb-6">
            <Sparkles className="h-3.5 w-3.5 text-indigo-400" />
            <span>Local AI Video Clipping Engine • 100% Free & Unlimited</span>
          </div>

          <h1 className="text-4xl font-extrabold tracking-tight text-white sm:text-6xl sm:leading-[1.15]">
            Turn Long Videos Into <br />
            <span className="gradient-text">Viral 75–90s Shorts</span>
          </h1>

          <p className="mx-auto mt-6 max-w-2xl text-base text-gray-300 sm:text-lg leading-relaxed">
            Automatically find viral moments, convert landscape footage to 9:16 vertical,
            burn synchronized animated captions, and add your custom creator watermark.
          </p>

          {/* Quick CTA Buttons */}
          <div className="mt-8 flex flex-wrap items-center justify-center gap-4">
            <Link
              href="/studio/new"
              className="btn-primary"
            >
              <Zap className="h-4 w-4" />
              <span>Create Shorts Now</span>
              <ArrowRight className="h-4 w-4" />
            </Link>

            <Link
              href="/dashboard"
              className="btn-secondary"
            >
              <span>View Projects</span>
            </Link>
          </div>

          {/* Value Badges */}
          <div className="mt-10 flex flex-wrap items-center justify-center gap-6 text-xs text-gray-400">
            <div className="flex items-center gap-1.5">
              <CheckCircle2 className="h-4 w-4 text-emerald-400" />
              <span>No Cloud API Fees</span>
            </div>
            <div className="flex items-center gap-1.5">
              <CheckCircle2 className="h-4 w-4 text-emerald-400" />
              <span>Zero Forced Watermarks</span>
            </div>
            <div className="flex items-center gap-1.5">
              <CheckCircle2 className="h-4 w-4 text-emerald-400" />
              <span>1080p Full HD MP4</span>
            </div>
            <div className="flex items-center gap-1.5">
              <CheckCircle2 className="h-4 w-4 text-emerald-400" />
              <span>Local Whisper Transcription</span>
            </div>
          </div>
        </div>

        {/* Hero Interactive Drag & Drop Card */}
        <div className="mx-auto mt-12 max-w-2xl">
          <div
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              if (e.dataTransfer.files?.[0]) handleFileDrop(e.dataTransfer.files[0]);
            }}
            onClick={() => fileInputRef.current?.click()}
            className="saas-card relative cursor-pointer overflow-hidden rounded-2xl border-2 border-dashed border-indigo-500/30 p-8 sm:p-10 text-center transition-all hover:border-indigo-400 hover:shadow-2xl hover:shadow-indigo-500/10"
          >
            <input
              ref={fileInputRef}
              type="file"
              accept="video/mp4,video/quicktime,video/x-matroska,video/webm"
              className="hidden"
              onChange={(e) => e.target.files?.[0] && handleFileDrop(e.target.files[0])}
            />

            {isUploading ? (
              <div className="flex flex-col items-center justify-center py-6">
                <div className="h-10 w-10 animate-spin rounded-full border-3 border-indigo-500 border-t-transparent" />
                <p className="mt-4 text-sm font-semibold text-white">Uploading & Queuing Video...</p>
                <p className="mt-1 text-xs text-gray-400">Starting local Whisper transcription</p>
              </div>
            ) : (
              <div className="flex flex-col items-center justify-center">
                <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-indigo-500/10 text-indigo-400 ring-1 ring-indigo-500/30 mb-4 shadow-inner">
                  <Upload className="h-8 w-8" />
                </div>
                <h3 className="text-lg font-bold text-white">
                  Drop Your Video Here to Start
                </h3>
                <p className="mt-1 text-xs text-gray-400">
                  Supports MP4, MOV, or MKV up to 2GB • Fast Local Processing
                </p>
                <div className="mt-5 inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2 text-xs font-bold text-white shadow-md hover:bg-indigo-500 transition">
                  <Video className="h-3.5 w-3.5" />
                  <span>Choose Video File</span>
                </div>
              </div>
            )}
          </div>

          {uploadError && (
            <div className="mt-3 rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-center text-xs text-red-300">
              {uploadError}
            </div>
          )}
        </div>
      </section>

      {/* 4-Step Creation Workflow */}
      <section className="border-t border-white/5 bg-[#0a0c13] py-20 px-4 sm:px-6 lg:px-8">
        <div className="mx-auto max-w-6xl">
          <div className="text-center">
            <h2 className="text-2xl font-bold tracking-tight text-white sm:text-3xl">
              Simple 4-Step Creation Workflow
            </h2>
            <p className="mt-2 text-sm text-gray-400">
              From raw long video to published shorts in minutes.
            </p>
          </div>

          <div className="mt-12 grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {steps.map((st) => {
              const Icon = st.icon;
              return (
                <div
                  key={st.num}
                  className="saas-card relative rounded-2xl p-6 flex flex-col justify-between"
                >
                  <div>
                    <div className={`inline-flex h-12 w-12 items-center justify-center rounded-xl bg-gradient-to-tr ${st.gradient} text-white shadow-md mb-4`}>
                      <Icon className="h-6 w-6" />
                    </div>
                    <span className="absolute top-6 right-6 text-2xl font-black text-white/10 select-none">
                      {st.num}
                    </span>
                    <h3 className="text-base font-bold text-white">{st.title}</h3>
                    <p className="mt-2 text-xs leading-relaxed text-gray-400">{st.desc}</p>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* Creator Templates Showcase */}
      <section className="py-20 px-4 sm:px-6 lg:px-8">
        <div className="mx-auto max-w-6xl">
          <div className="flex flex-col items-start justify-between gap-4 md:flex-row md:items-center">
            <div>
              <h2 className="text-2xl font-bold text-white sm:text-3xl">
                Ready-to-Use Creator Templates
              </h2>
              <p className="mt-1 text-sm text-gray-400">
                Tailored framing, caption styles, and highlight scoring for your niche.
              </p>
            </div>
            <Link
              href="/studio/new"
              className="text-xs font-semibold text-indigo-400 hover:text-indigo-300 no-underline"
            >
              Explore all templates →
            </Link>
          </div>

          <div className="mt-8 flex flex-wrap gap-3">
            {templates.map((tpl) => (
              <div
                key={tpl.name}
                className="saas-card flex items-center gap-2.5 rounded-xl px-4 py-2.5 text-xs"
              >
                <span className="font-semibold text-white">{tpl.name}</span>
                <span className={`rounded-full border px-2 py-0.5 text-[10px] font-medium ${tpl.color}`}>
                  {tpl.badge}
                </span>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Watermark Spotlight */}
      <section className="border-t border-white/5 bg-gradient-to-b from-[#0e101a] to-[#090a10] py-20 px-4 sm:px-6 lg:px-8">
        <div className="mx-auto max-w-6xl">
          <div className="grid grid-cols-1 items-center gap-12 lg:grid-cols-2">
            <div>
              <div className="inline-flex items-center gap-1.5 rounded-full border border-pink-500/30 bg-pink-500/10 px-3.5 py-1 text-xs font-semibold text-pink-400 mb-4">
                <Palette className="h-3.5 w-3.5" />
                <span>Custom Watermark Studio</span>
              </div>
              <h2 className="text-3xl font-extrabold text-white sm:text-4xl">
                Protect Your Content With <br />
                <span className="gradient-pink">Your Personal Brand</span>
              </h2>
              <p className="mt-4 text-sm text-gray-300 leading-relaxed">
                Add transparent PNG logos, handles (@ChannelName), or combined watermarks.
                Position them anywhere on a 3×3 matrix with customizable opacity, font, color,
                and precise timing (entire video, intro only, or custom seconds).
              </p>

              <div className="mt-6 space-y-3 text-xs text-gray-300">
                <div className="flex items-center gap-2">
                  <CheckCircle2 className="h-4 w-4 text-pink-400" />
                  <span>Save Brand Kits and apply to all Shorts in 1 click</span>
                </div>
                <div className="flex items-center gap-2">
                  <CheckCircle2 className="h-4 w-4 text-pink-400" />
                  <span>3×3 positioning + advanced X/Y coordinate control</span>
                </div>
                <div className="flex items-center gap-2">
                  <CheckCircle2 className="h-4 w-4 text-pink-400" />
                  <span>Transparent PNG & safe SVG logo validation</span>
                </div>
              </div>

              <div className="mt-8">
                <Link
                  href="/brand-kit"
                  className="btn-secondary"
                >
                  <Palette className="h-4 w-4 text-pink-400" />
                  <span>Open Brand Kit Studio</span>
                </Link>
              </div>
            </div>

            {/* Visual 9:16 Mockup */}
            <div className="saas-card rounded-2xl p-6 shadow-2xl flex justify-center">
              <div className="relative aspect-[9/16] w-full max-w-[260px] overflow-hidden rounded-xl border border-white/20 bg-gradient-to-b from-indigo-950 via-slate-900 to-black p-4 flex flex-col justify-between">
                {/* Simulated Watermark */}
                <div className="flex justify-end">
                  <div className="flex items-center gap-1.5 rounded-full bg-black/70 px-3 py-1 text-[11px] font-bold text-white border border-white/20">
                    <Sparkles className="h-3 w-3 text-pink-400" />
                    <span>@CreatorStudio</span>
                  </div>
                </div>

                {/* Simulated Captions */}
                <div className="rounded-xl bg-black/75 p-3 text-center border border-white/10">
                  <p className="text-xs font-bold text-white leading-snug">
                    "The secret to <span className="text-yellow-300 underline font-extrabold">retention</span> is consistent hooks!"
                  </p>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* FAQ Section */}
      <section className="border-t border-white/5 py-20 px-4 sm:px-6 lg:px-8">
        <div className="mx-auto max-w-4xl">
          <h2 className="text-2xl font-bold text-center text-white sm:text-3xl">
            Frequently Asked Questions
          </h2>
          <div className="mt-10 space-y-4">
            <div className="saas-card rounded-xl p-5">
              <h3 className="text-sm font-bold text-white">Does Creator AI Studio require paid APIs or subscriptions?</h3>
              <p className="mt-2 text-xs text-gray-400 leading-relaxed">
                No. All speech-to-text transcription, highlight detection, vertical reframing, and Full HD MP4 rendering runs 100% locally on your machine with Whisper and FFmpeg.
              </p>
            </div>
            <div className="saas-card rounded-xl p-5">
              <h3 className="text-sm font-bold text-white">How many Shorts does it generate?</h3>
              <p className="mt-2 text-xs text-gray-400 leading-relaxed">
                You can select between 1 and 7 Shorts. If your video does not have enough distinct content, the AI generates fewer quality clips rather than duplicating or fabricating content.
              </p>
            </div>
            <div className="saas-card rounded-xl p-5">
              <h3 className="text-sm font-bold text-white">Can I download Shorts in bulk?</h3>
              <p className="mt-2 text-xs text-gray-400 leading-relaxed">
                Yes! You can render clips individually or use "Render All Clips" and download the complete batch in a single high-quality ZIP archive.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-white/5 py-8 text-center text-xs text-gray-500">
        <p>Creator AI Studio V2 • Built for Content Creators • 100% Local & Private</p>
      </footer>
    </div>
  );
}
