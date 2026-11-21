"use client";

import { useState, useEffect } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Sparkles, Video, FolderGit2, Palette, Settings, Plus, Menu, X,
  Activity, CheckCircle2, AlertCircle, Info, ExternalLink, ShieldCheck
} from "lucide-react";
import { checkEngineHealth, EngineStatus } from "@/lib/api";

export default function Navbar() {
  const pathname = usePathname();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [engineStatus, setEngineStatus] = useState<EngineStatus | null>(null);
  const [showStatusModal, setShowStatusModal] = useState(false);

  useEffect(() => {
    checkEngineHealth().then(setEngineStatus);
    const interval = setInterval(() => {
      checkEngineHealth().then(setEngineStatus);
    }, 15000);
    return () => clearInterval(interval);
  }, []);

  const navLinks = [
    { href: "/studio/new", label: "Studio", icon: Video },
    { href: "/dashboard", label: "Projects", icon: FolderGit2 },
    { href: "/brand-kit", label: "Brand Kit", icon: Palette },
    { href: "/copyright", label: "Rights", icon: ShieldCheck },
    { href: "/settings", label: "Settings", icon: Settings },
    { href: "/account", label: "Account", icon: ShieldCheck },
    { href: "/voice-studio", label: "My AI Voices", icon: Activity },
  ];

  return (
    <>
      <header className="sticky top-0 z-50 w-full border-b border-white/10 bg-[#090a10]/90 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
          {/* Brand Logo */}
          <Link href="/" className="flex items-center gap-2.5 transition-opacity hover:opacity-90 no-underline">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-tr from-indigo-500 via-purple-500 to-pink-500 shadow-lg shadow-indigo-500/25">
              <Sparkles className="h-5 w-5 text-white" />
            </div>
            <div className="flex flex-col">
              <span className="text-base font-bold tracking-tight text-white leading-tight">
                HemLLM<span className="gradient-text ml-1">Creator Studio</span>
              </span>
              <span className="text-[10px] font-semibold uppercase tracking-wider text-indigo-400">
                Your creative workspace
              </span>
            </div>
          </Link>

          {/* Center Desktop Navigation */}
          <nav className="hidden xl:flex items-center gap-1.5 rounded-xl border border-white/10 bg-white/[0.03] p-1.5 backdrop-blur-sm">
            {navLinks.map((item) => {
              const Icon = item.icon;
              const isActive = pathname.startsWith(item.href);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={`flex items-center gap-2 rounded-lg px-2 py-1.5 text-xs font-semibold no-underline transition-all ${
                    isActive
                      ? "bg-white/10 text-white shadow-sm"
                      : "text-gray-400 hover:bg-white/5 hover:text-gray-200"
                  }`}
                >
                  <Icon className={`h-4 w-4 ${isActive ? "text-indigo-400" : "text-gray-400"}`} />
                  <span>{item.label}</span>
                </Link>
              );
            })}
          </nav>

          {/* Right Desktop CTA & Status Badge */}
          <div className="flex items-center gap-3">
            {/* Engine Status Pill */}
            <button
              onClick={() => setShowStatusModal(true)}
              className="inline-flex items-center gap-1.5 rounded-full border border-white/10 bg-white/[0.04] px-3 py-1.5 text-[11px] font-medium text-gray-300 transition hover:bg-white/[0.08]"
              title="Click for Engine Details"
            >
              {engineStatus?.online ? (
                <>
                  <span className="h-2 w-2 rounded-full bg-emerald-400 animate-pulse" />
                  <span className="hidden sm:inline text-emerald-300 font-semibold">Engine Online</span>
                </>
              ) : (
                <>
                  <span className="h-2 w-2 rounded-full bg-amber-400" />
                  <span className="hidden sm:inline text-amber-300 font-semibold">Showcase Mode</span>
                </>
              )}
            </button>

            <Link
              href="/studio/new"
              className="hidden sm:inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-indigo-500 via-purple-500 to-pink-500 px-4 py-2 text-xs font-bold text-white shadow-md shadow-indigo-500/25 hover:opacity-95 transition no-underline"
            >
              <Plus className="h-4 w-4" />
              <span>Create video</span>
            </Link>

            {/* Mobile Menu Button */}
            <button
              type="button"
              onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
              className="flex h-9 w-9 items-center justify-center rounded-lg border border-white/10 bg-white/5 text-gray-300 xl:hidden hover:text-white"
              aria-label="Toggle Navigation Menu"
            >
              {mobileMenuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
          </div>
        </div>

        {/* Mobile Drawer */}
        {mobileMenuOpen && (
          <div className="border-b border-white/10 bg-[#0c0e17] px-4 py-4 xl:hidden space-y-2">
            {navLinks.map((item) => {
              const Icon = item.icon;
              const isActive = pathname.startsWith(item.href);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  onClick={() => setMobileMenuOpen(false)}
                  className={`flex items-center gap-3 rounded-lg px-3.5 py-2.5 text-sm font-medium no-underline transition ${
                    isActive
                      ? "bg-indigo-600/20 text-white font-semibold"
                      : "text-gray-400 hover:bg-white/5 hover:text-white"
                  }`}
                >
                  <Icon className={`h-4 w-4 ${isActive ? "text-indigo-400" : "text-gray-400"}`} />
                  <span>{item.label}</span>
                </Link>
              );
            })}
            <div className="pt-2">
              <Link
                href="/studio/new"
                onClick={() => setMobileMenuOpen(false)}
                className="flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-indigo-500 via-purple-500 to-pink-500 py-2.5 text-xs font-bold text-white shadow-md no-underline"
              >
                <Plus className="h-4 w-4" />
                <span>Create video Now</span>
              </Link>
            </div>
          </div>
        )}
      </header>

      {/* Engine Status Modal */}
      {showStatusModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
          <div className="saas-card w-full max-w-lg rounded-2xl p-6 border border-white/15 bg-[#0e121d] text-white shadow-2xl">
            <div className="flex items-center justify-between border-b border-white/10 pb-4">
              <div className="flex items-center gap-2">
                <Activity className="h-5 w-5 text-indigo-400" />
                <h3 className="text-base font-bold text-white">System Architecture & Status</h3>
              </div>
              <button
                onClick={() => setShowStatusModal(false)}
                className="rounded-lg p-1 text-gray-400 hover:bg-white/10 hover:text-white"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="mt-4 space-y-4 text-xs">
              <div className="flex items-center justify-between rounded-xl bg-white/[0.03] p-3 border border-white/5">
                <span className="text-gray-400">Processing Engine</span>
                <span className="font-semibold text-white">Local Whisper + FFmpeg 9.0</span>
              </div>
              <div className="flex items-center justify-between rounded-xl bg-white/[0.03] p-3 border border-white/5">
                <span className="text-gray-400">Current Status</span>
                {engineStatus?.online ? (
                  <span className="inline-flex items-center gap-1.5 font-bold text-emerald-400">
                    <CheckCircle2 className="h-3.5 w-3.5" /> Engine Connected (127.0.0.1:8000)
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1.5 font-bold text-amber-400">
                    <AlertCircle className="h-3.5 w-3.5" /> Vercel Public Showcase Mode
                  </span>
                )}
              </div>
              <div className="rounded-xl bg-indigo-500/10 p-3.5 border border-indigo-500/20 text-gray-300 space-y-2">
                <div className="flex items-center gap-1.5 font-semibold text-indigo-300">
                  <ShieldCheck className="h-4 w-4" />
                  <span>Zero-Cost Local Architecture</span>
                </div>
                <p className="text-[11px] leading-relaxed text-gray-300">
                  Creator AI Studio is built with a zero-cloud-cost model. All heavy speech recognition and 1080p video rendering runs privately on Apple Silicon hardware using local Whisper weights and native FFmpeg.
                </p>
                <p className="text-[11px] leading-relaxed text-gray-400">
                  On this public Vercel showcase, sample UI workflows and presets are interactive. To process long-form videos, run <code className="rounded bg-black/40 px-1 py-0.5 text-indigo-300">./start.sh</code> locally on your Mac or connect via private Tailscale tunnel.
                </p>
              </div>
            </div>

            <div className="mt-6 flex justify-end">
              <button
                onClick={() => setShowStatusModal(false)}
                className="btn-secondary rounded-xl px-4 py-2 text-xs font-semibold"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
