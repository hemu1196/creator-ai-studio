"use client";

import { useEffect, useState } from "react";
import {
  Settings, Cpu, HardDrive, Globe, Film, CheckCircle2, Shield
} from "lucide-react";
import LocalStorage from "@/components/LocalStorage";
import { api } from "@/lib/api";

export default function SettingsPage() {
  const [settings, setSettings] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.get("/api/settings")
      .then((res) => {
        if (res.ok && res.data) setSettings(res.data);
      })
      .catch(console.error)
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="mx-auto max-w-4xl px-4 py-10 sm:px-6 lg:px-8">
      <div className="border-b border-white/10 pb-6">
        <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-indigo-400 mb-2">
          <Settings className="h-3.5 w-3.5" />
          <span>Local Engine Configuration</span>
        </div>
        <h1 className="text-2xl font-bold tracking-tight text-white sm:text-3xl">
          System & AI Settings
        </h1>
        <p className="mt-1 text-sm text-gray-400">
          Core editing runs locally after dependencies and models are installed. Online imports require a connection. Original audio and uploaded narration work locally.
        </p>
      </div>

      <div className="mt-8 space-y-6">
        <LocalStorage />
        {/* AI Transcription Engine Card */}
        <div className="saas-card rounded-2xl p-6">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-purple-500/10 text-purple-400">
              <Cpu className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-sm font-bold text-white">Speech-to-Text Transcription</h2>
              <p className="text-xs text-gray-400">Local Whisper-compatible neural transcription model</p>
            </div>
          </div>

          <div className="mt-4 space-y-2 border-t border-white/10 pt-4 text-xs">
            <div className="flex items-center justify-between">
              <span className="text-gray-400">Active Engine</span>
              <span className="font-semibold text-white">Whisper Local (CPU; CUDA if available)</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-gray-400">Word-level Timestamps</span>
              <span className="font-semibold text-emerald-400">Enabled (Dynamic Karaoke sync)</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-gray-400">Fallback Resilience</span>
              <span className="font-semibold text-emerald-400">No fabricated transcript fallback</span>
            </div>
          </div>
        </div>

        {/* Video Rendering Configuration Card */}
        <div className="saas-card rounded-2xl p-6">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-500/10 text-indigo-400">
              <Film className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-sm font-bold text-white">Video & Subtitle Rendering</h2>
              <p className="text-xs text-gray-400">FFmpeg H.264 / AAC CPU pipeline</p>
            </div>
          </div>

          <div className="mt-4 space-y-2 border-t border-white/10 pt-4 text-xs">
            <div className="flex items-center justify-between">
              <span className="text-gray-400">Default Target Aspect Ratio</span>
              <span className="font-semibold text-white">9:16 Vertical (1080 × 1920)</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-gray-400">Video Encoder</span>
              <span className="font-semibold text-white">H.264 (libx264, 30 FPS, CRF 20)</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-gray-400">Audio Codec</span>
              <span className="font-semibold text-white">AAC Stereo 192 kbps</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-gray-400">Watermark Engine</span>
              <span className="font-semibold text-pink-400">Pillow RGBA + FFmpeg Overlay (Zero platform watermark)</span>
            </div>
          </div>
        </div>

        {/* Multilingual Support Architecture */}
        <div className="saas-card rounded-2xl p-6">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-500/10 text-blue-400">
              <Globe className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-sm font-bold text-white">Multilingual AI & Complex Script Shaping</h2>
              <p className="text-xs text-gray-400">Native Indian & International language processing (V4)</p>
            </div>
          </div>

          <div className="mt-4 flex flex-wrap gap-2 border-t border-white/10 pt-4">
            <span className="rounded-lg bg-emerald-500/20 px-3 py-1 text-xs font-semibold text-emerald-300 border border-emerald-500/30">
              Auto Language Detection (Active)
            </span>
            <span className="rounded-lg bg-indigo-500/20 px-3 py-1 text-xs font-semibold text-indigo-300 border border-indigo-500/30">
              English (Active)
            </span>
            <span className="rounded-lg bg-purple-500/20 px-3 py-1 text-xs font-semibold text-purple-300 border border-purple-500/30">
              Telugu / తెలుగు (Active)
            </span>
            <span className="rounded-lg bg-pink-500/20 px-3 py-1 text-xs font-semibold text-pink-300 border border-pink-500/30">
              Hindi / हिंदी (Active)
            </span>
            <span className="rounded-lg bg-amber-500/20 px-3 py-1 text-xs font-semibold text-amber-300 border border-amber-500/30">
              Mixed Code-Switching (Active)
            </span>
          </div>

          <div className="mt-4 space-y-2 text-xs">
            <div className="flex items-center justify-between">
              <span className="text-gray-400">Complex Script Engine</span>
              <span className="font-semibold text-white">
                {settings?.complex_script_shaping || "HarfBuzz + FreeType + Google Noto (Telugu & Devanagari)"}
              </span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-gray-400">Supported Whisper Models</span>
              <span className="font-semibold text-white">tiny (39M), base (74M), small (244M)</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-gray-400">Audio Preservation</span>
              <span className="font-semibold text-emerald-400">Strict 100% original speaker audio (Zero synthetic dubbing)</span>
            </div>
          </div>
        </div>

        {/* Local Storage Card */}
        <div className="saas-card rounded-2xl p-6">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-500/10 text-emerald-400">
              <HardDrive className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-sm font-bold text-white">Local Storage Directory</h2>
              <p className="text-xs text-gray-400">Where all videos, transcripts, and renders reside</p>
            </div>
          </div>

          <div className="mt-4 border-t border-white/10 pt-4 text-xs font-mono text-gray-300 bg-black/40 p-3 rounded-lg border border-white/5">
            {settings?.storage_root || "storage/ (relative to your checkout)"}
          </div>
        </div>
      </div>
    </div>
  );
}
