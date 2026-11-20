import Link from "next/link";
import {
  Sparkles, ArrowRight, Video, Wand2, ShieldCheck, Download,
  Layers, CheckCircle, Zap, Palette, Film, Play
} from "lucide-react";

export default function Home() {
  const steps = [
    {
      num: "01",
      title: "Upload Video",
      desc: "Drop any long-form video (MP4, MOV, MKV). Analyzed instantly with local FFprobe.",
      icon: Video,
      color: "from-blue-500 to-indigo-500"
    },
    {
      num: "02",
      title: "Generate Highlights",
      desc: "Local Whisper transcribes speech. Smart ranking extracts up to 7 viral 75–90s moments.",
      icon: Wand2,
      color: "from-purple-500 to-pink-500"
    },
    {
      num: "03",
      title: "Customize & Brand",
      desc: "Add personal watermark, customize active-word captions, and adjust 9:16 vertical crop.",
      icon: Palette,
      color: "from-pink-500 to-rose-500"
    },
    {
      num: "04",
      title: "Download Full HD",
      desc: "Render 1080×1920 MP4s at 30 FPS. Export individually or download all as a ZIP file.",
      icon: Download,
      color: "from-emerald-500 to-teal-500"
    }
  ];

  const templates = [
    { name: "Podcast Shorts", badge: "Conversational", color: "border-indigo-500/30 text-indigo-400" },
    { name: "Educational Shorts", badge: "Insightful", color: "border-blue-500/30 text-blue-400" },
    { name: "Interview Highlights", badge: "Key Wisdom", color: "border-purple-500/30 text-purple-400" },
    { name: "Storytelling", badge: "Narrative Arc", color: "border-pink-500/30 text-pink-400" },
    { name: "Tech Tutorials", badge: "Code & Build", color: "border-cyan-500/30 text-cyan-400" },
    { name: "Motivational", badge: "High Energy", color: "border-amber-500/30 text-amber-400" },
    { name: "Gaming Highlights", badge: "Action Clutches", color: "border-emerald-500/30 text-emerald-400" },
  ];

  return (
    <div className="relative overflow-hidden">
      {/* Background ambient glow */}
      <div className="pointer-events-none absolute -top-40 left-1/2 -z-10 h-[500px] w-[800px] -translate-x-1/2 rounded-full bg-gradient-to-tr from-indigo-600/20 via-purple-600/20 to-pink-600/20 blur-[130px]" />

      {/* Hero Section */}
      <section className="relative px-4 pt-16 pb-20 sm:px-6 lg:px-8">
        <div className="mx-auto max-w-4xl text-center">
          {/* Badge */}
          <div className="inline-flex items-center gap-2 rounded-full border border-indigo-500/30 bg-indigo-500/10 px-4 py-1.5 text-xs font-semibold text-indigo-300 backdrop-blur-md mb-8">
            <Sparkles className="h-3.5 w-3.5 text-indigo-400" />
            <span>Local AI Video Clipping Engine • 100% Free & Unlimited</span>
          </div>

          <h1 className="text-4xl font-extrabold tracking-tight text-white sm:text-6xl sm:leading-[1.15]">
            Turn Long Videos Into <br />
            <span className="gradient-text">Viral 75–90s Shorts</span>
          </h1>

          <p className="mx-auto mt-6 max-w-2xl text-base text-gray-300 sm:text-lg">
            Automatically find high-retention moments, convert landscape footage to 9:16 vertical,
            burn synchronized animated captions, and add your custom creator watermark.
          </p>

          <div className="mt-10 flex flex-col items-center justify-center gap-4 sm:flex-row">
            <Link
              href="/studio/new"
              className="flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-indigo-500 via-purple-500 to-pink-500 px-8 py-3.5 text-base font-semibold text-white shadow-xl shadow-indigo-500/25 transition hover:scale-[1.02] hover:opacity-95 sm:w-auto"
            >
              <Zap className="h-5 w-5" />
              <span>Create Shorts Now</span>
              <ArrowRight className="h-4 w-4" />
            </Link>

            <Link
              href="/dashboard"
              className="flex w-full items-center justify-center gap-2 rounded-xl border border-white/10 bg-white/5 px-6 py-3.5 text-base font-medium text-gray-200 backdrop-blur-sm transition hover:bg-white/10 sm:w-auto"
            >
              <span>View Projects</span>
            </Link>
          </div>

          {/* Quick value badges */}
          <div className="mt-12 flex flex-wrap items-center justify-center gap-6 text-xs text-gray-400">
            <div className="flex items-center gap-1.5">
              <CheckCircle className="h-4 w-4 text-emerald-400" />
              <span>No Cloud API Fees</span>
            </div>
            <div className="flex items-center gap-1.5">
              <CheckCircle className="h-4 w-4 text-emerald-400" />
              <span>Zero Forced Watermarks</span>
            </div>
            <div className="flex items-center gap-1.5">
              <CheckCircle className="h-4 w-4 text-emerald-400" />
              <span>1080p Full HD MP4</span>
            </div>
            <div className="flex items-center gap-1.5">
              <CheckCircle className="h-4 w-4 text-emerald-400" />
              <span>Local Whisper Transcription</span>
            </div>
          </div>
        </div>
      </section>

      {/* 4-Step Visual Section */}
      <section className="border-t border-white/5 bg-[#0c0e15]/70 py-20 px-4 sm:px-6 lg:px-8">
        <div className="mx-auto max-w-6xl">
          <div className="text-center">
            <h2 className="text-2xl font-bold tracking-tight text-white sm:text-3xl">
              Simple 4-Step Creation Workflow
            </h2>
            <p className="mt-2 text-sm text-gray-400">
              From raw long video to published shorts in minutes.
            </p>
          </div>

          <div className="mt-12 grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {steps.map((st) => {
              const Icon = st.icon;
              return (
                <div
                  key={st.num}
                  className="glass-card relative rounded-2xl p-6 transition hover:border-indigo-500/40"
                >
                  <div className={`inline-flex h-12 w-12 items-center justify-center rounded-xl bg-gradient-to-tr ${st.color} text-white shadow-md mb-4`}>
                    <Icon className="h-6 w-6" />
                  </div>
                  <span className="absolute top-6 right-6 text-2xl font-black text-white/10">
                    {st.num}
                  </span>
                  <h3 className="text-lg font-bold text-white">{st.title}</h3>
                  <p className="mt-2 text-xs leading-relaxed text-gray-400">{st.desc}</p>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* Creator Templates Section */}
      <section className="py-20 px-4 sm:px-6 lg:px-8">
        <div className="mx-auto max-w-6xl">
          <div className="flex flex-col items-center justify-between gap-4 md:flex-row">
            <div>
              <h2 className="text-2xl font-bold text-white sm:text-3xl">
                Ready-to-Use Creator Templates
              </h2>
              <p className="mt-1 text-sm text-gray-400">
                Tailored framing, caption styles, and highlight scoring for your niche.
              </p>
            </div>
            <Link
              href="/studio/new"
              className="text-sm font-semibold text-indigo-400 hover:text-indigo-300"
            >
              Explore all templates →
            </Link>
          </div>

          <div className="mt-8 flex flex-wrap gap-3">
            {templates.map((tpl) => (
              <div
                key={tpl.name}
                className="flex items-center gap-2 rounded-xl border border-white/10 bg-white/5 px-4 py-2.5 text-sm backdrop-blur-md"
              >
                <span className="font-semibold text-white">{tpl.name}</span>
                <span className={`rounded-full border px-2 py-0.5 text-[10px] font-medium ${tpl.color}`}>
                  {tpl.badge}
                </span>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Custom Watermark & Brand Kit Feature Spotlight */}
      <section className="border-t border-white/5 bg-gradient-to-b from-[#0e101a] to-[#090a0f] py-20 px-4 sm:px-6 lg:px-8">
        <div className="mx-auto max-w-6xl">
          <div className="grid grid-cols-1 items-center gap-12 lg:grid-cols-2">
            <div>
              <div className="inline-flex items-center gap-2 rounded-full border border-pink-500/30 bg-pink-500/10 px-3.5 py-1 text-xs font-semibold text-pink-400 mb-4">
                <Palette className="h-3.5 w-3.5" />
                <span>Custom Watermark Studio</span>
              </div>
              <h2 className="text-3xl font-extrabold text-white sm:text-4xl">
                Protect Your Content With <br />
                <span className="gradient-text">Your Personal Brand</span>
              </h2>
              <p className="mt-4 text-sm text-gray-300 leading-relaxed">
                Add transparent PNG logos, handles (@ChannelName), or combined watermarks.
                Position them anywhere on a 3×3 matrix with customizable opacity, font, color,
                and precise timing (entire video, intro only, or custom seconds).
              </p>

              <div className="mt-6 space-y-3">
                <div className="flex items-center gap-2 text-sm text-gray-200">
                  <CheckCircle className="h-4 w-4 text-pink-400" />
                  <span>Save Brand Kits and apply to all Shorts in 1 click</span>
                </div>
                <div className="flex items-center gap-2 text-sm text-gray-200">
                  <CheckCircle className="h-4 w-4 text-pink-400" />
                  <span>3×3 positioning + advanced X/Y coordinate control</span>
                </div>
                <div className="flex items-center gap-2 text-sm text-gray-200">
                  <CheckCircle className="h-4 w-4 text-pink-400" />
                  <span>Transparent PNG & safe SVG logo validation</span>
                </div>
              </div>

              <div className="mt-8">
                <Link
                  href="/brand-kit"
                  className="inline-flex items-center gap-2 rounded-xl bg-white/10 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-white/20"
                >
                  <Palette className="h-4 w-4 text-pink-400" />
                  <span>Open Brand Kit Studio</span>
                </Link>
              </div>
            </div>

            {/* Visual Card Mockup */}
            <div className="glass-card rounded-2xl border border-white/10 p-6 shadow-2xl">
              <div className="relative mx-auto aspect-[9/16] max-w-[280px] overflow-hidden rounded-xl border border-white/20 bg-gradient-to-b from-indigo-950 via-slate-900 to-black p-4 flex flex-col justify-between">
                {/* Simulated Watermark */}
                <div className="flex justify-end">
                  <div className="flex items-center gap-1.5 rounded-full bg-black/60 px-3 py-1 text-[11px] font-bold text-white border border-white/20">
                    <Sparkles className="h-3 w-3 text-pink-400" />
                    <span>@CreatorStudio</span>
                  </div>
                </div>

                {/* Simulated Captions */}
                <div className="rounded-xl bg-black/70 p-3 text-center border border-white/10">
                  <p className="text-xs font-bold text-white leading-snug">
                    "The secret to <span className="text-yellow-300 underline decoration-yellow-400">viral retention</span> is publishing consistently!"
                  </p>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* FAQ Section */}
      <section className="border-t border-white/5 py-20 px-4 sm:px-6 lg:px-8">
        <div className="mx-auto max-w-4xl">
          <h2 className="text-2xl font-bold text-center text-white sm:text-3xl">
            Frequently Asked Questions
          </h2>
          <div className="mt-10 space-y-4">
            <div className="glass-card rounded-xl p-5">
              <h3 className="font-semibold text-white">Does Creator AI Studio require paid APIs or subscriptions?</h3>
              <p className="mt-2 text-xs text-gray-400 leading-relaxed">
                No. All speech-to-text transcription, highlight detection, vertical reframing, and Full HD MP4 rendering runs 100% locally on your machine with Whisper and FFmpeg.
              </p>
            </div>
            <div className="glass-card rounded-xl p-5">
              <h3 className="font-semibold text-white">How many Shorts does it generate?</h3>
              <p className="mt-2 text-xs text-gray-400 leading-relaxed">
                You can select between 1 and 7 Shorts. If your video does not have enough distinct content, the AI generates fewer quality clips rather than duplicating or fabricating content.
              </p>
            </div>
            <div className="glass-card rounded-xl p-5">
              <h3 className="font-semibold text-white">Can I download Shorts in bulk?</h3>
              <p className="mt-2 text-xs text-gray-400 leading-relaxed">
                Yes! You can render clips individually or use "Render All Clips" and download the complete batch in a single high-quality ZIP archive.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-white/5 py-8 text-center text-xs text-gray-500">
        <p>Creator AI Studio V2 • Built for Content Creators • Local & Private</p>
      </footer>
    </div>
  );
}
