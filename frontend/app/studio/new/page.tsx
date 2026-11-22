"use client";

import { useState, useRef, useEffect } from "react";
import { useRouter } from "next/navigation";
import {
  Upload, Sparkles, Video, Settings2, Sliders, CheckCircle2,
  AlertCircle, Palette, ArrowRight, Shield, Layers, Link as LinkIcon,
  Globe, Info
} from "lucide-react";
import RightsDeclaration, {emptyRights,RightsInput} from "@/components/RightsDeclaration";
import VoiceControls, { originalVoice, VoiceSettings } from "@/components/VoiceControls";
import { uploadCloudVideo } from "@/lib/cloud-upload";
import { api, safeFetch, uploadWithProgress } from "@/lib/api";

export default function StudioNewPage() {
  const router = useRouter();
  const [rights,setRights]=useState<RightsInput>(emptyRights);
  const [creationMode, setCreationMode] = useState("long");
  const [projectVoice, setProjectVoice] = useState<VoiceSettings>(originalVoice);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const cloudUploadController = useRef<AbortController | null>(null);
  const [isCloudUpload,setIsCloudUpload]=useState(false);

  // Mode: "easy" vs "advanced"
  const [mode, setMode] = useState<"easy" | "advanced">("easy");

  // Input Tab: "upload" vs "url"
  const [inputTab, setInputTab] = useState<"upload" | "url">("upload");

  // Upload State
  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [videoDuration, setVideoDuration] = useState<number | null>(null);

  // URL Import State
  const [remoteUrl, setRemoteUrl] = useState("");
  const [isInspectingUrl, setIsInspectingUrl] = useState(false);
  const [urlInspectionResult, setUrlInspectionResult] = useState<any>(null);

  // Project Settings
  const [title, setTitle] = useState("");
  const [shortsCount, setShortsCount] = useState<number>(5);
  const [minDuration, setMinDuration] = useState<number>(75);
  const [maxDuration, setMaxDuration] = useState<number>(90);
  const [captionPreset, setCaptionPreset] = useState("Modern Pop");
  const [templateName, setTemplateName] = useState("Podcast Shorts");
  const [language, setLanguage] = useState<string>("auto");
  const [captionLanguage, setCaptionLanguage] = useState<string>("same");
  const [transcriptionModel, setTranscriptionModel] = useState<string>("base");

  // Watermark quick settings
  const [watermarkType, setWatermarkType] = useState<"none" | "text" | "logo" | "both">("none");
  const [watermarkText, setWatermarkText] = useState("");
  const [watermarkPosition, setWatermarkPosition] = useState("top_center");

  // Brand Kits
  const [brandKits, setBrandKits] = useState<any[]>([]);
  const [selectedBrandKitId, setSelectedBrandKitId] = useState<string>("");

  // Submission status
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [uploadProgress, setUploadProgress] = useState<number | null>(null);
  const [uploadStats, setUploadStats] = useState<string | null>(null);

  useEffect(() => {
    const selected=new URLSearchParams(window.location.search).get("mode");if(selected&&["long","short","longform"].includes(selected))setCreationMode(selected);
    api.get("/api/brand-kits").then((res) => {
      if (res.ok && Array.isArray(res.data)) {
        setBrandKits(res.data);
        const def = res.data.find((k: any) => k.is_default);
        if (def) {
          setSelectedBrandKitId(def.id);
          setCaptionPreset(def.caption_preset||"Modern Pop");
          setWatermarkType(def.watermark_type || "text");
          setWatermarkText(def.text_watermark || def.watermark_text || "");
          setWatermarkPosition(def.position || def.watermark_position || "top_center");
        }
      }
    });
  }, []);

  const handleFileSelect = (selectedFile: File) => {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setVideoDuration(null);
    setFile(selectedFile);
    const stem = selectedFile.name.replace(/\.[^/.]+$/, "");
    setTitle(/^[a-f0-9-]{32,}$/i.test(stem) ? "My video project" : stem.replace(/[-_]/g, " ").replace(/\s+/g, " ").trim());
    const url = URL.createObjectURL(selectedFile);
    setPreviewUrl(url);
    setErrorMessage(null);
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleFileSelect(e.dataTransfer.files[0]);
    }
  };

  const handleInspectUrl = async () => {
    if (!remoteUrl.trim()) return;
    setIsInspectingUrl(true);
    setErrorMessage(null);
    setUrlInspectionResult(null);

    try {
      const res = await api.post("/api/import/inspect-url", { url: remoteUrl });
      if (!res.ok) throw new Error(res.error || "URL validation failed");
      setUrlInspectionResult(res.data);
      if (res.data?.title && !title) {
        setTitle(res.data.title);
      }
    } catch (err: any) {
      setErrorMessage(err.message || "Failed to inspect URL.");
    } finally {
      setIsInspectingUrl(false);
    }
  };

  const handleGenerate = async () => {
    setIsSubmitting(true);
    setErrorMessage(null);
    setUploadProgress(null);
    setUploadStats(null);

    try {
      const kit=brandKits.find(k=>k.id===selectedBrandKitId);
      const branding={caption_preset:captionPreset,watermark_config:{...(kit?.watermark_style||{}),type:watermarkType,text:watermarkText,logo_path:kit?.logo_path||null,position:watermarkPosition,scale:kit?.scale||0.18,opacity:kit?.opacity??0.85,color:kit?.color||'#ffffff'},engagement_config:kit?.engagement_config};
      if((watermarkType==='logo'||watermarkType==='both')&&!kit?.logo_path)throw new Error('Choose a saved Brand Kit with a logo, or add the logo later in the editor.');
      if(!rights.confirmed||!rights.holder.trim())throw new Error("Provide and confirm your content rights first.");
      if (inputTab === "upload") {
        if (!file) throw new Error("Please select a video file first.");

        setUploadProgress(0);
        setUploadStats(`0 MB / ${(file.size / (1024 * 1024)).toFixed(1)} MB`);

        const account=await api.get('/api/account');
        if(!account.ok)throw new Error(account.error||'Sign in before uploading.');
        if (account.data.mode === 'cloud') {
          setIsCloudUpload(true);
          const controller = new AbortController(); cloudUploadController.current = controller;
          const data = await uploadCloudVideo(file,{title:title||file.name,language,transcription_model:transcriptionModel,rights,branding,min_duration:minDuration,max_duration:maxDuration,shorts_count:shortsCount,creation_mode:creationMode,voice_settings:projectVoice},setUploadProgress,controller.signal);
          router.push(`/projects/${data.project_id}/processing`); return;
        }
        const formData = new FormData();
        formData.append("file", file);
        formData.append("creation_mode", creationMode);
        formData.append("rights_json", JSON.stringify(rights));
        formData.append("branding_json", JSON.stringify(branding));
        formData.append("voice_settings", JSON.stringify(projectVoice));
        formData.append("title", title || file.name);
        formData.append("template_name", templateName);
        formData.append("target_shorts_count", shortsCount.toString());
        formData.append("min_duration", minDuration.toString());
        formData.append("max_duration", maxDuration.toString());
        formData.append("language", language);
        formData.append("caption_language", captionLanguage);
        formData.append("transcription_model", transcriptionModel);

        const res = await uploadWithProgress("/api/upload", formData, (pct, loaded, total) => {
          setUploadProgress(pct);
          setUploadStats(`${(loaded / (1024 * 1024)).toFixed(1)} MB / ${(total / (1024 * 1024)).toFixed(1)} MB`);
        }, 600000);

        if (!res.ok) {
          throw new Error(res.error || "Upload failed.");
        }
        router.push(`/projects/${res.data.project_id}/processing`);
      } else {
        // Direct media URL import
        if (!remoteUrl) throw new Error("Please enter a video URL.");
        if (urlInspectionResult?.provider === "youtube") {
          throw new Error("YouTube videos must be downloaded from your YouTube Studio account and uploaded directly.");
        }

        const res = await api.post("/api/import/direct-url", {
          url: remoteUrl,
          title: title || "Imported Stream",
          template_name: templateName,
          target_shorts_count: shortsCount,
          min_duration: minDuration,
          max_duration: maxDuration,
          language,
          caption_language: captionLanguage,
          transcription_model: transcriptionModel,
          rights,
        }, false, 60000);

        if (!res.ok) {
          throw new Error(res.error || "Remote stream import failed.");
        }
        router.push(`/projects/${res.data.project_id}/processing`);
      }
    } catch (err: any) {
      setErrorMessage(err.message || "An unexpected error occurred.");
      setIsSubmitting(false);
      setUploadProgress(null);
      setUploadStats(null);
    }
  };

  return (
    <div className="mx-auto max-w-5xl px-4 py-10 sm:px-6 lg:px-8">
      <section className="saas-card mb-6 p-5 space-y-4"><label className="block">Creation mode<select className="saas-input mt-2 w-full" value={creationMode} onChange={e=>setCreationMode(e.target.value)}><option value="long">Long Video → Shorts</option><option value="short">Short → Short (full video, up to 180 seconds)</option><option value="longform">Long Video → Long Video</option></select></label><div className="flex gap-5"><a href="/create?mode=script" className="text-indigo-300">Script → Video</a><a href="/create?mode=audio" className="text-indigo-300">Audio → Video</a></div><RightsDeclaration value={rights} onChange={setRights}/><VoiceControls value={projectVoice} onChange={setProjectVoice}/><p className="text-sm text-gray-400">Original audio is preserved. Upload replacement narration in each clip editor.</p></section>

      {isSubmitting && isCloudUpload && <button className="saas-btn-secondary" onClick={()=>cloudUploadController.current?.abort()}>Cancel upload</button>}
      {/* Header & Mode Switcher */}
      <div className="flex flex-col justify-between gap-4 border-b border-white/10 pb-6 sm:flex-row sm:items-center">
        <div>
          <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-indigo-400 mb-1">
            <Video className="h-3.5 w-3.5" />
            <span>Studio Workflow</span>
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-white sm:text-3xl">
            {creationMode === "longform" ? "Edit a full-length video" : creationMode === "short" ? "Refine your Short" : "Create AI Shorts"}
          </h1>
          <p className="mt-1 text-xs text-gray-400">
            {mode === "easy"
              ? "Easy Mode: Fast, streamlined 4-step creation for beginners."
              : "Advanced Mode: Granular control over trimming, templates, duration, and branding."}
          </p>
        </div>

        {/* Mode Toggle Button */}
        <div className="flex items-center rounded-xl border border-white/10 bg-white/5 p-1 backdrop-blur-md">
          <button
            type="button"
            onClick={() => setMode("easy")}
            className={`flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-xs font-semibold transition ${
              mode === "easy"
                ? "bg-indigo-600 text-white shadow"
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

      {errorMessage && (
        <div className="mt-6 flex items-center gap-2 rounded-xl border border-red-500/30 bg-red-500/10 p-4 text-xs text-red-300">
          <AlertCircle className="h-5 w-5 shrink-0" />
          <span>{errorMessage}</span>
        </div>
      )}

      {/* Main Grid Area */}
      <div className="mt-8 grid grid-cols-1 gap-8 lg:grid-cols-12">
        {/* Left: Input Selection (Upload or URL) */}
        <div className="lg:col-span-7 space-y-6">
          {/* Source Tabs */}
          <div className="flex items-center gap-2 border-b border-white/10 pb-3">
            <button
              type="button"
              onClick={() => setInputTab("upload")}
              className={`flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-xs font-semibold transition ${
                inputTab === "upload"
                  ? "bg-white/10 text-white"
                  : "text-gray-400 hover:text-white"
              }`}
            >
              <Upload className="h-3.5 w-3.5" />
              <span>Upload Video File</span>
            </button>
            <button
              type="button"
              onClick={() => setInputTab("url")}
              className={`flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-xs font-semibold transition ${
                inputTab === "url"
                  ? "bg-white/10 text-white"
                  : "text-gray-400 hover:text-white"
              }`}
            >
              <LinkIcon className="h-3.5 w-3.5" />
              <span>Paste Video URL</span>
            </button>
          </div>

          {inputTab === "upload" ? (
            !previewUrl ? (
              <div
                onDragOver={(e) => e.preventDefault()}
                onDrop={handleDrop}
                onClick={() => fileInputRef.current?.click()}
                className="saas-card flex min-h-[320px] cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed border-indigo-500/30 p-8 text-center transition hover:border-indigo-400"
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
                <h3 className="text-base font-bold text-white">Upload Long Video</h3>
                <p className="mt-1 text-xs text-gray-400">
                  Drag and drop your long-form MP4, MOV, or MKV file here
                </p>
                <span className="mt-4 inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white shadow-md">
                  Browse Files
                </span>
                <span className="mt-3 text-[10px] text-gray-500">
                  Up to the configured upload limit • processed by your connected worker
                </span>
              </div>
            ) : (
              <div className="saas-card rounded-2xl p-4">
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

                <div className="overflow-hidden rounded-xl border border-white/10 bg-black">
                  <video
                    src={previewUrl}
                    controls
                    className="max-h-[320px] w-full"
                    onLoadedMetadata={(e) => {
                      const dur = e.currentTarget.duration;
                      setVideoDuration(dur);
                    }}
                  />
                </div>

                {videoDuration && (
                  <div className="mt-3 flex items-center justify-between text-xs text-gray-400">
                    <span>Source Length: {Math.floor(videoDuration / 60)}m {Math.floor(videoDuration % 60)}s</span>
                    <span>{creationMode === "long" ? `Estimated highlights: ${Math.min(shortsCount, Math.max(1, Math.floor(videoDuration/75)))}` : "One editable video · full source retained"}</span>
                  </div>
                )}
              </div>
            )
          ) : (
            /* URL Import Section */
            <div className="saas-card rounded-2xl p-6 space-y-4">
              <div>
                <label className="text-xs font-semibold text-gray-300 block mb-1">
                  Video URL (HTTPS Direct Media or YouTube Preview)
                </label>
                <div className="flex gap-2">
                  <input
                    type="url"
                    value={remoteUrl}
                    onChange={(e) => setRemoteUrl(e.target.value)}
                    placeholder="https://storage.googleapis.com/.../podcast.mp4 or https://youtube.com/watch?v=..."
                    className="flex-1 rounded-lg border border-white/10 bg-white/5 px-3 py-2 text-xs text-white focus:outline-none focus:border-indigo-500"
                  />
                  <button
                    type="button"
                    disabled={isInspectingUrl || !remoteUrl.trim()}
                    onClick={handleInspectUrl}
                    className="btn-secondary text-xs px-4"
                  >
                    {isInspectingUrl ? "Inspecting..." : "Verify URL"}
                  </button>
                </div>
              </div>

              {urlInspectionResult && (
                <div className="rounded-xl border border-white/10 bg-black/40 p-4 space-y-3">
                  <div className="flex items-center gap-2">
                    <Globe className="h-4 w-4 text-indigo-400" />
                    <span className="text-xs font-bold text-white capitalize">
                      {urlInspectionResult.provider.replace("_", " ")}
                    </span>
                  </div>

                  {urlInspectionResult.provider === "youtube" ? (
                    <div className="space-y-3">
                      <div className="flex gap-3">
                        {urlInspectionResult.thumbnail_url && (
                          <img
                            src={urlInspectionResult.thumbnail_url}
                            alt="Preview"
                            className="h-16 w-24 object-cover rounded-lg border border-white/10"
                          />
                        )}
                        <div>
                          <h4 className="text-xs font-bold text-white">{urlInspectionResult.title}</h4>
                          <p className="text-[11px] text-gray-400">{urlInspectionResult.author}</p>
                        </div>
                      </div>

                      <div className="flex items-start gap-2 rounded-lg bg-amber-500/10 border border-amber-500/20 p-3 text-[11px] text-amber-200">
                        <Info className="h-4 w-4 shrink-0 text-amber-400 mt-0.5" />
                        <div>
                          <p className="font-semibold">YouTube Download Policy Notice:</p>
                          <p className="mt-0.5 text-gray-300 leading-relaxed">
                            {urlInspectionResult.message}
                          </p>
                          <button
                            type="button"
                            onClick={() => {
                              setInputTab("upload");
                              setTitle(urlInspectionResult.title);
                            }}
                            className="mt-2 text-xs font-bold text-indigo-400 underline"
                          >
                            Switch to Upload Tab with this title →
                          </button>
                        </div>
                      </div>
                    </div>
                  ) : (
                    <div className="flex items-center gap-2 text-xs text-emerald-400">
                      <CheckCircle2 className="h-4 w-4" />
                      <span>{urlInspectionResult.message}</span>
                    </div>
                  )}
                </div>
              )}
            </div>
          )}

          {/* Project Title Input */}
          <div className="saas-card rounded-xl p-4">
            <label className="block text-xs font-semibold text-gray-300">
              Project Title
            </label>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g. Scaling Tech Startups Episode 4"
              className="mt-2 w-full rounded-lg border border-white/10 bg-white/5 px-3.5 py-2 text-xs text-white placeholder-gray-500 focus:border-indigo-500 focus:outline-none"
            />
          </div>
        </div>

        {/* Right: Settings & Controls */}
        <div className="lg:col-span-5 space-y-6">
          <div className="saas-card rounded-2xl p-6 space-y-5">
            <h2 className="text-sm font-bold text-white flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-indigo-400" />
              <span>Generation Settings</span>
            </h2>

            {/* Clip Count Selector (1 to 7) */}
            {creationMode === "long" && <div>
              <div className="flex items-center justify-between">
                <label className="text-xs font-semibold text-gray-300">
                  Number of Shorts
                </label>
                <span className="text-xs font-bold text-indigo-400">{shortsCount} Shorts</span>
              </div>
              <input
                type="range"
                min="1"
                max="7"
                step="1"
                value={shortsCount}
                onChange={(e) => setShortsCount(parseInt(e.target.value))}
                className="mt-2 w-full accent-indigo-500 cursor-pointer"
              />
              <div className="mt-1 flex justify-between text-[10px] text-gray-500">
                <span>1</span>
                <span>3</span>
                <span>5</span>
                <span>7</span>
              </div>
            </div>

            }
            {/* Advanced Only: Duration Controls */}
            {mode === "advanced" && creationMode === "long" && (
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

            {/* Creator Templates */}
            {mode === "advanced" && (
              <div className="border-t border-white/10 pt-4">
                <label className="block text-xs font-semibold text-gray-300 mb-2">
                  Creator Template
                </label>
                <select
                  value={templateName}
                  onChange={(e) => setTemplateName(e.target.value)}
                  className="w-full rounded-lg border border-white/10 bg-[#141724] px-3 py-2 text-xs text-white focus:outline-none focus:border-indigo-500"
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

            {/* Language & Transcription Settings */}
            <div className="border-t border-white/10 pt-4 space-y-3">
              <div>
                <div className="flex items-center justify-between mb-1.5">
                  <label className="text-xs font-semibold text-gray-300 flex items-center gap-1.5">
                    <Globe className="h-3.5 w-3.5 text-indigo-400" />
                    <span>Spoken Language</span>
                  </label>
                  <span className="text-[10px] text-indigo-300 bg-indigo-500/10 px-2 py-0.5 rounded-full border border-indigo-500/20">
                    Multilingual V4
                  </span>
                </div>
                <select
                  value={language}
                  onChange={(e) => setLanguage(e.target.value)}
                  className="w-full rounded-lg border border-white/10 bg-[#141724] px-3 py-2 text-xs text-white focus:outline-none focus:border-indigo-500"
                >
                  <option value="auto">Auto Detect (Recommended)</option>
                  <option value="en">English (US / Global)</option>
                  <option value="te">Telugu (తెలుగు)</option>
                  <option value="hi">Hindi (हिंदी)</option>
                </select>
                <p className="mt-1 text-[10px] text-gray-400">
                  Whisper detects language automatically and preserves original audio without dubbing.
                </p>
              </div>

              <div>
                <label className="text-xs font-semibold text-gray-300 block mb-1.5">
                  Caption Language
                </label>
                <select
                  value={captionLanguage}
                  onChange={(e) => setCaptionLanguage(e.target.value)}
                  className="w-full rounded-lg border border-white/10 bg-[#141724] px-3 py-2 text-xs text-white focus:outline-none focus:border-indigo-500"
                >
                  <option value="same">Same as original (Default)</option>
                </select>
              </div>

              {mode === "advanced" && (
                <div>
                  <label className="text-xs font-semibold text-gray-300 block mb-1.5">
                    Whisper AI Model Size
                  </label>
                  <select
                    value={transcriptionModel}
                    onChange={(e) => setTranscriptionModel(e.target.value)}
                    className="w-full rounded-lg border border-white/10 bg-[#141724] px-3 py-2 text-xs text-white focus:outline-none focus:border-indigo-500"
                  >
                    <option value="base">Base (Fast & Balanced, 74M params)</option>
                    <option value="small">Small (Higher Accuracy, 244M params)</option>
                    <option value="tiny">Tiny (Lightweight, 39M params)</option>
                  </select>
                </div>
              )}
            </div>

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
                        ? "border-indigo-500 bg-indigo-600/20 text-white"
                        : "border-white/10 bg-white/5 text-gray-400 hover:text-white"
                    }`}
                  >
                    {preset}
                  </button>
                ))}
              </div>
            </div>

            {/* Watermark Section */}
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
                        setCaptionPreset(bk.caption_preset||"Modern Pop");
                        setWatermarkType(bk.watermark_type);
                        setWatermarkText(bk.text_watermark || "");
                        setWatermarkPosition(bk.position || "top_center");
                      }
                    }}
                    className="mt-1 w-full rounded-lg border border-white/10 bg-[#141724] px-3 py-1.5 text-xs text-white"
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
                      className="rounded border border-white/10 bg-[#141724] px-2 py-1 text-[11px] text-white"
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

            {/* Real-time Upload & Processing Progress */}
            {uploadProgress !== null && (
              <div className="rounded-xl border border-indigo-500/30 bg-indigo-500/10 p-3.5 space-y-2">
                <div className="flex items-center justify-between text-xs font-semibold">
                  <span className="text-indigo-300">
                    {uploadProgress < 100 ? "Uploading Video File..." : "Validating & Queuing Local AI Processing..."}
                  </span>
                  <span className="text-white font-mono">{uploadProgress}%</span>
                </div>
                <div className="h-2 w-full overflow-hidden rounded-full bg-white/10">
                  <div
                    className="h-full rounded-full bg-gradient-to-r from-indigo-500 via-purple-500 to-pink-500 transition-all duration-300"
                    style={{ width: `${uploadProgress}%` }}
                  />
                </div>
                {uploadStats && (
                  <div className="text-[10px] text-gray-400 text-right font-mono">
                    {uploadStats}
                  </div>
                )}
              </div>
            )}

            <div role="status" className="text-sm text-amber-200 space-y-1">
              {!rights.holder.trim() && <p>To generate: enter the copyright holder / owner in Content rights above.</p>}
              {!rights.confirmed && <p>To generate: confirm ownership or permission in Content rights above.</p>}
              {inputTab === 'upload' && !file && <p>Choose a video to generate clips.</p>}
              {videoDuration !== null && creationMode === 'long' && <p>A {Math.round(videoDuration)}s source supports at most {Math.min(shortsCount,Math.floor(videoDuration/minDuration))} non-overlapping clips of at least {minDuration}s. Fewer may qualify. Reduce the minimum for shorter sources.</p>}
            </div>
            {/* Generate Action Button */}
            <div className="pt-2">
              <button
                type="button"
                disabled={isSubmitting || !rights.confirmed || !rights.holder.trim() || (inputTab === "upload" && !file) || (inputTab === "url" && !urlInspectionResult?.can_import_directly)}
                onClick={handleGenerate}
                className="btn-primary w-full py-3 text-sm font-bold shadow-lg shadow-indigo-500/25 disabled:opacity-50"
              >
                {isSubmitting ? (
                  <>
                    <div className="h-4 w-4 animate-spin rounded-full border-2 border-white border-t-transparent" />
                    <span>Processing Source...</span>
                  </>
                ) : (
                  <>
                    <Sparkles className="h-4 w-4" />
                    <span>{creationMode === "longform" ? "Prepare full-length editor" : creationMode === "short" ? "Prepare Short editor" : "Generate AI Shorts"}</span>
                    <ArrowRight className="h-4 w-4" />
                  </>
                )}
              </button>
              <p className="mt-2 text-center text-[10px] text-gray-500">
                {creationMode === "long" ? "Find meaningful highlights with editable target durations" : "Keep the full source; choose your cuts, canvas and export settings in the editor"}
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
