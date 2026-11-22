"use client";
import RecoverableVideo from "@/components/RecoverableVideo";

import { useEffect, useState, useRef } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import {
  ArrowLeft, Sparkles, Download, Play, Pause, Save, Upload,
  Palette, Sliders, Video, CheckCircle, RefreshCw, Layers, Shield,
  Globe
} from "lucide-react";
import VoiceControls, { originalVoice, VoiceSettings } from "@/components/VoiceControls";
import SocialOverlayControls, { defaultEngagement } from "@/components/SocialOverlayControls";
import { api, safeFetch, mediaUrl, downloadClip } from "@/lib/api";

export default function ClipEditorPage() {
  const { clipId } = useParams() as { clipId: string };
  const router = useRouter();
  const videoRef = useRef<HTMLVideoElement>(null);
  const logoInputRef = useRef<HTMLInputElement>(null);

  const [clip, setClip] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [isRendering, setIsRendering] = useState(false);
  const [saveMessage, setSaveMessage] = useState<string | null>(null);

  // Editable fields
  const [title, setTitle] = useState("");
  const [startTime, setStartTime] = useState(0);
  const [endTime, setEndTime] = useState(0);
  const [framingStyle, setFramingStyle] = useState("center");
  const [captionStyle,setCaptionStyle]=useState<any>({position_y:0.735,font_scale:1});
  const [captionPreset, setCaptionPreset] = useState("Modern Pop");
  const [resolution, setResolution] = useState("1080p");

  // Watermark Studio state
  const [watermarkType, setWatermarkType] = useState<"none" | "text" | "logo" | "both">("none");
  const [watermarkText, setWatermarkText] = useState("");
  const [watermarkLogoPath, setWatermarkLogoPath] = useState<string | null>(null);
  const [watermarkLogoPreview, setWatermarkLogoPreview] = useState<string | null>(null);
  const [watermarkPosition, setWatermarkPosition] = useState("top_center");
  const [watermarkScale, setWatermarkScale] = useState(0.18);
  const [watermarkOpacity, setWatermarkOpacity] = useState(0.85);
  const [watermarkColor, setWatermarkColor] = useState("#FFFFFF");
  const [watermarkTiming, setWatermarkTiming] = useState("entire");
  const [timingStart, setTimingStart] = useState(0);
  const [timingEnd, setTimingEnd] = useState(0);

  const [voiceSettings, setVoiceSettings] = useState<VoiceSettings>(originalVoice);
  const [engagement, setEngagement] = useState(defaultEngagement);
  const [watermarkStyle, setWatermarkStyle] = useState<any>({ shadow: false, shadow_opacity: 0.4, background_color: "#111827", background_opacity: 0.55, radius: 24, border_width: 0, border_color: "#ffffff", max_width: 0.84, max_height: 0.13, padding: 16, top_margin: 0.045, offset_x: 0, offset_y: 0 });
  const [overlayPreview, setOverlayPreview] = useState<string | null>(null);
  const [watermarkPreview, setWatermarkPreview] = useState<string | null>(null);
  const [liveBranding, setLiveBranding] = useState(true);
  const [previewError, setPreviewError] = useState("");
  const watermark = { ...watermarkStyle, type: watermarkType, text: watermarkText, logo_path: watermarkLogoPath, position: watermarkPosition, scale: watermarkScale, opacity: watermarkOpacity, color: watermarkColor, timing_mode: watermarkTiming, timing_start: timingStart, timing_end: timingEnd };
  const watermarkSignature = JSON.stringify(watermark);
  const engagementSignature = JSON.stringify(engagement);
  useEffect(() => {
    if (!clipId || !clip) return;
    const controller = new AbortController();
    const timer = setTimeout(async () => {
      const res = await safeFetch<any>(`/api/clips/${clipId}/overlay-preview`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({watermark_config: JSON.parse(watermarkSignature), engagement_config: JSON.parse(engagementSignature)}), signal: controller.signal });
      if (res.ok && !controller.signal.aborted) { setOverlayPreview(res.data.social_image); setWatermarkPreview(res.data.watermark_image); setPreviewError(""); }
      else if (!controller.signal.aborted) setPreviewError(res.error || "Preview unavailable");
    }, 250);
    return () => { clearTimeout(timer); controller.abort(); };
  }, [clipId, !!clip, watermarkSignature, engagementSignature]);

  // Playback state
  const [isPlaying, setIsPlaying] = useState(false);
  const [currentTime, setCurrentTime] = useState(0);

  // Multilingual Transcript state
  const [transcriptText, setTranscriptText] = useState("");
  const [transcriptVersions,setTranscriptVersions]=useState<any>(null);
  const [transcriptVersion,setTranscriptVersion]=useState<'automatic'|'edited'>('automatic');
  const [timedSegments,setTimedSegments]=useState<any[]>([]);
  const [editTimings,setEditTimings]=useState(false);
  const positionQueue=useRef<Promise<void>>(Promise.resolve());
  const positionSequence=useRef(0);
  const [positionMessage,setPositionMessage]=useState('');
  const [positionSaving,setPositionSaving]=useState(false);

  const [isSavingTranscript, setIsSavingTranscript] = useState(false);
  const [transcriptSavedMsg, setTranscriptSavedMsg] = useState<string | null>(null);
  const [clipLanguage, setClipLanguage] = useState("en");

  const fetchClip = async (hydrate = false) => {
    try {
      const res = await api.get(`/api/clips/${clipId}`);
      if (!res.ok) throw new Error(res.error || "Clip not found.");
      const data = res.data;
      setClip(data);
      if (hydrate) {
      setVoiceSettings({...originalVoice,...data.voice_settings});
      setEngagement({...defaultEngagement,...data.engagement_config});

      setTitle(data.title);
      setStartTime(data.start_time);
      setEndTime(data.end_time);
      setFramingStyle(data.framing_style || "center");
      setCaptionPreset(data.caption_preset || "Modern Pop");
      setCaptionStyle({position_y:0.735,font_scale:1,...data.caption_style});
      setResolution(data.render_resolution || "1080p");
      setClipLanguage(data.language || "en");

      if (data.project_id) {
        const tRes=await api.get(`/api/projects/${data.project_id}/transcript`);
        if(tRes.ok && tRes.data){
          setTranscriptVersions(tRes.data);setTranscriptVersion(tRes.data.active_version);
          const edited=tRes.data.has_edited?tRes.data.edited:tRes.data.automatic;
          setTranscriptText(edited.full_text||'');setTimedSegments(edited.segments||[]);
        }

      }

      if (data.watermark_config) {
        const wm = data.watermark_config;
        setWatermarkStyle((previous: any) => ({...previous,...wm}));
        setWatermarkType(wm.type || "none");
        setWatermarkText(wm.text || "");
        setWatermarkLogoPath(wm.logo_path || null);
        setWatermarkPosition(wm.position || "top_center");
        setWatermarkScale(wm.scale || 0.18);
        setWatermarkOpacity(wm.opacity ?? 0.85);
        setWatermarkColor(wm.color || "#FFFFFF");
        setWatermarkTiming(wm.timing_mode || "entire");
        setTimingStart(wm.timing_start??0);setTimingEnd(wm.timing_end??0);
      }
      }
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleSaveTranscript = async () => {
    if(!clip?.project_id)return;
    setIsSavingTranscript(true);setTranscriptSavedMsg(null);
    try {
      const body=editTimings?{segments:timedSegments}:{full_text:transcriptText};
      const res=await api.patch(`/api/transcripts/${clip.project_id}`,body);
      if(!res.ok)throw new Error(res.error||'Unable to save transcript.');
      setTranscriptVersions(res.data);setTranscriptVersion('edited');
      setTranscriptText(res.data.edited.full_text);setTimedSegments(res.data.edited.segments);
      setTranscriptSavedMsg('Saved My Edited Version. The next render will use these subtitles.');
    } catch(err){setTranscriptSavedMsg(err instanceof Error?err.message:'Unable to save transcript.');}
    finally{setIsSavingTranscript(false);}
  };
  const selectTranscriptVersion=async(version:'automatic'|'edited')=>{
    if(version==='edited'&&!transcriptVersions?.has_edited){setTranscriptVersion('edited');return;}
    setIsSavingTranscript(true);
    try {
      const res=await api.patch(`/api/transcripts/${clip.project_id}`,{active_version:version});
      if(!res.ok){setTranscriptSavedMsg(res.error||'Unable to select transcript.');return;}
      setTranscriptVersions(res.data);setTranscriptVersion(version);
      setTranscriptSavedMsg(`${version==='edited'?'My Edited Version':'Automatic Transcript'} selected for the next export.`);
    } finally {setIsSavingTranscript(false);}

  };
  const selectWatermarkPosition=(position:string)=>{
    setWatermarkPosition(position);setLiveBranding(true);setPositionSaving(true);setPositionMessage('Saving position…');
    const sequence=++positionSequence.current;
    positionQueue.current=positionQueue.current.then(async()=>{
      const res=await api.patch(`/api/clips/${clipId}/watermark-position`,{position});
      if(sequence===positionSequence.current){setPositionSaving(false);setPositionMessage(res.ok?'Position saved for this video. Other edits use Save Settings.':res.error||'Position could not be saved.');}
    }).catch(()=>{if(sequence===positionSequence.current){setPositionSaving(false);setPositionMessage('Position could not be saved. Use Save Settings to retry.');}});
  };
  useEffect(() => {fetchClip(true);}, [clipId]);

  const previewStart = clip?.rendered_url && !liveBranding ? 0 : startTime;
  const previewEnd = clip?.rendered_url && !liveBranding ? endTime - startTime : endTime;

  const handleTimeUpdate = () => {
    if (!videoRef.current) return;
    const t = videoRef.current.currentTime;
    setCurrentTime(t);
    if (t >= previewEnd) {
      videoRef.current.currentTime = previewStart;
    }
  };

  const togglePlay = async () => {
    if (!videoRef.current) return;
    if (isPlaying) {
      videoRef.current.pause();
      setIsPlaying(false);
    } else {
      if (videoRef.current.currentTime < previewStart || videoRef.current.currentTime >= previewEnd) {
        videoRef.current.currentTime = previewStart;
      }
      try {
        await videoRef.current.play();
        setIsPlaying(true);
      } catch {
        setIsPlaying(false);
        setSaveMessage("Unable to play this preview. Check the engine connection and render the clip again.");
      }
    }
  };

  const handleLogoUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    const fd = new FormData();
    fd.append("file", file);

    try {
      const res = await safeFetch("/api/watermark/upload-logo", { method: "POST", body: fd });
      if (!res.ok) throw new Error(res.error || "Logo upload failed.");
      const data = res.data;
      setWatermarkLogoPath(data.logo_path);
      setWatermarkLogoPreview(data.preview_url);
      if (watermarkType === "none" || watermarkType === "text") {
        setWatermarkType("logo");
      }
    } catch (err) {
      console.error(err);
    }
  };

  const handleSave = async () => {
    await positionQueue.current;
    setIsSaving(true);
    setSaveMessage(null);

    const payload = {
      title,
      start_time: startTime,
      end_time: endTime,
      framing_style: framingStyle,
      caption_preset: captionPreset,
      caption_style: captionStyle,
      render_resolution: resolution,
      watermark_config: watermark,
      engagement_config: engagement,
      voice_settings: voiceSettings,
    };

    try {
      const res = await safeFetch(`/api/clips/${clipId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (!res.ok) throw new Error(res.error || "Failed to save changes.");
      setSaveMessage("Saved!");
      setTimeout(() => setSaveMessage(null), 3000);
      await fetchClip();
      return true;
    } catch (err) {
      setSaveMessage(err instanceof Error ? err.message : "Unable to save settings.");
      return false;
    } finally {
      setIsSaving(false);
    }
  };

  const handleRender = async () => {
    if (!await handleSave()) return;
    setIsRendering(true);

    try {
      const started = await api.post(`/api/clips/${clipId}/render`);
      if (!started.ok) throw new Error(started.error || "Rendering could not start.");
      const checkInterval = setInterval(async () => {
        const res = await api.get(`/api/clips/${clipId}`);
        const d = res.data;
        if (!res.ok || d?.status === "failed") {
          setIsRendering(false); clearInterval(checkInterval); setSaveMessage(res.error || "Rendering failed. Please retry.");
        } else if (d?.status === "rendered") {
          setIsRendering(false);
          clearInterval(checkInterval);
          setLiveBranding(false);
          fetchClip();
        }
      }, 2000);
    } catch (err) {
      setSaveMessage(err instanceof Error ? err.message : "Rendering failed.");
      setIsRendering(false);
    }
  };

  const handleSaveAsBrandKit = async (asDefault = false) => {
    const brandName = prompt("Enter a name for this Brand Kit preset:", title || "My Brand Kit");
    if (!brandName) return;

    try {
      const savedKit = await api.post("/api/brand-kits", {
        name: brandName,
        logo_path: watermarkLogoPath,
        text_watermark: watermarkText,
        watermark_type: watermarkType,
        position: watermarkPosition,
        scale: watermarkScale,
        opacity: watermarkOpacity,
        color: watermarkColor,
        timing_mode: watermarkTiming,
        watermark_style: watermarkStyle,
        engagement_config: engagement,
        caption_preset: captionPreset,
        is_default: asDefault,
      });
      if (!savedKit.ok) throw new Error(savedKit.error || "Unable to save Brand Kit.");
      alert(`Brand Kit "${brandName}" saved successfully! Available in all projects.`);
    } catch (err) {
      setSaveMessage(err instanceof Error ? err.message : "Unable to save Brand Kit.");
    }
  };

  if (loading) {
    return (
      <div className="flex min-h-[60vh] items-center justify-center">
        <div className="h-8 w-8 animate-spin rounded-full border-2 border-indigo-500 border-t-transparent" />
      </div>
    );
  }

  const positionClasses: Record<string, string> = {
    top_left: "top-4 left-4",
    top_center: "top-4 left-1/2 -translate-x-1/2",
    top_right: "top-4 right-4",
    middle_left: "top-1/2 left-4 -translate-y-1/2",
    center: "top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2",
    middle_right: "top-1/2 right-4 -translate-y-1/2",
    bottom_left: "bottom-16 left-4",
    bottom_center: "bottom-16 left-1/2 -translate-x-1/2",
    bottom_right: "bottom-16 right-4",
  };

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
      {/* Top Header */}
      <div className="flex flex-col justify-between gap-4 border-b border-white/10 pb-5 sm:flex-row sm:items-center">
        <div>
          <Link
            href={`/projects/${clip?.project_id}`}
            className="inline-flex items-center gap-1.5 text-xs text-gray-400 hover:text-white mb-2 no-underline"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            <span>Back to All Clips</span>
          </Link>
          <div className="flex items-center gap-3">
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="text-xl sm:text-2xl font-bold bg-transparent text-white border-b border-dashed border-white/30 focus:border-indigo-500 focus:outline-none"
            />
          </div>
        </div>

        {/* Action Controls */}
        <div className="flex items-center gap-3">
          {saveMessage && (
            <span className="text-xs text-emerald-400 font-semibold">{saveMessage}</span>
          )}

          <button
            type="button"
            onClick={handleSave}
            disabled={isSaving}
            className="btn-secondary text-xs py-2"
          >
            <Save className="h-3.5 w-3.5" />
            <span>Save Settings</span>
          </button>

          {clip?.rendered_url && (
            <a
              href={mediaUrl(`/api/clips/${clip.id}/download`)}
              onClick={async (event) => {
                event.preventDefault();
                try { await downloadClip(clip.id); }
                catch (error) { window.alert(error instanceof Error ? error.message : "Download failed."); }
              }}
              download={`${title.replace(/[^a-zA-Z0-9]/g, "_")}.mp4`}
              className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-bold text-white shadow-lg hover:bg-emerald-500 transition no-underline"
            >
              <Download className="h-4 w-4" />
              <span>Download MP4</span>
            </a>
          )}
            <button
              type="button"
              disabled={isRendering || isSavingTranscript || positionSaving}
              onClick={handleRender}
              className="btn-primary text-xs py-2 disabled:opacity-50"
            >
              {isRendering ? (
                <>
                  <div className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-white border-t-transparent" />
                  <span>Rendering 1080p...</span>
                </>
              ) : (
                <>
                  <Sparkles className="h-3.5 w-3.5" />
                  <span>Render Final Short</span>
                </>
              )}
            </button>
        </div>
      </div>

      {clip?.rendered_url && clip?.status === "suggested" && <p role="status" className="mt-3 text-sm text-amber-200">Saved settings changed. Render Final Short to update the MP4; the previous export is preserved.</p>}
      {clip?.status === "failed" && clip?.error_message && <p role="alert" className="text-red-300 mt-4">{clip.error_message}</p>}
      {/* Editor Main Canvas & Tool Panels */}
      <div className="mt-8 grid grid-cols-1 gap-8 lg:grid-cols-12">
        {/* Left: 9:16 Video Canvas with Live Overlays */}
        <div className="lg:col-span-5 flex flex-col items-center">
          <div style={{aspectRatio:clip?.canvas_width&&clip?.canvas_height?`${clip.canvas_width}/${clip.canvas_height}`:'9/16'}} className="saas-card relative w-full max-w-[640px] overflow-hidden rounded-2xl border border-white/15 bg-black shadow-2xl">
            {/* Native Video Stream */}
            <RecoverableVideo clipId={clipId} mediaField={liveBranding ? "preview_url" : "rendered_url"}
              ref={videoRef}
              src={liveBranding ? (clip?.preview_url ? mediaUrl(clip.preview_url) : undefined) : (clip?.rendered_url ? mediaUrl(clip.rendered_url) : undefined)}
              onLoadedMetadata={() => { if (videoRef.current) videoRef.current.currentTime = previewStart; }}
              controls
              playsInline
              onPlay={() => setIsPlaying(true)}
              onPause={() => setIsPlaying(false)}
              onError={() => setSaveMessage("Video preview could not load. Please check the engine and render again.")}
              onTimeUpdate={handleTimeUpdate}
              className={`h-full w-full ${framingStyle === "center" ? "object-cover" : "object-contain bg-black/90"}`}
            />

            {liveBranding && overlayPreview && <img src={overlayPreview} alt="Social engagement preview" className="pointer-events-none absolute inset-0 h-full w-full" />}
            {liveBranding && watermarkPreview && (watermarkTiming === "entire" || (watermarkTiming === "intro" && currentTime-startTime<=5) || (watermarkTiming === "outro" && currentTime>=endTime-5) || (watermarkTiming === "custom" && currentTime-startTime>=timingStart && currentTime-startTime<=timingEnd)) && <img src={watermarkPreview} alt="Watermark preview" className="pointer-events-none absolute inset-0 h-full w-full" />}

          </div>

          <label className="mt-4 flex gap-3 text-sm"><input type="checkbox" checked={liveBranding} onChange={e=>setLiveBranding(e.target.checked)} />Live branding preview</label>
          <p className="mt-2 max-w-[340px] text-sm text-gray-400">{liveBranding ? "Shared export layout over the source video. Render to inspect final captions and framing." : "Saved rendered output. Render again to include new settings."}</p>
          {previewError && <p role="alert" className="text-red-300">{previewError}</p>}
          {/* Timeline & Scrubber */}
          <div className="mt-4 w-full max-w-[340px] space-y-2">
            <div className="flex items-center justify-between text-xs text-gray-400">
              <span>{currentTime.toFixed(1)}s</span>
              <span className="font-semibold text-indigo-400">
                Duration: {(endTime - startTime).toFixed(1)}s
              </span>
              <span>{previewEnd.toFixed(1)}s</span>
            </div>
            <input
              aria-label="Preview position"
              type="range"
              min={previewStart}
              max={Math.max(previewStart, previewEnd)}
              step="0.1"
              value={Math.min(previewEnd, Math.max(previewStart, currentTime))}
              onChange={(event) => {
                if (videoRef.current) videoRef.current.currentTime = Number(event.target.value);
                setCurrentTime(Number(event.target.value));
              }}
              className="w-full"
            />
            <div className="flex gap-2">
              <button
                onClick={togglePlay}
                className="btn-secondary text-xs py-1.5 px-3"
              >
                {isPlaying ? "Pause" : "Play Clip"}
              </button>
            </div>
          </div>
        </div>

        {/* Right: Customization Tabs & Tool Panels */}
        <div className="lg:col-span-7 space-y-6">
          {/* Trimming & Boundaries */}
          <div className="saas-card rounded-2xl p-5 space-y-4">
            <h2 className="text-sm font-bold text-white flex items-center gap-2">
              <Sliders className="h-4 w-4 text-indigo-400" />
              <span>Trim & Boundaries (75–90s Recommended)</span>
            </h2>

            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="text-xs text-gray-400 font-semibold">Start Timestamp (s)</label>
                <input
                  type="number"
                  step="0.5"
                  value={startTime}
                  onChange={(e) => setStartTime(parseFloat(e.target.value) || 0)}
                  className="mt-1 w-full rounded-lg border border-white/10 bg-white/5 px-3 py-2 text-xs text-white focus:outline-none focus:border-indigo-500"
                />
              </div>
              <div>
                <label className="text-xs text-gray-400 font-semibold">End Timestamp (s)</label>
                <input
                  type="number"
                  step="0.5"
                  value={endTime}
                  onChange={(e) => setEndTime(parseFloat(e.target.value) || 0)}
                  className="mt-1 w-full rounded-lg border border-white/10 bg-white/5 px-3 py-2 text-xs text-white focus:outline-none focus:border-indigo-500"
                />
              </div>
            </div>
          </div>

          {/* 9:16 Framing & Resolution */}
          <div className="saas-card rounded-2xl p-5 space-y-4">
            <h2 className="text-sm font-bold text-white flex items-center gap-2">
              <Video className="h-4 w-4 text-purple-400" />
              <span>Framing & Resolution</span>
            </h2>
            <button type="button" className="saas-btn-secondary" onClick={()=>setFramingStyle("preserve")}>Keep original aspect ratio</button>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <span className="text-xs text-gray-400 font-semibold">Framing Style</span>
                <div className="mt-2 flex gap-2">
                  <button
                    type="button"
                    onClick={() => setFramingStyle("center")}
                    className={`flex-1 rounded-lg border p-2 text-center text-xs font-medium transition ${
                      framingStyle === "center"
                        ? "border-indigo-500 bg-indigo-500/20 text-white"
                        : "border-white/10 text-gray-400"
                    }`}
                  >
                    Center 9:16 Crop
                  </button>
                  <button
                    type="button"
                    onClick={() => setFramingStyle("blur_background")}
                    className={`flex-1 rounded-lg border p-2 text-center text-xs font-medium transition ${
                      framingStyle === "blur_background"
                        ? "border-indigo-500 bg-indigo-500/20 text-white"
                        : "border-white/10 text-gray-400"
                    }`}
                  >
                    Blurred Backdrop
                  </button>
                </div>
              </div>

              <div>
                <span className="text-xs text-gray-400 font-semibold">Export Quality</span>
                <div className="mt-2 flex gap-2">
                  <button
                    type="button"
                    onClick={() => setResolution("1080p")}
                    className={`flex-1 rounded-lg border p-2 text-center text-xs font-medium transition ${
                      resolution === "1080p"
                        ? "border-purple-500 bg-purple-500/20 text-white"
                        : "border-white/10 text-gray-400"
                    }`}
                  >
                    1080p (Full HD)
                  </button>
                  <button
                    type="button"
                    onClick={() => setResolution("720p")}
                    className={`flex-1 rounded-lg border p-2 text-center text-xs font-medium transition ${
                      resolution === "720p"
                        ? "border-purple-500 bg-purple-500/20 text-white"
                        : "border-white/10 text-gray-400"
                    }`}
                  >
                    720p (Fast)
                  </button>
                </div>
              </div>
            </div>
          </div>

          {/* Captions Studio */}
          <div className="saas-card rounded-2xl p-5 space-y-4">
            <h2 className="text-sm font-bold text-white flex items-center gap-2">
              <Palette className="h-4 w-4 text-yellow-400" />
              <span>Captions Theme</span>
            </h2>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
              {["Modern Pop", "Minimal Clean", "Neon Viral", "Classic Subtitle"].map((preset) => (
                <button
                  key={preset}
                  type="button"
                  onClick={() => setCaptionPreset(preset)}
                  className={`rounded-xl border p-2.5 text-center text-xs font-medium transition ${
                    captionPreset === preset
                      ? "border-yellow-500 bg-yellow-500/15 text-white shadow-sm"
                      : "border-white/10 bg-white/5 text-gray-400 hover:text-white"
                  }`}
                >
                  {preset}
                </button>
              ))}
            </div>
          </div>

          {/* Multilingual Transcript & Captions Editor */}
          <div className="saas-card rounded-2xl p-5 space-y-3 border border-indigo-500/20">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-bold text-white flex items-center gap-2">
                <Globe className="h-4 w-4 text-indigo-400" />
                <span>Transcript & Captions (Multilingual)</span>
              </h2>
              <span className="rounded-full bg-indigo-500/10 px-2.5 py-0.5 text-[10px] font-semibold text-indigo-300 border border-indigo-500/20 uppercase">
                {clipLanguage} Script
              </span>
            </div>
            <p className="text-xs text-gray-400">
              Review and edit spoken words in Telugu, Hindi, or English. HarfBuzz renders complex conjuncts and accents accurately.
            </p>
            <div className="flex flex-wrap gap-2" role="group" aria-label="Transcript version">
              <button className="btn-secondary text-xs" aria-pressed={transcriptVersion==='automatic'} disabled={isSavingTranscript} onClick={()=>selectTranscriptVersion('automatic')}>Automatic Transcript</button>
              <button className="btn-secondary text-xs" aria-pressed={transcriptVersion==='edited'} disabled={isSavingTranscript} onClick={()=>selectTranscriptVersion('edited')}>My Edited Version</button>
            </div>
            {transcriptVersion==='automatic'?<>
              <textarea aria-label="Automatic Transcript" readOnly rows={5} value={transcriptVersions?.automatic?.full_text||''} className="saas-input w-full"/>
              <p className="text-xs text-gray-400">Whisper's saved version is read-only. Regenerate only when you request it; your saved edited version stays intact.</p>

            </>:<>
              <label className="flex gap-2 text-xs"><input type="checkbox" checked={editTimings} onChange={e=>{if(e.target.checked && transcriptText!==(transcriptVersions?.edited?.full_text||transcriptVersions?.automatic?.full_text||'')){setTranscriptSavedMsg('Save text changes before switching to timestamp editing.');return;}setEditTimings(e.target.checked);}}/>Edit segment timestamps and text</label>
              {editTimings?<div className="space-y-2 max-h-80 overflow-auto">{timedSegments.map((segment,index)=><div key={index} className="space-y-1 border border-white/10 p-2 rounded"><div className="flex gap-2">{['start','end'].map(key=><label key={key} className="text-xs">{key}<input aria-label={`Segment ${index+1} ${key}`} className="saas-input w-24" type="number" min="0" step="0.01" value={segment[key]} onChange={e=>setTimedSegments(rows=>rows.map((row,i)=>i===index?{...row,[key]:Number(e.target.value),words:[]}:row))}/></label>)}</div><textarea aria-label={`Segment ${index+1} text`} className="saas-input w-full" value={segment.text} onChange={e=>setTimedSegments(rows=>rows.map((row,i)=>i===index?{...row,text:e.target.value,words:[]}:row))}/></div>)}</div>:
              <textarea aria-label="My Edited Version" rows={5} value={transcriptText} onChange={e=>setTranscriptText(e.target.value)} className="saas-input w-full"/>}
              <p className="text-xs text-gray-400">Text-only edits keep segment boundaries and redistribute changed words within them. Use timestamp editing for precise segment timing. Save before export.</p>
              <button className="btn-secondary text-xs" disabled={isSavingTranscript} onClick={handleSaveTranscript}>{isSavingTranscript?'Saving…':'Save Changes'}</button>
            </>}
              <button className="btn-secondary text-xs" onClick={async()=>{if(!confirm('Regenerate Automatic Transcript with local Whisper? Your saved edits will be preserved.'))return;const res=await api.post(`/api/projects/${clip.project_id}/retranscribe`,{language:clip.language||'auto',model_size:transcriptVersions?.transcription_model||'base'});if(res.ok)router.push(`/projects/${clip.project_id}/processing`);else setTranscriptSavedMsg(res.error||'Unable to regenerate.');}}>Regenerate Automatic Transcript</button>
            {transcriptSavedMsg&&<p role="status" className="text-xs text-indigo-200">{transcriptSavedMsg}</p>}

          </div>

          {/* CUSTOM WATERMARK STUDIO */}
          <div className="saas-card rounded-2xl p-5 space-y-5 border border-pink-500/20">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-bold text-white flex items-center gap-2">
                <Shield className="h-4 w-4 text-pink-400" />
                <span>Custom Watermark Studio</span>
              </h2>
              <button
                type="button"
                onClick={() => handleSaveAsBrandKit(false)}
                className="text-xs font-semibold text-pink-400 hover:text-pink-300"
              >
                + Save as Brand Kit
              </button>
            </div>

            <div className="flex flex-wrap gap-3 text-xs"><button type="button" onClick={()=>{setWatermarkScale(0.18);setWatermarkStyle({...watermarkStyle,max_width:0.84,max_height:0.13});}}>Fit to Frame</button><button type="button" onClick={()=>setWatermarkScale(0.18)}>Reset Size</button><button type="button" onClick={()=>{setWatermarkPosition('top_center');setWatermarkStyle({...watermarkStyle,offset_x:0,offset_y:0});}}>Center Watermark</button><button type="button" onClick={()=>handleSaveAsBrandKit(true)}>Save as Default</button><button type="button" onClick={handleSave}>Apply to This Video</button></div>
            {/* Watermark Type Selector */}
            <div className="grid grid-cols-4 gap-2">
              {[
                { id: "none", label: "No Watermark" },
                { id: "text", label: "Text Watermark" },
                { id: "logo", label: "Logo Only" },
                { id: "both", label: "Logo & Text" },
              ].map((t) => (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => setWatermarkType(t.id as any)}
                  className={`rounded-xl border p-2 text-center text-xs font-medium transition ${
                    watermarkType === t.id
                      ? "border-pink-500 bg-pink-500/20 text-white"
                      : "border-white/10 bg-white/5 text-gray-400 hover:text-white"
                  }`}
                >
                  {t.label}
                </button>
              ))}
            </div>

            {watermarkType !== "none" && (
              <div className="space-y-4 pt-2">
                {/* Text Watermark Input */}
                {(watermarkType === "text" || watermarkType === "both") && (
                  <div>
                    <label className="text-xs text-gray-400 font-semibold">Creator Handle / Text</label>
                    <input
                      type="text"
                      value={watermarkText}
                      onChange={(e) => setWatermarkText(e.target.value)}
                      placeholder="@MyCreatorChannel"
                      className="mt-1 w-full rounded-lg border border-white/10 bg-white/5 px-3 py-2 text-xs text-white focus:outline-none focus:border-pink-500"
                    />
                  </div>
                )}

                {/* Logo Upload Input */}
                {(watermarkType === "logo" || watermarkType === "both") && (
                  <div>
                    <label className="text-xs text-gray-400 font-semibold">Custom Logo (PNG, Transparent PNG, JPEG, SVG)</label>
                    <input
                      ref={logoInputRef}
                      type="file"
                      accept="image/png,image/jpeg,image/svg+xml"
                      className="hidden"
                      onChange={handleLogoUpload}
                    />
                    <div className="mt-1 flex items-center gap-3">
                      <button
                        type="button"
                        onClick={() => logoInputRef.current?.click()}
                        className="btn-secondary text-xs py-1.5 px-3"
                      >
                        <Upload className="h-3.5 w-3.5" />
                        <span>Upload Logo</span>
                      </button>
                      {watermarkLogoPreview && (
                        <div className="flex items-center gap-2 rounded-lg bg-black/60 p-1.5 border border-white/10">
                          <img src={watermarkLogoPreview} alt="Logo preview" className="h-6 w-auto object-contain" />
                          <span className="text-[10px] text-gray-400">Attached</span>
                        </div>
                      )}
                    </div>
                  </div>
                )}

                {/* 3x3 Position Selector */}
                <div>
                  <label className="text-xs text-gray-400 font-semibold block mb-2">
                    3×3 Watermark Position Matrix
                  </label>
                  <div className="grid grid-cols-3 gap-1.5 max-w-[240px]">
                    {[
                      { id: "top_left", label: "↖ Top L" },
                      { id: "top_center", label: "↑ Top C" },
                      { id: "top_right", label: "↗ Top R" },
                      { id: "middle_left", label: "← Mid L" },
                      { id: "center", label: "• Center" },
                      { id: "middle_right", label: "→ Mid R" },
                      { id: "bottom_left", label: "↙ Btm L" },
                      { id: "bottom_center", label: "↓ Btm C" },
                      { id: "bottom_right", label: "↘ Btm R" },
                    ].map((pos) => (
                      <button
                        key={pos.id}
                        type="button"
                        aria-pressed={watermarkPosition === pos.id}
                        disabled={isRendering}
                        onClick={() => selectWatermarkPosition(pos.id)}
                        className={`rounded-lg border py-1.5 text-center text-[11px] font-medium transition ${
                          watermarkPosition === pos.id
                            ? "border-pink-500 bg-pink-500/25 text-white font-bold"
                            : "border-white/10 bg-white/5 text-gray-400 hover:text-white"
                        }`}
                      >
                        {pos.label}
                      </button>
                    ))}
                  </div>
                </div>

                <p role="status" className="text-xs text-indigo-200">{positionSaving?"Saving position…":positionMessage}</p>
                {/* Opacity & Scale Sliders */}
                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <div className="flex justify-between text-xs text-gray-400 mb-1">
                      <span>Opacity</span>
                      <span>{Math.round(watermarkOpacity * 100)}%</span>
                    </div>
                    <input
                      type="range"
                      min="0.2"
                      max="1.0"
                      step="0.05"
                      value={watermarkOpacity}
                      onChange={(e) => setWatermarkOpacity(parseFloat(e.target.value))}
                      className="w-full accent-pink-500 cursor-pointer"
                    />
                  </div>
                  <div>
                    <div className="flex justify-between text-xs text-gray-400 mb-1">
                      <span>Size / Scale</span>
                      <span>{Math.round(watermarkScale * 100)}%</span>
                    </div>
                    <input
                      type="range"
                      min="0.10"
                      max="0.40"
                      step="0.02"
                      value={watermarkScale}
                      onChange={(e) => setWatermarkScale(parseFloat(e.target.value))}
                      className="w-full accent-pink-500 cursor-pointer"
                    />
                  </div>
                </div>

                {/* Timing Selector */}
                <div>
                  <span className="text-xs text-gray-400 font-semibold block mb-2">
                    Watermark Timing
                  </span>
                  <div className="grid grid-cols-3 gap-2">
                    {[
                      { id: "entire", label: "Entire Video" },
                      { id: "intro", label: "Intro Only (0–5s)" },
                      { id: "outro", label: "Outro Only (last 5s)" },
                    ].map((timing) => (
                      <button
                        key={timing.id}
                        type="button"
                        onClick={() => setWatermarkTiming(timing.id)}
                        className={`rounded-lg border py-1.5 text-center text-xs font-medium transition ${
                          watermarkTiming === timing.id
                            ? "border-pink-500 bg-pink-500/20 text-white"
                            : "border-white/10 bg-white/5 text-gray-400"
                        }`}
                      >
                        {timing.label}
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            )}
          </div>
          <section className="saas-card rounded-2xl p-6 space-y-4">
            <section className="space-y-3"><h2 className="text-lg font-semibold">Subtitle styling</h2><label className="block text-sm">Vertical caption position<input type="range" className="w-full" min="0.55" max="0.76" step="0.005" value={captionStyle.position_y} onChange={e=>setCaptionStyle({...captionStyle,position_y:Number(e.target.value)})}/></label><label className="block text-sm">Caption size<input type="range" className="w-full" min="0.7" max="1.3" step="0.05" value={captionStyle.font_scale} onChange={e=>setCaptionStyle({...captionStyle,font_scale:Number(e.target.value)})}/></label><label className="block text-sm">Caption color<input type="color" className="block" value={captionStyle.text_color_hex||'#ffffff'} onChange={e=>setCaptionStyle({...captionStyle,text_color_hex:e.target.value})}/></label><p className="text-xs text-gray-400">Save and render to inspect final subtitles. Position is limited to keep text clear of top branding and bottom graphics.</p></section><h2 className="text-lg font-semibold">Branding layout</h2><label className="block text-sm">Watermark font<select className="saas-input w-full" value={['noto_telugu','noto_devanagari'].includes(watermarkStyle.font)?watermarkStyle.font:'auto'} onChange={e=>setWatermarkStyle({...watermarkStyle,font:e.target.value})}><option value="auto">Automatic script font</option><option value="noto_telugu">Noto Sans Telugu · Latin variant</option><option value="noto_devanagari">Noto Sans Devanagari · Latin variant</option></select></label><p className="text-xs text-gray-400">Telugu and Hindi keep the font required for correct shaping.</p>
            <label className="flex gap-3"><input type="checkbox" checked={watermarkStyle.shadow} onChange={e=>setWatermarkStyle({...watermarkStyle,shadow:e.target.checked})}/>Watermark shadow</label>
            <p className="text-sm text-gray-400">Top Center is the default. Safe zones keep branding and engagement graphics clear of captions.</p>
            {([['background_color','Background color'],['border_color','Border color']] as const).map(([key,label])=><label className="block" key={key}>{label}<input className="ml-3" type="color" value={watermarkStyle[key]} onChange={e=>setWatermarkStyle({...watermarkStyle,[key]:e.target.value})}/></label>)}
            {([['background_opacity','Background opacity',0,1],['radius','Corner radius',0,120],['border_width','Border width',0,8],['max_width','Maximum width',0.1,0.9],['max_height','Maximum height',0.03,0.2],['top_margin','Top margin',0.02,0.2],['offset_x','Horizontal offset',-0.5,0.5],['offset_y','Vertical offset',-0.5,0.5]] as const).map(([key,label,min,max])=><label className="block" key={key}>{label}<input className="block w-full" type="range" min={min} max={max} step={(max-min)/100} value={watermarkStyle[key]} onChange={e=>setWatermarkStyle({...watermarkStyle,[key]:Number(e.target.value)})}/></label>)}
          </section>
          <a className="saas-btn-secondary mb-4 inline-flex" href={`/timeline/${clipId}`}>Edit scenes, long-form canvas & chapters</a>
            <VoiceControls value={voiceSettings} onChange={setVoiceSettings} clipId={clipId} projectId={clip?.project_id} creationMode={clip?.creation_mode}/>
          <SocialOverlayControls value={engagement} onChange={setEngagement}/>
          <button className="saas-btn-primary w-full" onClick={async()=>{
            const res=await api.post(`/api/projects/${clip.project_id}/apply-overlays`,{watermark_config:watermark,engagement_config:engagement});
            setSaveMessage(res.ok ? res.data.message : res.error || "Unable to apply branding");
          }}>Apply branding to all Shorts</button>

        </div>
      </div>
    </div>
  );
}
