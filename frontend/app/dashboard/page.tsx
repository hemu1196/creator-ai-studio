"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  FolderGit2, Plus, Clock, Video, Trash2, ArrowRight,
  Sparkles, CheckCircle2, AlertTriangle, Layers
} from "lucide-react";

export default function DashboardPage() {
  const [projects, setProjects] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  const fetchProjects = async () => {
    try {
      const res = await fetch("/api/projects");
      const data = await res.json();
      if (Array.isArray(data)) setProjects(data);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchProjects();
  }, []);

  const handleDelete = async (id: string, e: React.MouseEvent) => {
    e.preventDefault();
    e.stopPropagation();
    if (!confirm("Are you sure you want to delete this project?")) return;

    try {
      await fetch(`/api/projects/${id}`, { method: "DELETE" });
      fetchProjects();
    } catch (err) {
      console.error(err);
    }
  };

  return (
    <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6 lg:px-8">
      {/* Header */}
      <div className="flex flex-col justify-between gap-4 border-b border-white/10 pb-6 sm:flex-row sm:items-center">
        <div>
          <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-indigo-400 mb-2">
            <FolderGit2 className="h-3.5 w-3.5" />
            <span>Workspace Overview</span>
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-white sm:text-3xl">
            My Projects
          </h1>
          <p className="mt-1 text-sm text-gray-400">
            All your uploaded long-form videos, generated Shorts, and rendered export history.
          </p>
        </div>

        <Link
          href="/studio/new"
          className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-indigo-500 to-purple-600 px-4 py-2.5 text-xs font-bold text-white shadow-lg hover:opacity-95"
        >
          <Plus className="h-4 w-4" />
          <span>New Video</span>
        </Link>
      </div>

      {loading ? (
        <div className="flex min-h-[40vh] items-center justify-center">
          <div className="h-8 w-8 animate-spin rounded-full border-2 border-indigo-500 border-t-transparent" />
        </div>
      ) : projects.length === 0 ? (
        <div className="mt-12 glass-card flex flex-col items-center justify-center rounded-2xl border border-dashed border-white/15 p-12 text-center">
          <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-indigo-500/10 text-indigo-400 mb-4">
            <Video className="h-7 w-7" />
          </div>
          <h3 className="text-base font-bold text-white">No projects yet</h3>
          <p className="mt-1 text-xs text-gray-400 max-w-sm">
            Upload your first video to generate AI highlight clips, subtitles, and watermarked Shorts.
          </p>
          <Link
            href="/studio/new"
            className="mt-5 inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white shadow hover:bg-indigo-500"
          >
            <Plus className="h-3.5 w-3.5" />
            <span>Create First Project</span>
          </Link>
        </div>
      ) : (
        <div className="mt-8 grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {projects.map((p) => {
            const isProcessing = p.status === "processing" || p.status === "uploaded";
            const isFailed = p.status === "failed";
            const targetUrl = isProcessing
              ? `/projects/${p.id}/processing`
              : `/projects/${p.id}`;

            return (
              <Link
                key={p.id}
                href={targetUrl}
                className="glass-card group flex flex-col justify-between overflow-hidden rounded-2xl border border-white/10 p-5 transition hover:border-indigo-500/40 hover:bg-white/[0.03]"
              >
                <div>
                  <div className="flex items-center justify-between">
                    <span
                      className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[10px] font-bold ${
                        isProcessing
                          ? "bg-amber-500/15 text-amber-300 border border-amber-500/30"
                          : isFailed
                          ? "bg-red-500/15 text-red-300 border border-red-500/30"
                          : "bg-emerald-500/15 text-emerald-300 border border-emerald-500/30"
                      }`}
                    >
                      {isProcessing && <div className="h-1.5 w-1.5 animate-ping rounded-full bg-amber-400" />}
                      <span className="capitalize">{p.status}</span>
                    </span>

                    <button
                      type="button"
                      onClick={(e) => handleDelete(p.id, e)}
                      className="rounded-lg p-1 text-gray-500 hover:bg-white/10 hover:text-red-400"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>

                  <h3 className="mt-3 text-base font-bold text-white group-hover:text-indigo-300 transition line-clamp-1">
                    {p.title}
                  </h3>
                  <p className="mt-1 text-xs text-gray-400 line-clamp-1">
                    {p.source_filename}
                  </p>

                  <div className="mt-4 flex items-center justify-between text-[11px] text-gray-400 border-t border-white/5 pt-3">
                    <span>{Math.floor(p.duration / 60)}m {Math.floor(p.duration % 60)}s</span>
                    <span>{p.clips?.length || 0} Shorts</span>
                  </div>
                </div>

                <div className="mt-4 flex items-center justify-between border-t border-white/10 pt-3 text-xs font-semibold text-indigo-400">
                  <span>{isProcessing ? "View Progress" : "Open Project"}</span>
                  <ArrowRight className="h-3.5 w-3.5 group-hover:translate-x-1 transition" />
                </div>
              </Link>
            );
          })}
        </div>
      )}
    </div>
  );
}
