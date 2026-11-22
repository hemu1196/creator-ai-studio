"use client";
import MediaActions from "@/components/MediaActions";
import RecoverableVideo from "@/components/RecoverableVideo";

import { downloadClip, downloadZip, mediaUrl } from "@/lib/api";

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import {
  Sparkles, Download, Edit3, Play, Search, Video, CheckCircle,
  Archive, Palette, ArrowLeft, Layers, RefreshCw, Zap, Clock,
  Globe, Settings2, X
} from "lucide-react";
import { api, safeFetch } from "@/lib/api";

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
  const [showRetranscribeModal, setShowRetranscribeModal] = useState(false);
  const [overrideLang, setOverrideLang] = useState("auto");
  const [overrideModel, setOverrideModel] = useState("base");
  const [isRetranscribing, setIsRetranscribing] = useState(false);

  const fetchProject = async () => {
    try {
      const res = await api.get(`/api/projects/${id}`);
      if (!res.ok) throw new Error(res.error || "Failed to load project.");
      setProject(res.data);
      if (res.data?.detected_language) {
        setOverrideLang(res.data.detected_language);
      }
      if (res.data?.transcription_model) {
        setOverrideModel(res.data.transcription_model);
      }
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleRetranscribe = async () => {
    setIsRetranscribing(true);
    try {
      const res = await api.post(`/api/projects/${id}/retranscribe`, {
        language: overrideLang,
        model_size: overrideModel,
      });
      if (res.ok) {
        setShowRetranscribeModal(false);
        router.push(`/projects/${id}/processing`);
      } else {
        setBatchActionMsg(res.error || "Failed to trigger retranscription.");
      }
    } catch (err: any) {
      setBatchActionMsg(err.message || "Failed to retranscribe.");
    } finally {
      setIsRetranscribing(false);
    }
  };

  useEffect(() => {
    fetchProject();
    api.get("/api/brand-kits")
      .then((res) => {
        if (res.ok && Array.isArray(res.data)) {
          setBrandKits(res.data);
          const def = res.data.find((k: any) => k.is_default);
          if (def) setSelectedBrandKitId(def.id);
        }
      })
      .catch(console.error);

    const interval = setInterval(() => {
      api.get(`/api/projects/${id}`)
        .then((res) => {
          if (res.ok && res.data) setProject(res.data);
        })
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
      const res = await safeFetch(`/api/projects/${id}/search`, {
        method: "POST",
        body: formData,
      });
      if (res.ok && res.data?.highlights && res.data.highlights.length > 0) {
        setBatchActionMsg(`Smart Search identified ${res.data.highlights.length} matching moments!`);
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
      const res = await api.post(`/api/projects/${id}/apply-brand-kit`, {
        brand_kit_id: selectedBrandKitId,
        apply_to_all_clips: true,
      });
      if (res.ok) {
        setBatchActionMsg(res.data?.message || "Brand Kit applied to all clips!");
        fetchProject();
        setTimeout(() => setBatchActionMsg(null), 4000);
      }
    } catch (err) {
      console.error(err);
    }
  };

  const handleRenderAll = async () => {
    try {
      const res = await api.post(`/api/projects/${id}/render-all`);
      if (res.ok) {
        setBatchActionMsg(res.data?.message || "Rendering batch initiated!");
        fetchProject();
        setTimeout(() => setBatchActionMsg(null), 4000);
      } else { setBatchActionMsg(res.error || "Unable to render. Review permissions and check disk space."); }
    } catch (err) {
      console.error(err);
    }
  };

  const handleRenderSingle = async (clipId: string) => {
    try {
      const result = await api.post(`/api/clips/${clipId}/render`);
      if (!result.ok) setBatchActionMsg(result.error || "Unable to render. Review project permissions first.");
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

  if (!project) return <div role="alert" className="p-8">Project could not be loaded. Check the local engine and project address. <a href="/dashboard">Return to projects</a></div>;
  const clips = project?.clips || [];
  const anyRendered = clips.some((c: any) => c.status === "rendered");

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
      <MediaActions project={project}/>
      <a className="saas-btn-secondary mb-5 inline-flex" href={`/copyright?project=${id}`}>Review copyright permissions</a>
      {/* Back button & Title */}
      <div className="flex flex-col justify-between gap-4 border-b border-white/10 pb-6 sm:flex-row sm:items-center">
        <div>
          <Link
            href="/dashboard"
            className="inline-flex items-center gap-1.5 text-xs text-gray-400 hover:text-white mb-2 no-underline"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            <span>Back to Dashboard</span>
          </Link>
          <h1 className="text-2xl font-bold tracking-tight text-white sm:text-3xl">
            {project?.title}
          </h1>
          <p className="mt-1 text-xs text-gray-400">
            Source: {project?.source_filename} • {Math.floor((project?.duration || 0) / 60)}m {Math.floor((project?.duration || 0) % 60)}s • {clips.length} {project?.creation_mode === "long" ? "suggested Shorts" : "editable video"}
          </p>
          <div className="mt-2.5 flex items-center gap-2 flex-wrap">
            <span className="inline-flex items-center gap-1 rounded-md border border-indigo-500/30 bg-indigo-500/10 px-2.5 py-0.5 text-[11px] font-semibold text-indigo-300">
              <Globe className="h-3 w-3" />
              <span>Language: {project?.detected_language ? `${project.detected_language.toUpperCase()} (Detected)` : project?.language?.toUpperCase() || "EN"}</span>
            </span>
            <span className="inline-flex items-center gap-1 rounded-md border border-purple-500/30 bg-purple-500/10 px-2 py-0.5 text-[11px] font-medium text-purple-300">
              Whisper {project?.transcription_model || "base"}
            </span>
            <button
              type="button"
              onClick={() => setShowRetranscribeModal(true)}
              className="inline-flex items-center gap-1 text-[11px] font-semibold text-gray-400 hover:text-indigo-400 underline decoration-indigo-500/40 transition"
            >
              <RefreshCw className="h-3 w-3" />
              <span>Override Language / Retranscribe</span>
            </button>
          </div>
        </div>

        {/* Batch Actions Bar */}
        <div className="flex flex-wrap items-center gap-2.5">
          {brandKits.length > 0 && (
            <div className="flex items-center gap-1.5 rounded-xl border border-white/10 bg-white/5 p-1">
              <select
                value={selectedBrandKitId}
                onChange={(e) => setSelectedBrandKitId(e.target.value)}
                className="rounded-lg bg-[#141724] px-2.5 py-1.5 text-xs text-white focus:outline-none"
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
                className="flex items-center gap-1 rounded-lg bg-pink-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-pink-500 transition"
              >
                <Palette className="h-3.5 w-3.5" />
                <span>Apply Brand</span>
              </button>
            </div>
          )}

          <button
            type="button"
            onClick={handleRenderAll}
            className="btn-primary"
          >
            <Zap className="h-4 w-4" />
            <span>Render All Clips</span>
          </button>

          {anyRendered && (
            <a
              href={mediaUrl(`/api/projects/${id}/export-zip`)}
              onClick={async event => {
                event.preventDefault();
                const link=event.currentTarget; link.textContent="Preparing ZIP…";
                try { await downloadZip(String(id)); }
                catch(error) { window.alert(error instanceof Error ? error.message : "ZIP export failed."); }
                finally { link.textContent="Download ZIP"; }
              }}
              download
              className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-emerald-500 to-teal-600 px-4 py-2.5 text-xs font-bold text-white shadow-lg shadow-emerald-500/20 hover:opacity-95 transition no-underline"
            >
              <Archive className="h-4 w-4" />
              <span>Download ZIP</span>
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
      <div className="mt-6 saas-card rounded-2xl p-4">
        <form onSubmit={handleSmartSearch} className="flex flex-col gap-3 sm:flex-row sm:items-center">
          <div className="relative flex-1">
            <Search className="absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-gray-400" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Smart Search: 'find funniest moments', 'tech explanation', 'inspiring story'..."
              className="w-full rounded-xl border border-white/10 bg-white/5 pl-10 pr-4 py-2.5 text-xs text-white placeholder-gray-400 focus:border-indigo-500 focus:outline-none"
            />
          </div>
          <button
            type="submit"
            disabled={isSearching}
            className="btn-secondary"
          >
            <Sparkles className="h-3.5 w-3.5 text-indigo-400" />
            <span>{isSearching ? "Searching..." : "Smart Find"}</span>
          </button>
        </form>
      </div>

      {/* Suggested Clips Grid */}
      <div className="mt-8 grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3">
        {clips.map((clip: any, idx: number) => {
          const isRendered = !!clip.rendered_url;
          const isRendering = clip.status === "rendering";

          return (
            <div
              key={clip.id}
              className="saas-card flex flex-col justify-between overflow-hidden rounded-2xl"
            >
              <div>
                {/* 9:16 Video Preview Frame */}
                <div className="relative aspect-[9/16] w-full overflow-hidden bg-black">
                  {isRendered ? (
                    <RecoverableVideo clipId={clip.id}
                      src={mediaUrl(clip.rendered_url)}
                      controls
                      className="h-full w-full object-cover"
                    />
                  ) : (
                    <div className="relative h-full w-full">
                      {clip.thumbnail_url && (
                        <img
                          src={mediaUrl(clip.thumbnail_url)}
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
                      {clip.creation_mode === "long" ? `★ ${clip.score?.toFixed(0)}/100` : "Creator-selected"}
                    </span>
                    <span className="rounded-lg bg-black/70 px-2 py-0.5 text-[10px] font-semibold text-gray-300 backdrop-blur-sm">
                      #{idx + 1}
                    </span>
                    <span className="rounded-lg bg-indigo-600/90 px-2 py-0.5 text-[10px] font-bold text-white uppercase backdrop-blur-sm">
                      {clip.language || project?.detected_language || "EN"}
                    </span>
                  </div>

                  {/* Duration Badge */}
                  <div className="absolute bottom-3 right-3 rounded-md bg-black/80 px-2 py-0.5 text-[11px] font-semibold text-white backdrop-blur-sm">
                    {Math.floor(clip.duration)}s ({clip.start_time.toFixed(0)}s–{clip.end_time.toFixed(0)}s)
                  </div>
                </div>

                {/* Content Details */}
                <div className="p-4">
                  <h3 className="text-sm font-bold text-white line-clamp-1">{clip.title}</h3><a className="text-indigo-300 text-sm" href={`/timeline/${clip.id}`}>Scene / long-form editor →</a>
                  <p className="mt-1 text-xs text-gray-400 line-clamp-2 leading-relaxed">
                    {clip.description}
                  </p>
                  <div className="mt-3 flex items-center gap-2 text-[10px] text-gray-400">
                    <span className="rounded bg-white/5 px-2 py-0.5 border border-white/5">{clip.framing_style} crop</span>
                    <span className="rounded bg-white/5 px-2 py-0.5 border border-white/5">{clip.caption_preset} captions</span>
                  </div>
                </div>
              </div>

              {/* Actions Footer */}
              <div className="border-t border-white/10 p-4 flex items-center gap-2">
                <Link
                  href={`/editor/${clip.id}`}
                  className="btn-secondary flex-1 text-xs py-2 no-underline"
                >
                  <Edit3 className="h-3.5 w-3.5" />
                  <span>Customize</span>
                </Link>

                {isRendered ? (
                  <a
                    href={mediaUrl(`/api/clips/${clip.id}/download`)}
              onClick={async (event) => {
                event.preventDefault();
                try { await downloadClip(clip.id); }
                catch (error) { window.alert(error instanceof Error ? error.message : "Download failed."); }
              }}
                    download={`${clip.title.replace(/[^a-zA-Z0-9]/g, "_")}.mp4`}
                    className="inline-flex items-center justify-center gap-1.5 rounded-xl bg-emerald-600 px-3 py-2 text-xs font-bold text-white shadow hover:bg-emerald-500 transition no-underline flex-1"
                  >
                    <Download className="h-3.5 w-3.5" />
                    <span>Download</span>
                  </a>
                ) : (
                  <button
                    type="button"
                    disabled={isRendering}
                    onClick={() => handleRenderSingle(clip.id)}
                    className="btn-primary flex-1 text-xs py-2 disabled:opacity-50"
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
      {/* Language Override & Retranscribe Modal */}
      {showRetranscribeModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm">
          <div className="w-full max-w-md rounded-2xl border border-white/10 bg-[#121526] p-6 shadow-2xl space-y-4">
            <div className="flex items-center justify-between border-b border-white/10 pb-3">
              <div className="flex items-center gap-2">
                <Globe className="h-5 w-5 text-indigo-400" />
                <h3 className="text-base font-bold text-white">Override Language & Retranscribe</h3>
              </div>
              <button
                type="button"
                onClick={() => setShowRetranscribeModal(false)}
                className="text-gray-400 hover:text-white"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <p className="text-xs text-gray-300 leading-relaxed">
              Whisper will re-transcribe the source video using your selected language and regenerate highlight clips with native-script captions.
            </p>

            <div className="space-y-3 pt-1">
              <div>
                <label className="block text-xs font-semibold text-gray-300 mb-1.5">
                  Select Spoken Language
                </label>
                <select
                  value={overrideLang}
                  onChange={(e) => setOverrideLang(e.target.value)}
                  className="w-full rounded-lg border border-white/10 bg-[#1a1e36] px-3 py-2 text-xs text-white focus:outline-none focus:border-indigo-500"
                >
                  <option value="auto">Auto Detect (Whisper Native)</option>
                  <option value="te">Telugu (తెలుగు)</option>
                  <option value="hi">Hindi (हिंदी)</option>
                  <option value="en">English (US / Global)</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-gray-300 mb-1.5">
                  Whisper Model Size
                </label>
                <select
                  value={overrideModel}
                  onChange={(e) => setOverrideModel(e.target.value)}
                  className="w-full rounded-lg border border-white/10 bg-[#1a1e36] px-3 py-2 text-xs text-white focus:outline-none focus:border-indigo-500"
                >
                  <option value="base">Base (Fast & Balanced, 74M)</option>
                  <option value="small">Small (Higher Accuracy, 244M)</option>
                  <option value="tiny">Tiny (Lightweight, 39M)</option>
                </select>
              </div>
            </div>

            <div className="flex items-center justify-end gap-2 pt-3 border-t border-white/10">
              <button
                type="button"
                onClick={() => setShowRetranscribeModal(false)}
                className="rounded-lg border border-white/10 px-4 py-2 text-xs font-semibold text-gray-300 hover:text-white"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={isRetranscribing}
                onClick={handleRetranscribe}
                className="btn-primary text-xs px-4 py-2"
              >
                {isRetranscribing ? (
                  <>
                    <div className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-white border-t-transparent" />
                    <span>Processing...</span>
                  </>
                ) : (
                  <>
                    <RefreshCw className="h-3.5 w-3.5" />
                    <span>Retranscribe & Reprocess</span>
                  </>
                )}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
