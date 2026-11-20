"use client";

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import {
  Sparkles, CheckCircle2, Clock, AlertTriangle, RefreshCw,
  Film, Mic, Wand2, Video
} from "lucide-react";
import { api } from "@/lib/api";

export default function ProcessingPage() {
  const { id } = useParams() as { id: string };
  const router = useRouter();

  const [project, setProject] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let interval: any = null;

    const fetchStatus = async () => {
      try {
        const res = await api.get(`/api/projects/${id}`);
        if (!res.ok) throw new Error(res.error || "Could not fetch project status.");
        const data = res.data;
        setProject(data);

        if (data?.status === "completed") {
          setTimeout(() => {
            router.push(`/projects/${id}`);
          }, 800);
        } else if (data?.status === "failed") {
          setError(data.error_message || "Video processing encountered an issue.");
        }
      } catch (err: any) {
        setError(err.message);
      }
    };

    fetchStatus();
    interval = setInterval(fetchStatus, 1500);

    return () => clearInterval(interval);
  }, [id, router]);

  const handleRetry = async () => {
    setError(null);
    try {
      await api.post(`/api/projects/${id}/retry`);
    } catch (err: any) {
      setError(err.message);
    }
  };

  const stages = [
    { name: "Analyzing Video Format", desc: "Inspecting duration, FPS, and stream metadata", icon: Film, threshold: 20 },
    { name: "Transcribing Speech", desc: "Local Whisper speech-to-text with word timestamps", icon: Mic, threshold: 50 },
    { name: "Highlight Detection & Scoring", desc: "Extracting 75–90s high-retention moments", icon: Wand2, threshold: 75 },
    { name: "Generating 9:16 Previews", desc: "Reframing video and creating thumbnails", icon: Video, threshold: 90 },
  ];

  const currentProgress = project?.progress || 10;

  return (
    <div className="mx-auto flex min-h-[75vh] max-w-2xl flex-col items-center justify-center px-4 py-12 text-center">
      {/* Animated Glowing Ring */}
      <div className="relative mb-8 flex h-24 w-24 items-center justify-center">
        <div className="absolute inset-0 animate-ping rounded-full bg-indigo-500/20" />
        <div className="relative flex h-20 w-20 items-center justify-center rounded-2xl bg-gradient-to-tr from-indigo-500 via-purple-500 to-pink-500 text-white shadow-xl shadow-indigo-500/30">
          <Sparkles className="h-10 w-10 animate-pulse" />
        </div>
      </div>

      <h1 className="text-2xl font-bold text-white sm:text-3xl">
        AI Video Processing Engine
      </h1>
      <p className="mt-2 text-sm text-gray-400">
        {project?.title || "Analyzing your long-form video..."}
      </p>

      {project && (
        <div className="mt-3 flex items-center justify-center gap-2 flex-wrap">
          <span className="inline-flex items-center gap-1 rounded-full border border-indigo-500/30 bg-indigo-500/10 px-2.5 py-1 text-[11px] font-medium text-indigo-300">
            Language: {project.detected_language ? `${project.detected_language.toUpperCase()} (Detected)` : project.language === "auto" ? "Auto Detecting..." : project.language.toUpperCase()}
          </span>
          <span className="inline-flex items-center gap-1 rounded-full border border-purple-500/30 bg-purple-500/10 px-2.5 py-1 text-[11px] font-medium text-purple-300">
            Model: Whisper {project.transcription_model || "base"}
          </span>
        </div>
      )}

      {/* Progress Bar */}
      <div className="mt-8 w-full max-w-md">
        <div className="flex items-center justify-between text-xs text-gray-400 mb-2">
          <span className="font-semibold text-indigo-400">{project?.current_stage || "Processing..."}</span>
          <span>{currentProgress}%</span>
        </div>
        <div className="h-3 w-full overflow-hidden rounded-full bg-white/10 p-0.5">
          <div
            className="h-full rounded-full bg-gradient-to-r from-indigo-500 via-purple-500 to-pink-500 transition-all duration-500"
            style={{ width: `${currentProgress}%` }}
          />
        </div>
      </div>

      {/* Real Stages List */}
      <div className="mt-10 w-full max-w-md space-y-3 text-left">
        {stages.map((st, i) => {
          const Icon = st.icon;
          const isDone = currentProgress > st.threshold;
          const isCurrent = currentProgress <= st.threshold && (i === 0 || currentProgress > stages[i - 1].threshold);

          return (
            <div
              key={st.name}
              className={`saas-card flex items-center gap-3.5 rounded-xl p-3.5 transition ${
                isDone
                  ? "border-emerald-500/20 bg-emerald-500/5 text-gray-300"
                  : isCurrent
                  ? "border-indigo-500/40 bg-indigo-500/10 text-white shadow-sm"
                  : "border-white/5 bg-white/[0.02] text-gray-500"
              }`}
            >
              <div
                className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-lg ${
                  isDone
                    ? "bg-emerald-500/20 text-emerald-400"
                    : isCurrent
                    ? "bg-indigo-500/20 text-indigo-400"
                    : "bg-white/5 text-gray-500"
                }`}
              >
                {isDone ? <CheckCircle2 className="h-5 w-5" /> : <Icon className="h-5 w-5" />}
              </div>
              <div className="flex-1">
                <div className="text-xs font-semibold">{st.name}</div>
                <div className="text-[11px] text-gray-400">{st.desc}</div>
              </div>
            </div>
          );
        })}
      </div>

      {/* Error state */}
      {error && (
        <div className="mt-8 rounded-xl border border-red-500/30 bg-red-500/10 p-4 text-xs text-red-300 max-w-md">
          <div className="flex items-center gap-2 font-semibold">
            <AlertTriangle className="h-4 w-4 shrink-0 text-red-400" />
            <span>Processing Interrupted</span>
          </div>
          <p className="mt-1 text-red-400">{error}</p>
          <button
            onClick={handleRetry}
            className="mt-3 inline-flex items-center gap-1.5 rounded-lg bg-red-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-red-500"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            <span>Retry Processing</span>
          </button>
        </div>
      )}
    </div>
  );
}
