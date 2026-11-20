"use client";

import { useEffect, useState, useRef } from "react";
import {
  Palette, Plus, Trash2, CheckCircle2, Shield, Upload,
  Star, Sparkles, Layers, Sliders
} from "lucide-react";

export default function BrandKitPage() {
  const logoInputRef = useRef<HTMLInputElement>(null);

  const [brandKits, setBrandKits] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [showCreateModal, setShowCreateModal] = useState(false);

  // New kit form state
  const [name, setName] = useState("");
  const [textWatermark, setTextWatermark] = useState("@MyCreatorChannel");
  const [logoPath, setLogoPath] = useState<string | null>(null);
  const [logoPreview, setLogoPreview] = useState<string | null>(null);
  const [watermarkType, setWatermarkType] = useState<"text" | "logo" | "both">("both");
  const [position, setPosition] = useState("top_right");
  const [scale, setScale] = useState(0.18);
  const [opacity, setOpacity] = useState(0.85);
  const [color, setColor] = useState("#FFFFFF");
  const [font, setFont] = useState("Arial-Bold");
  const [timingMode, setTimingMode] = useState("entire");
  const [captionPreset, setCaptionPreset] = useState("Modern Pop");
  const [primaryColor, setPrimaryColor] = useState("#6366F1");
  const [secondaryColor, setSecondaryColor] = useState("#EC4899");
  const [isDefault, setIsDefault] = useState(false);

  const fetchKits = async () => {
    try {
      const res = await fetch("/api/brand-kits");
      const data = await res.json();
      if (Array.isArray(data)) setBrandKits(data);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchKits();
  }, []);

  const handleLogoUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    const fd = new FormData();
    fd.append("file", file);

    try {
      const res = await fetch("/api/watermark/upload-logo", { method: "POST", body: fd });
      const data = await res.json();
      setLogoPath(data.logo_path);
      setLogoPreview(data.preview_url);
    } catch (err) {
      console.error(err);
    }
  };

  const handleCreateKit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;

    const payload = {
      name,
      logo_path: logoPath,
      text_watermark: textWatermark,
      watermark_type: watermarkType,
      position,
      pos_x: 0.85,
      pos_y: 0.05,
      scale,
      opacity,
      color,
      font,
      timing_mode: timingMode,
      timing_start: 0.0,
      timing_end: 0.0,
      caption_preset: captionPreset,
      brand_primary_color: primaryColor,
      brand_secondary_color: secondaryColor,
      is_default: isDefault,
    };

    try {
      await fetch("/api/brand-kits", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      setShowCreateModal(false);
      setName("");
      fetchKits();
    } catch (err) {
      console.error(err);
    }
  };

  const handleDeleteKit = async (id: string) => {
    if (!confirm("Delete this Brand Kit?")) return;
    try {
      await fetch(`/api/brand-kits/${id}`, { method: "DELETE" });
      fetchKits();
    } catch (err) {
      console.error(err);
    }
  };

  return (
    <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6 lg:px-8">
      <div className="flex flex-col justify-between gap-4 border-b border-white/10 pb-6 sm:flex-row sm:items-center">
        <div>
          <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-pink-400 mb-2">
            <Palette className="h-3.5 w-3.5" />
            <span>Brand Identity & Watermark Presets</span>
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-white sm:text-3xl">
            Brand Kit Studio
          </h1>
          <p className="mt-1 text-sm text-gray-400">
            Define reusable creator watermarks, logos, typography, and caption styles that persist across sessions.
          </p>
        </div>

        <button
          type="button"
          onClick={() => setShowCreateModal(true)}
          className="flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-pink-500 to-purple-600 px-4 py-2.5 text-xs font-bold text-white shadow-lg hover:opacity-95"
        >
          <Plus className="h-4 w-4" />
          <span>New Brand Kit</span>
        </button>
      </div>

      {/* Brand Kits Grid */}
      <div className="mt-8 grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3">
        {brandKits.map((kit) => (
          <div
            key={kit.id}
            className={`glass-card relative flex flex-col justify-between rounded-2xl p-6 transition hover:border-pink-500/40 ${
              kit.is_default ? "border-pink-500/50 bg-pink-500/[0.04]" : ""
            }`}
          >
            <div>
              <div className="flex items-center justify-between">
                <h3 className="text-base font-bold text-white">{kit.name}</h3>
                {kit.is_default && (
                  <span className="flex items-center gap-1 rounded-full bg-pink-500/20 px-2.5 py-0.5 text-[10px] font-bold text-pink-300 border border-pink-500/30">
                    <Star className="h-3 w-3 fill-pink-300" />
                    <span>Default</span>
                  </span>
                )}
              </div>

              {/* Visual Branding Card Simulation */}
              <div className="mt-4 rounded-xl border border-white/10 bg-black/60 p-4">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    {kit.logo_path && (
                      <img
                        src={`/storage/watermarks/${kit.logo_path.split("/").pop()}`}
                        alt="Logo"
                        className="h-6 w-auto object-contain"
                      />
                    )}
                    <span className="text-xs font-bold text-white">
                      {kit.text_watermark || kit.name}
                    </span>
                  </div>
                  <span className="text-[10px] text-gray-400 capitalize">{kit.position.replace("_", " ")}</span>
                </div>

                <div className="mt-3 flex items-center justify-between border-t border-white/5 pt-3 text-[11px] text-gray-400">
                  <span>Opacity: {Math.round(kit.opacity * 100)}%</span>
                  <span>Captions: {kit.caption_preset}</span>
                </div>
              </div>
            </div>

            <div className="mt-6 flex items-center justify-between border-t border-white/10 pt-4">
              <span className="text-[11px] text-gray-500 capitalize">{kit.watermark_type} watermark</span>
              <button
                type="button"
                onClick={() => handleDeleteKit(kit.id)}
                className="rounded-lg p-1.5 text-gray-400 hover:bg-white/10 hover:text-red-400"
              >
                <Trash2 className="h-4 w-4" />
              </button>
            </div>
          </div>
        ))}
      </div>

      {/* Create Modal */}
      {showCreateModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm">
          <div className="glass-card max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-2xl border border-white/15 p-6 shadow-2xl">
            <h2 className="text-lg font-bold text-white">Create Reusable Brand Kit</h2>
            <form onSubmit={handleCreateKit} className="mt-4 space-y-4">
              <div>
                <label className="text-xs font-semibold text-gray-300">Brand Kit Name</label>
                <input
                  type="text"
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="e.g. YouTube Main Channel"
                  className="mt-1 w-full rounded-lg border border-white/10 bg-white/5 px-3 py-2 text-xs text-white"
                />
              </div>

              <div>
                <label className="text-xs font-semibold text-gray-300">Creator Handle / Text</label>
                <input
                  type="text"
                  value={textWatermark}
                  onChange={(e) => setTextWatermark(e.target.value)}
                  placeholder="@ChannelName"
                  className="mt-1 w-full rounded-lg border border-white/10 bg-white/5 px-3 py-2 text-xs text-white"
                />
              </div>

              <div>
                <label className="text-xs font-semibold text-gray-300">Custom Logo (PNG, SVG, JPEG)</label>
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
                    className="flex items-center gap-1.5 rounded-lg border border-white/10 bg-white/5 px-3 py-2 text-xs font-semibold text-white hover:bg-white/10"
                  >
                    <Upload className="h-3.5 w-3.5" />
                    <span>Upload Logo Image</span>
                  </button>
                  {logoPreview && (
                    <img src={logoPreview} alt="Logo" className="h-7 w-auto object-contain rounded bg-black/60 p-1" />
                  )}
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="text-xs font-semibold text-gray-300">Default Position</label>
                  <select
                    value={position}
                    onChange={(e) => setPosition(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-white/10 bg-[#161822] px-3 py-1.5 text-xs text-white"
                  >
                    <option value="top_right">Top Right</option>
                    <option value="top_left">Top Left</option>
                    <option value="bottom_right">Bottom Right</option>
                    <option value="bottom_left">Bottom Left</option>
                    <option value="center">Center</option>
                  </select>
                </div>
                <div>
                  <label className="text-xs font-semibold text-gray-300">Caption Style</label>
                  <select
                    value={captionPreset}
                    onChange={(e) => setCaptionPreset(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-white/10 bg-[#161822] px-3 py-1.5 text-xs text-white"
                  >
                    <option value="Modern Pop">Modern Pop</option>
                    <option value="Minimal Clean">Minimal Clean</option>
                    <option value="Neon Viral">Neon Viral</option>
                    <option value="Classic Subtitle">Classic Subtitle</option>
                  </select>
                </div>
              </div>

              <div className="flex items-center gap-2 pt-2">
                <input
                  type="checkbox"
                  id="defaultCheck"
                  checked={isDefault}
                  onChange={(e) => setIsDefault(e.target.checked)}
                  className="rounded border-white/20 bg-white/5 accent-pink-500"
                />
                <label htmlFor="defaultCheck" className="text-xs text-gray-300">
                  Set as Default Brand Kit for new projects
                </label>
              </div>

              <div className="flex justify-end gap-3 pt-4 border-t border-white/10">
                <button
                  type="button"
                  onClick={() => setShowCreateModal(false)}
                  className="rounded-lg px-4 py-2 text-xs font-semibold text-gray-400 hover:text-white"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="rounded-lg bg-pink-600 px-5 py-2 text-xs font-bold text-white shadow-md hover:bg-pink-500"
                >
                  Save Preset
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
