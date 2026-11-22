import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  distDir: process.env.NEXT_DIST_DIR || ".next",
  experimental: {
    proxyClientMaxBodySize: 2147483648, // 2GB body size limit for proxy rewrites
    proxyTimeout: 300000, // 5 minutes timeout for large file streaming
  },
  async rewrites() {
    // 1. If BACKEND_URL is explicitly set, forward all /api and /storage traffic to it
    if (process.env.BACKEND_URL) {
      return [
        {
          source: "/api/:path*",
          destination: `${process.env.BACKEND_URL}/api/:path*`,
        },
        {
          source: "/storage/:path*",
          destination: `${process.env.BACKEND_URL}/storage/:path*`,
        },
      ];
    }

    // 2. In local development, proxy to local FastAPI backend
    if (process.env.NODE_ENV === "development") {
      return [
        {
          source: "/api/:path*",
          destination: "http://127.0.0.1:8000/api/:path*",
        },
        {
          source: "/storage/:path*",
          destination: "http://127.0.0.1:8000/storage/:path*",
        },
      ];
    }

    // 3. In production on Vercel without BACKEND_URL, let Next.js route handlers handle /api gracefully
    return [];
  },
};

export default nextConfig;
