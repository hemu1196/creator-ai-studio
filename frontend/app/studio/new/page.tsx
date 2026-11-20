"use client";

import { useState, useRef, useEffect } from "react";
import { useRouter } from "next/navigation";
import {
  Upload, Sparkles, Video, Settings2, Sliders, CheckCircle2,
  AlertCircle, Palette, ArrowRight, Shield, Layers, HelpCircle
} from "lucide-react";

export default function StudioNewPage() {
  const router = useRouter();
  const fileInputRef = useRef<HTMLInputElement>(null);

  // Mode: "easy" vs "advanced"
  const [mode, setMode] = useState<"easy" | "advanced">("easy");

  // State
  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [videoDuration, setVideoDuration] = useState<number | null>(null);
  const [title, setTitle] = useState("");
  const [shortsCount, setShortsCount] = useState<number>(5);
  const [minDuration, setMinDuration] = useState<number>(75);
  const [maxDuration, setMaxDuration] = useState<number>(90);
  const [captionPreset, setCaptionPreset] = useState("Modern Pop");
  const [templateName, setTemplateName] = useState("Podcast Shorts");

  // Watermark quick settings
  const [watermarkType, setWatermarkType] = useState<"none" | "text" | "logo" | "both">("none");
  const [watermarkText, setWatermarkText] = useState("");
  const [watermarkPosition, setWatermarkPosition] = useState("top_right");

  // Brand Kits
  const [brandKits, setBrandKits] = useState<any[]>([]);
  const [selectedBrandKitId, setSelectedBrandKitId] = useState<string>("");

  // Upload status
  const [isUploading, setIsUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);

  useEffect(() => {
    // Fetch saved brand kits
    fetch("/api/brand-kits")
      .then((res) => res.json())
      .then((data) => {
        if (Array.isArray(data)) {
          setBrandKits(data);
          const def = data.find((k) => k.is_default);
          if (def) {
            setSelectedBrandKitId(def.id);
            setWatermarkType(def.watermark_type || "text");
            setWatermarkText(def.text_watermark || "");
            setWatermarkPosition(def.position || "top_right");
          }
        }
      })
      .catch((err) => console.log("Brand kits error:", err));
  }, []);

  const handleFileSelect = (selectedFile: File) => {
    setFile(selectedFile);
    setTitle(selectedFile.name.replace(/\.[^/.]+$/, "").replace(/[-_]/g, " "));
    const url = URL.createObjectURL(selectedFile);
    setPreviewUrl(url);
    setUploadError(null);
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleFileSelect(e.dataTransfer.files[0]);
    }
  };

  const handleGenerate = async () => {
    if (!file) {
      setUploadError("Please select a video file first.");
      return;
    }

    setIsUploading(true);
    setUploadError(null);

    const formData = new FormData();
    formData.append("file", file);
    formData.append("title", title || file.name);
    formData.append("template_name", templateName);
    formData.append("target_shorts_count", shortsCount.toString());
    formData.append("min_duration", minDuration.toString());
    formData.append("max_duration", maxDuration.toString());

    try {
      const res = await fetch("/api/upload", {
        method: "POST",
        body: formData,
      });

      if (!res.ok) {
        const errData = await res.json();
        throw new Error(errData.detail || "Failed to upload video.");
      }

      const data = await res.json();
      router.push(`/projects/${data.project_id}/processing`);
    } catch (err: any) {
      setUploadError(err.message || "An unexpected error occurred.");
      setIsUploading(false);
    }
  };

  return (
    <div className="mx-auto max-w-5xl px-4 py-10 sm:px-6 lg:px-8">
      {/* Header & Mode Switcher */}
      <div className="flex flex-col justify-between gap-4 border-b border-white/10 pb-6 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white sm:text-3xl">
            Creator AI Studio
          </h1>
          <p className="mt-1 text-sm text-gray-400">
            {mode === "easy"
              ? "Easy Mode: Fast, streamlined 4-step creation for beginners."
              : "Advanced Mode: Complete control over trimming, templates, scoring, and branding."}
          </p>
        </div>

        {/* Mode Toggle Button */}
        <div className="flex items-center rounded-xl border border-white/10 bg-white/5 p-1 backdrop-blur-md">
          <button
            type="button"
            onClick={() => setMode("easy")}
            className={`flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-xs font-semibold transition ${
              mode === "easy"
                ? "bg-indigo-500 text-white shadow"
                : "text-gray-400 hover:text-white"
            }`}
          >
            <Sparkles className="h-3.5 w-3.5" />
            <span>Easy Mode</span>
          </button>
          <button
            type="button"
            onClick={() => setMode("advanced")}
            className={`flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-xs font-semibold transition ${
              mode === "advanced"
                ? "bg-purple-600 text-white shadow"
                : "text-gray-400 hover:text-white"
            }`}
          >
            <Sliders className="h-3.5 w-3.5" />
            <span>Advanced Mode</span>
          </button>
        </div>
      </div>

      {uploadError && (
        <div className="mt-6 flex items-center gap-2 rounded-xl border border-red-500/30 bg-red-500/10 p-4 text-sm text-red-300">
          <AlertCircle className="h-5 w-5 shrink-0" />
          <span>{uploadError}</span>
        </div>
      )}

      {/* Main Form Area */}
      <div className="mt-8 grid grid-cols-1 gap-8 lg:grid-cols-12">
        {/* Left: Video Dropzone & Source Preview */}
        <div className="lg:col-span-7 space-y-6">
          {!previewUrl ? (
            <div
              onDragOver={(e) => e.preventDefault()}
              onDrop={handleDrop}
              onClick={() => fileInputRef.current?.click()}
              className="glass-card flex min-h-[340px] cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed border-white/20 p-8 text-center transition hover:border-indigo-400/60 hover:bg-white/[0.02]"
            >
              <input
                ref={fileInputRef}
                type="file"
                accept="video/mp4,video/quicktime,video/x-matroska,video/webm"
                className="hidden"
                onChange={(e) => e.target.files?.[0] && handleFileSelect(e.target.files[0])}
              />
              <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-indigo-500/10 text-indigo-400 ring-1 ring-indigo-500/30 mb-4">
                <Upload className="h-8 w-8" />
              </div>
              <h3 className="text-lg font-bold text-white">Upload Your Video</h3>
              <p className="mt-1 text-xs text-gray-400">
                Drag and drop your long-form MP4, MOV, or MKV file here
              </p>
              <span className="mt-4 inline-flex items-center gap-1.5 rounded-lg bg-indigo-500 px-4 py-2 text-xs font-semibold text-white shadow-md">
                Browse Files
              </span>
              <span className="mt-3 text-[11px] text-gray-500">
                Up to 2GB supported • 100% processed locally
              </span>
            </div>
          ) : (
            <div className="glass-card rounded-2xl p-4">
              <div className="flex items-center justify-between pb-3">
                <div className="flex items-center gap-2">
                  <Video className="h-4 w-4 text-indigo-400" />
                  <span className="text-xs font-semibold text-white truncate max-w-[280px]">
                    {file?.name}
                  </span>
                </div>
                <button
                  type="button"
                  onClick={() => {
                    setFile(null);
                    setPreviewUrl(null);
                  }}
                  className="text-xs text-red-400 hover:text-red-300"
                >
                  Change File
                </button>
              </div>

              {/* Source Video Player */}
              <div className="overflow-hidden rounded-xl border border-white/10 bg-black">
                <video
                  src={previewUrl}
                  controls
                  className="max-h-[360px] w-full"
                  onLoadedMetadata={(e) => {
                    const dur = e.currentTarget.duration;
                    setVideoDuration(dur);
                  }}
                />
              </div>

              {videoDuration && (
                <div className="mt-3 flex items-center justify-between text-xs text-gray-400">
                  <span>Source Length: {Math.floor(videoDuration / 60)}m {Math.floor(videoDuration % 60)}s</span>
                  <span>Estimated Highlights: {Math.min(shortsCount, Math.max(1, Math.floor(videoDuration / 75)))} clips</span>
                </div>
              )}
            </div>
          )}

          {/* Project Title Input */}
          <div className="glass-card rounded-xl p-4">
            <label className="block text-xs font-semibold uppercase tracking-wider text-gray-400">
              Project Title
            </label>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g. Scaling Tech Startups Episode 4"
              className="mt-2 w-full rounded-lg border border-white/10 bg-white/5 px-3.5 py-2.5 text-sm text-white placeholder-gray-500 focus:border-indigo-500 focus:outline-none"
            />
          </div>
        </div>

        {/* Right: Settings & Controls */}
        <div className="lg:col-span-5 space-y-6">
          <div className="glass-card rounded-2xl p-6 space-y-5">
            <h2 className="text-base font-bold text-white flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-indigo-400" />
              <span>Generation Settings</span>
            </h2>

            {/* Clip Count Selector (1 to 7) */}
            <div>
              <div className="flex items-center justify-between">
                <label className="text-xs font-semibold text-gray-300">
                  Number of Shorts
                </label>
                <span className="text-sm font-bold text-indigo-400">{shortsCount} Shorts</span>
              </div>
              <input
                type="range"
                min="1"
                max="7"
                step="1"
                value={shortsCount}
                onChange={(e) => setShortsCount(parseInt(e.target.value))}
                className="mt-2 w-full accent-indigo-500"
              />
              <div className="mt-1 flex justify-between text-[10px] text-gray-500">
                <span>1</span>
                <span>3</span>
                <span>5</span>
                <span>7</span>
              </div>
            </div>

            {/* Advanced Only: Duration Controls */}
            {mode === "advanced" && (
              <div className="border-t border-white/10 pt-4 space-y-3">
                <div className="flex items-center justify-between">
                  <label className="text-xs font-semibold text-gray-300">
                    Clip Duration Bounds
                  </label>
                  <span className="text-xs font-semibold text-purple-400">
                    {minDuration}s – {maxDuration}s
                  </span>
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <span className="text-[10px] text-gray-400">Min Duration (s)</span>
                    <input
                      type="number"
                      min="30"
                      max="120"
                      value={minDuration}
                      onChange={(e) => setMinDuration(parseFloat(e.target.value))}
                      className="mt-1 w-full rounded-lg border border-white/10 bg-white/5 px-3 py-1.5 text-xs text-white"
                    />
                  </div>
                  <div>
                    <span className="text-[10px] text-gray-400">Max Duration (s)</span>
                    <input
                      type="number"
                      min="60"
                      max="180"
                      value={maxDuration}
                      onChange={(e) => setMaxDuration(parseFloat(e.target.value))}
                      className="mt-1 w-full rounded-lg border border-white/10 bg-white/5 px-3 py-1.5 text-xs text-white"
                    />
                  </div>
                </div>
              </div>
            )}

            {/* Creator Templates (Advanced Mode) */}
            {mode === "advanced" && (
              <div className="border-t border-white/10 pt-4">
                <label className="block text-xs font-semibold text-gray-300 mb-2">
                  Creator Template
                </label>
                <select
                  value={templateName}
                  onChange={(e) => setTemplateName(e.target.value)}
                  className="w-full rounded-lg border border-white/10 bg-[#161822] px-3 py-2 text-xs text-white focus:outline-none focus:border-indigo-500"
                >
                  <option value="Podcast Shorts">Podcast Shorts</option>
                  <option value="Educational Shorts">Educational Shorts</option>
                  <option value="Interview Highlights">Interview Highlights</option>
                  <option value="Storytelling">Storytelling</option>
                  <option value="Tech Tutorials">Tech Tutorials</option>
                  <option value="Motivational Videos">Motivational Videos</option>
                  <option value="Gaming Highlights">Gaming Highlights</option>
                </select>
              </div>
            )}

            {/* Caption Style */}
            <div className="border-t border-white/10 pt-4">
              <label className="block text-xs font-semibold text-gray-300 mb-2">
                Caption Theme
              </label>
              <div className="grid grid-cols-2 gap-2">
                {["Modern Pop", "Minimal Clean", "Neon Viral", "Classic Subtitle"].map((preset) => (
                  <button
                    key={preset}
                    type="button"
                    onClick={() => setCaptionPreset(preset)}
                    className={`rounded-lg border px-3 py-2 text-left text-xs font-medium transition ${
                      captionPreset === preset
                        ? "border-indigo-500 bg-indigo-500/20 text-white"
                        : "border-white/10 bg-white/5 text-gray-400 hover:text-white"
                    }`}
                  >
                    {preset}
                  </button>
                ))}
              </div>
            </div>

            {/* Quick Watermark Section */}
            <div className="border-t border-white/10 pt-4 space-y-3">
              <label className="block text-xs font-semibold text-gray-300">
                Watermark & Branding
              </label>

              {brandKits.length > 0 && (
                <div className="mb-2">
                  <span className="text-[10px] text-gray-400">Apply Saved Brand Kit:</span>
                  <select
                    value={selectedBrandKitId}
                    onChange={(e) => {
                      setSelectedBrandKitId(e.target.value);
                      const bk = brandKits.find((k) => k.id === e.target.value);
                      if (bk) {
                        setWatermarkType(bk.watermark_type);
                        setWatermarkText(bk.text_watermark || "");
                        setWatermarkPosition(bk.position || "top_right");
                      }
                    }}
                    className="mt-1 w-full rounded-lg border border-white/10 bg-[#161822] px-3 py-1.5 text-xs text-white"
                  >
                    <option value="">None / Custom</option>
                    {brandKits.map((bk) => (
                      <option key={bk.id} value={bk.id}>
                        {bk.name} {bk.is_default ? "(Default)" : ""}
                      </option>
                    ))}
                  </select>
                </div>
              )}

              <div className="grid grid-cols-3 gap-2">
                {[
                  { id: "none", label: "No Watermark" },
                  { id: "text", label: "Text Handle" },
                  { id: "both", label: "Logo & Text" },
                ].map((item) => (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => setWatermarkType(item.id as any)}
                    className={`rounded-lg border px-2 py-1.5 text-center text-xs font-medium transition ${
                      watermarkType === item.id
                        ? "border-pink-500 bg-pink-500/20 text-white"
                        : "border-white/10 bg-white/5 text-gray-400 hover:text-white"
                    }`}
                  >
                    {item.label}
                  </button>
                ))}
              </div>

              {watermarkType !== "none" && (
                <div className="space-y-2 pt-1">
                  <input
                    type="text"
                    value={watermarkText}
                    onChange={(e) => setWatermarkText(e.target.value)}
                    placeholder="@MyCreatorHandle"
                    className="w-full rounded-lg border border-white/10 bg-white/5 px-3 py-2 text-xs text-white placeholder-gray-500 focus:outline-none focus:border-pink-500"
                  />
                  <div className="flex items-center justify-between text-[11px] text-gray-400">
                    <span>Position:</span>
                    <select
                      value={watermarkPosition}
                      onChange={(e) => setWatermarkPosition(e.target.value)}
                      className="rounded border border-white/10 bg-[#161822] px-2 py-1 text-[11px] text-white"
                    >
                      <option value="top_right">Top Right</option>
                      <option value="top_left">Top Left</option>
                      <option value="bottom_right">Bottom Right</option>
                      <option value="bottom_left">Bottom Left</option>
                      <option value="center">Center</option>
                    </select>
                  </div>
                </div>
              )}
            </div>

            {/* Generate Action Button */}
            <div className="pt-2">
              <button
                type="button"
                disabled={!file || isUploading}
                onClick={handleGenerate}
                className="flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-indigo-500 via-purple-500 to-pink-500 py-3.5 text-sm font-bold text-white shadow-lg shadow-indigo-500/25 transition hover:opacity-95 disabled:opacity-50"
              >
                {isUploading ? (
                  <>
                    <div className="h-4 w-4 animate-spin rounded-full border-2 border-white border-t-transparent" />
                    <span>Uploading & Initializing...</span>
                  </>
                ) : (
                  <>
                    <Sparkles className="h-4 w-4" />
                    <span>Find Best Moments</span>
                    <ArrowRight className="h-4 w-4" />
                  </>
                )}
              </button>
              <p className="mt-2 text-center text-[11px] text-gray-500">
                AI will inspect and extract high-retention 75–90s clips
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
