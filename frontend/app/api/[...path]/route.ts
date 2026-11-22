import { NextRequest, NextResponse } from "next/server";

export const dynamic = "force-dynamic";

const DEMO_PROJECTS = [
  {
    id: "showcase-demo-1",
    title: "Master Tech Podcast: Local AI Video Production",
    duration: 592.6,
    status: "completed",
    created_at: new Date().toISOString(),
    clips: [
      {
        id: "showcase-clip-1",
        title: "The Zero-Cost Local AI Pipeline Breakdown",
        start_time: 0.0,
        end_time: 81.5,
        duration: 81.5,
        score: 94.2,
        hook_strength: "Exceptional",
        virality_tier: "High",
        status: "ready",
        aspect_ratio: "9:16",
        rendered_path: null,
      },
      {
        id: "showcase-clip-2",
        title: "Why Apple Silicon & Whisper Outperform Cloud APIs",
        start_time: 145.2,
        end_time: 228.0,
        duration: 82.8,
        score: 91.8,
        hook_strength: "Strong",
        virality_tier: "High",
        status: "ready",
        aspect_ratio: "9:16",
        rendered_path: null,
      },
    ],
  },
];

const DEMO_BRAND_KITS = [
  {
    id: "default-kit",
    name: "Creator Studio Default",
    watermark_type: "text",
    watermark_text: "@CreatorStudio",
    watermark_position: "bottom_right",
    watermark_opacity: 0.85,
    watermark_scale: 1.0,
    watermark_timing: "entire_video",
    primary_color: "#6366f1",
    secondary_color: "#ec4899",
    font_family: "Inter",
    caption_preset: "Modern Pop",
    is_default: true,
  },
];

const DEMO_SETTINGS = {
  transcription: {
    engine: "OpenAI Whisper Local",
    device: "Apple Silicon (MPS / Metal)",
    models: ["tiny", "base", "small"],
    word_timestamps: true,
    cloud_cost: "$0.00 / hour",
  },
  video: {
    engine: "FFmpeg 9.0 + Pillow RGBA",
    export_resolution: "1080x1920",
    export_fps: 30,
    video_codec: "H.264",
    audio_codec: "AAC",
    forced_watermark: false,
  },
  environment: {
    mode: "Vercel Public Showcase",
    local_backend_url: "http://127.0.0.1:8000",
    instructions: "Run ./start.sh on your Mac to start the full local AI video engine.",
  },
};

async function proxyToBackend(req: NextRequest, backendBase: string, path: string[]) {
  const targetUrl = new URL(`/api/${path.join("/")}`, backendBase);
  req.nextUrl.searchParams.forEach((val, key) => {
    targetUrl.searchParams.append(key, val);
  });

  try {
    const headers = new Headers(req.headers);
    headers.delete("host");
    headers.set("accept-encoding", "identity");

    const body = req.method !== "GET" && req.method !== "HEAD" ? req.body : undefined;

    const res = await fetch(targetUrl.toString(), {
      cache: "no-store",
      method: req.method,
      headers,
      body,
      // @ts-ignore
      duplex: "half",
    });

    const resHeaders = new Headers(res.headers);
    return new NextResponse(req.method === "HEAD" ? null : res.body, {
      status: res.status,
      statusText: res.statusText,
      headers: resHeaders,
    });
  } catch (err: any) {
    return NextResponse.json(
      {
        detail: `Failed to connect to backend proxy at ${backendBase}: ${err.message}`,
        offline: true,
      },
      { status: 502 }
    );
  }
}

export async function GET(req: NextRequest, { params }: { params: Promise<{ path: string[] }> }) {
  const { path } = await params;
  const pathStr = path.join("/");

  // 1. If BACKEND_URL is explicitly configured, proxy to it
  if (process.env.BACKEND_URL) {
    return proxyToBackend(req, process.env.BACKEND_URL, path);
  }

  // 2. In local development, proxy to local FastAPI server
  if (process.env.NODE_ENV === "development") {
    return proxyToBackend(req, "http://127.0.0.1:8000", path);
  }

  // 3. In production on Vercel without BACKEND_URL, provide showcase responses
  if (pathStr === "health") {
    return NextResponse.json({
      status: "showcase",
      service: "creator-ai-studio-showcase",
      online: false,
      message: "Creator AI Studio Vercel Showcase Mode. Processing engine runs locally on Mac.",
    });
  }

  if (pathStr === "settings") {
    return NextResponse.json(DEMO_SETTINGS);
  }

  if (pathStr === "brand-kits") {
    return NextResponse.json(DEMO_BRAND_KITS);
  }

  if (pathStr === "projects") {
    return NextResponse.json(DEMO_PROJECTS);
  }

  if (pathStr.startsWith("projects/")) {
    return NextResponse.json(DEMO_PROJECTS[0]);
  }

  return NextResponse.json(
    {
      detail: `Endpoint /api/${pathStr} is in showcase mode on Vercel. Connect a private backend to enable live processing.`,
      showcase: true,
    },
    { status: 200 }
  );
}

export async function POST(req: NextRequest, { params }: { params: Promise<{ path: string[] }> }) {
  const { path } = await params;
  const pathStr = path.join("/");

  if (process.env.BACKEND_URL) {
    return proxyToBackend(req, process.env.BACKEND_URL, path);
  }

  if (process.env.NODE_ENV === "development") {
    return proxyToBackend(req, "http://127.0.0.1:8000", path);
  }

  // In showcase mode on Vercel:
  if (pathStr === "upload") {
    return NextResponse.json(
      {
        detail: "Vercel Serverless Functions have a 4.5 MB body limit. Large videos (78 MB+) cannot be proxied through Vercel. Run ./start.sh on your Mac or connect your private tunnel to process large videos.",
        code: "PAYLOAD_TOO_LARGE_FOR_SERVERLESS",
        showcase: true,
        offline: true,
      },
      { status: 413 }
    );
  }

  if (pathStr === "import/inspect-url") {
    try {
      const body = await req.json();
      const url = body.url || "";
      if (url.includes("youtube.com") || url.includes("youtu.be")) {
        return NextResponse.json({
          provider: "youtube",
          title: "Sample Video: YouTube Metadata Inspector (Showcase Mode)",
          author: "Content Creator",
          thumbnail_url: "https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?w=800&auto=format&fit=crop&q=80",
          can_import_directly: false,
          message: "YouTube streams cannot be directly ripped. To process this video, download the MP4 from your YouTube Studio (Studio > Content > Options > Download) and upload it to your local Creator AI Studio instance.",
          showcase: true,
        });
      }
    } catch {}
  }

  return NextResponse.json(
    {
      detail: "The full AI video processing engine runs locally on creator hardware (Whisper + FFmpeg). Video upload and AI rendering are disabled on this public Vercel showcase. Run ./start.sh on your Mac or connect via private tunnel to process your own videos.",
      code: "ENGINE_OFFLINE",
      showcase: true,
      offline: true,
    },
    { status: 503 }
  );
}

export async function DELETE(req: NextRequest, { params }: { params: Promise<{ path: string[] }> }) {
  const { path } = await params;
  if (process.env.BACKEND_URL) {
    return proxyToBackend(req, process.env.BACKEND_URL, path);
  }
  if (process.env.NODE_ENV === "development") {
    return proxyToBackend(req, "http://127.0.0.1:8000", path);
  }
  return NextResponse.json({ success: true, showcase: true });
}

export async function HEAD(req: NextRequest, context: { params: Promise<{ path: string[] }> }) {
  const { path } = await context.params;
  const backend = process.env.BACKEND_URL || (process.env.NODE_ENV === "development" ? "http://127.0.0.1:8000" : null);
  return backend ? proxyToBackend(req, backend, path) : new NextResponse(null, { status: 503 });
}

export async function PATCH(req: NextRequest, context: { params: Promise<{ path: string[] }> }) {
  const { path } = await context.params;
  const backend = process.env.BACKEND_URL || (process.env.NODE_ENV === "development" ? "http://127.0.0.1:8000" : null);
  return backend ? proxyToBackend(req, backend, path) : NextResponse.json({ detail: "Processing engine is offline." }, { status: 503 });
}
