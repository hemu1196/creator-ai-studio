"use client";

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import {
  Sparkles, Download, Edit3, Play, Search, Video, CheckCircle,
  Archive, Palette, ArrowLeft, Layers, RefreshCw, Zap, Clock
} from "lucide-react";

export default function ClipResultsPage() {
  const { id } = useParams() as { id: string };
  const router = useRouter();

  const [project, setProject] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState("");
  const [isSearching, setIsSearching] = useState(false);
  const [brandKits, setBrandKits] = useState<any[]>([]);
  const [selectedBrandKitId, setSelectedBrandKitId] = useState("");
  const [batchActionMsg, setBatchActionMsg] = useState<string | null>(null);

  const fetchProject = async () => {
    try {
      const res = await fetch(`/api/projects/${id}`);
      if (!res.ok) throw new Error("Failed to load project.");
      const data = await res.json();
      setProject(data);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchProject();
    fetch("/api/brand-kits")
      .then((res) => res.json())
      .then((data) => {
        if (Array.isArray(data)) {
          setBrandKits(data);
          const def = data.find((k) => k.is_default);
          if (def) setSelectedBrandKitId(def.id);
        }
      })
      .catch(console.error);

    // Auto refresh status if any clips are currently rendering
    const interval = setInterval(() => {
      fetch(`/api/projects/${id}`)
        .then((r) => r.json())
        .then((d) => setProject(d))
        .catch(() => {});
    }, 3000);

    return () => clearInterval(interval);
  }, [id]);

  const handleSmartSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!searchQuery.trim()) return;

    setIsSearching(true);
    try {
      const formData = new FormData();
      formData.append("query", searchQuery);
      const res = await fetch(`/api/projects/${id}/search`, {
        method: "POST",
        body: formData,
      });
      const data = await res.json();
      if (data.highlights && data.highlights.length > 0) {
        setBatchActionMsg(`Smart Search identified ${data.highlights.length} matching moments!`);
      }
    } catch (err) {
      console.error(err);
    } finally {
      setIsSearching(false);
    }
  };

  const handleApplyBrandKit = async () => {
    if (!selectedBrandKitId) return;
    try {
      const res = await fetch(`/api/projects/${id}/apply-brand-kit`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ brand_kit_id: selectedBrandKitId, apply_to_all_clips: true }),
      });
      const data = await res.json();
      setBatchActionMsg(data.message);
      fetchProject();
      setTimeout(() => setBatchActionMsg(null), 4000);
    } catch (err) {
      console.error(err);
    }
  };

  const handleRenderAll = async () => {
    try {
      const res = await fetch(`/api/projects/${id}/render-all`, { method: "POST" });
      const data = await res.json();
      setBatchActionMsg(data.message);
      fetchProject();
      setTimeout(() => setBatchActionMsg(null), 4000);
    } catch (err) {
      console.error(err);
    }
  };

  const handleRenderSingle = async (clipId: string) => {
    try {
      await fetch(`/api/clips/${clipId}/render`, { method: "POST" });
      fetchProject();
    } catch (err) {
      console.error(err);
    }
  };

  if (loading) {
    return (
      <div className="flex min-h-[60vh] items-center justify-center">
        <div className="h-8 w-8 animate-spin rounded-full border-2 border-indigo-500 border-t-transparent" />
      </div>
    );
  }

  const clips = project?.clips || [];
  const anyRendered = clips.some((c: any) => c.status === "rendered");

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
      {/* Back button & Title */}
      <div className="flex flex-col justify-between gap-4 border-b border-white/10 pb-6 sm:flex-row sm:items-center">
        <div>
          <Link
            href="/dashboard"
            className="inline-flex items-center gap-1.5 text-xs text-gray-400 hover:text-white mb-2"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            <span>Back to Dashboard</span>
          </Link>
          <h1 className="text-2xl font-bold tracking-tight text-white sm:text-3xl">
            {project?.title}
          </h1>
          <p className="mt-1 text-xs text-gray-400">
            Source: {project?.source_filename} • {Math.floor((project?.duration || 0) / 60)}m {Math.floor((project?.duration || 0) % 60)}s • {clips.length} Suggested Shorts
          </p>
        </div>

        {/* Batch Actions Bar */}
        <div className="flex flex-wrap items-center gap-2.5">
          {brandKits.length > 0 && (
            <div className="flex items-center gap-2 rounded-xl border border-white/10 bg-white/5 p-1">
              <select
                value={selectedBrandKitId}
                onChange={(e) => setSelectedBrandKitId(e.target.value)}
                className="rounded-lg bg-[#161822] px-2.5 py-1.5 text-xs text-white"
              >
                {brandKits.map((bk) => (
                  <option key={bk.id} value={bk.id}>
                    {bk.name}
                  </option>
                ))}
              </select>
              <button
                type="button"
                onClick={handleApplyBrandKit}
                className="flex items-center gap-1 rounded-lg bg-pink-600/80 px-2.5 py-1.5 text-xs font-semibold text-white hover:bg-pink-600"
              >
                <Palette className="h-3.5 w-3.5" />
                <span>Apply to All</span>
              </button>
            </div>
          )}

          <button
            type="button"
            onClick={handleRenderAll}
            className="flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white shadow-md hover:bg-indigo-500"
          >
            <Zap className="h-4 w-4" />
            <span>Render All Clips</span>
          </button>

          {anyRendered && (
            <a
              href={`/api/projects/${id}/export-zip`}
              download
              className="flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-emerald-500 to-teal-600 px-4 py-2 text-xs font-bold text-white shadow-lg shadow-emerald-500/20 hover:opacity-95"
            >
              <Archive className="h-4 w-4" />
              <span>Download All as ZIP</span>
            </a>
          )}
        </div>
      </div>

      {batchActionMsg && (
        <div className="mt-4 flex items-center gap-2 rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs text-emerald-300">
          <CheckCircle className="h-4 w-4 shrink-0" />
          <span>{batchActionMsg}</span>
        </div>
      )}

      {/* Smart Clip Search Bar */}
      <div className="mt-6 glass-card rounded-2xl p-4">
        <form onSubmit={handleSmartSearch} className="flex flex-col gap-3 sm:flex-row sm:items-center">
          <div className="relative flex-1">
            <Search className="absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-gray-400" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Smart Search: 'find funniest moments', 'tech explanation', 'inspiring story'..."
              className="w-full rounded-xl border border-white/10 bg-white/5 pl-10 pr-4 py-2 text-xs text-white placeholder-gray-400 focus:border-indigo-500 focus:outline-none"
            />
          </div>
          <button
            type="submit"
            disabled={isSearching}
            className="inline-flex items-center justify-center gap-1.5 rounded-xl bg-white/10 px-4 py-2 text-xs font-semibold text-white transition hover:bg-white/20"
          >
            <Sparkles className="h-3.5 w-3.5 text-indigo-400" />
            <span>{isSearching ? "Searching..." : "Smart Find"}</span>
          </button>
        </form>
      </div>

      {/* Suggested Clips Grid */}
      <div className="mt-8 grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3">
        {clips.map((clip: any, idx: number) => {
          const isRendered = clip.status === "rendered" && clip.rendered_video_path;
          const isRendering = clip.status === "rendering";

          return (
            <div
              key={clip.id}
              className="glass-card flex flex-col justify-between overflow-hidden rounded-2xl border border-white/10 transition hover:border-indigo-500/40"
            >
              <div>
                {/* 9:16 Video Preview Frame */}
                <div className="relative aspect-[9/16] w-full overflow-hidden bg-black">
                  {isRendered ? (
                    <video
                      src={`/storage/renders/${clip.id}.mp4`}
                      controls
                      className="h-full w-full object-cover"
                    />
                  ) : (
                    <div className="relative h-full w-full">
                      {clip.thumbnail_path && (
                        <img
                          src={`/storage/thumbnails/${clip.thumbnail_path.split("/").pop()}`}
                          alt={clip.title}
                          className="h-full w-full object-cover opacity-80"
                        />
                      )}
                      {/* Watermark preview badge overlay */}
                      {clip.watermark_type !== "none" && (
                        <div className="absolute top-4 right-4 rounded-full bg-black/70 px-2.5 py-1 text-[10px] font-bold text-white border border-white/20 backdrop-blur-sm">
                          {clip.watermark_config?.text || "@Branding"}
                        </div>
                      )}
                      {/* Play overlay banner */}
                      <div className="absolute inset-0 flex flex-col items-center justify-center bg-black/30 p-4 text-center">
                        <span className="rounded-full bg-indigo-600/90 p-3 text-white shadow-lg backdrop-blur-md">
                          <Play className="h-6 w-6 fill-white" />
                        </span>
                        <span className="mt-3 text-xs font-bold text-white drop-shadow">
                          {clip.hook || "Highlight Moment"}
                        </span>
                      </div>
                    </div>
                  )}

                  {/* Top Status & Score Badges */}
                  <div className="absolute top-3 left-3 flex items-center gap-1.5">
                    <span className="rounded-lg bg-black/70 px-2 py-0.5 text-[11px] font-extrabold text-indigo-400 backdrop-blur-sm border border-indigo-500/30">
                      ★ {clip.score?.toFixed(0)}/100
                    </span>
                    <span className="rounded-lg bg-black/70 px-2 py-0.5 text-[10px] font-semibold text-gray-300 backdrop-blur-sm">
                      #{idx + 1}
                    </span>
                  </div>

                  {/* Duration Badge */}
                  <div className="absolute bottom-3 right-3 rounded-md bg-black/80 px-2 py-0.5 text-[11px] font-semibold text-white backdrop-blur-sm">
                    {Math.floor(clip.duration)}s ({clip.start_time.toFixed(0)}s–{clip.end_time.toFixed(0)}s)
                  </div>
                </div>

                {/* Content Details */}
                <div className="p-4">
                  <h3 className="text-sm font-bold text-white line-clamp-1">{clip.title}</h3>
                  <p className="mt-1 text-xs text-gray-400 line-clamp-2 leading-relaxed">
                    {clip.description}
                  </p>
                  <div className="mt-3 flex items-center gap-2 text-[10px] text-gray-500">
                    <span className="rounded bg-white/5 px-2 py-0.5">{clip.framing_style} crop</span>
                    <span className="rounded bg-white/5 px-2 py-0.5">{clip.caption_preset} captions</span>
                  </div>
                </div>
              </div>

              {/* Actions Footer */}
              <div className="border-t border-white/10 p-4 flex items-center gap-2">
                <Link
                  href={`/editor/${clip.id}`}
                  className="flex flex-1 items-center justify-center gap-1.5 rounded-xl border border-white/10 bg-white/5 py-2 text-xs font-semibold text-white hover:bg-white/10"
                >
                  <Edit3 className="h-3.5 w-3.5" />
                  <span>Customize</span>
                </Link>

                {isRendered ? (
                  <a
                    href={`/storage/renders/${clip.id}.mp4`}
                    download={`${clip.title.replace(/[^a-zA-Z0-9]/g, "_")}.mp4`}
                    className="flex flex-1 items-center justify-center gap-1.5 rounded-xl bg-emerald-600 py-2 text-xs font-bold text-white shadow hover:bg-emerald-500"
                  >
                    <Download className="h-3.5 w-3.5" />
                    <span>Download</span>
                  </a>
                ) : (
                  <button
                    type="button"
                    disabled={isRendering}
                    onClick={() => handleRenderSingle(clip.id)}
                    className="flex flex-1 items-center justify-center gap-1.5 rounded-xl bg-indigo-600 py-2 text-xs font-semibold text-white hover:bg-indigo-500 disabled:opacity-50"
                  >
                    {isRendering ? (
                      <>
                        <div className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-white border-t-transparent" />
                        <span>Rendering...</span>
                      </>
                    ) : (
                      <>
                        <Zap className="h-3.5 w-3.5" />
                        <span>Render 1080p</span>
                      </>
                    )}
                  </button>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
