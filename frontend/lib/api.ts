/**
 * Centralized, Environment-Aware API Client for Creator AI Studio
 * Handles local development, private remote deployments, and Vercel showcase mode.
 * Features:
 * - Request timeout handling via AbortController / AbortSignal
 * - Content-Type validation to prevent JSON parsing crashes on HTML errors
 * - Network failure handling with user-friendly error messages
 * - Graceful fallback and offline detection
 */

export interface ApiResponse<T = any> {
  ok: boolean;
  status: number;
  data: T | null;
  error?: string;
  isOffline?: boolean;
}

export interface EngineStatus {
  online: boolean;
  status: "online" | "showcase" | "offline";
  service: string;
  message: string;
}

export function getApiBaseUrl(): string {
  // If explicitly configured via public environment variable, use it
  if (process.env.NEXT_PUBLIC_API_URL) {
    return process.env.NEXT_PUBLIC_API_URL.replace(/\/+$/, "");
  }
  // Otherwise use relative paths (handled by Next.js rewrites or route handlers)
  return "";
}

/**
 * Robust fetch wrapper with timeout, network error interception, and Content-Type validation.
 */
export async function safeFetch<T = any>(
  endpoint: string,
  options: RequestInit = {},
  timeoutMs: number = 30000
): Promise<ApiResponse<T>> {
  const baseUrl = getApiBaseUrl();
  const url = endpoint.startsWith("http") ? endpoint : `${baseUrl}${endpoint}`;

  // Configure timeout controller
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs);

  const signal = options.signal ? options.signal : controller.signal;

  try {
    const res = await fetch(url, {
      ...options,
      signal,
    });

    clearTimeout(timeoutId);

    const contentType = res.headers.get("content-type") || "";
    const isJson = contentType.includes("application/json");

    if (isJson) {
      const data = await res.json();
      if (!res.ok) {
        return {
          ok: false,
          status: res.status,
          data: null,
          error: data?.detail || data?.error || `Request failed with status ${res.status}`,
          isOffline: res.status === 503 || data?.offline === true,
        };
      }
      return {
        ok: true,
        status: res.status,
        data,
      };
    } else {
      // Non-JSON response (e.g. HTML 404/502/504 from CDN or edge proxy)
      const text = await res.text();
      let friendlyError = `Server returned ${res.status} (${res.statusText || "Error"}).`;
      if (res.status === 404) {
        friendlyError = "The requested API endpoint was not found. The backend processing engine may be offline or unrouted.";
      } else if (res.status === 502 || res.status === 504) {
        friendlyError = "Backend service gateway timed out or is unreachable.";
      }
      return {
        ok: false,
        status: res.status,
        data: null,
        error: friendlyError,
        isOffline: true,
      };
    }
  } catch (err: any) {
    clearTimeout(timeoutId);

    if (err.name === "AbortError") {
      return {
        ok: false,
        status: 408,
        data: null,
        error: `Request timed out after ${timeoutMs / 1000} seconds. The processing engine might be busy.`,
        isOffline: false,
      };
    }

    return {
      ok: false,
      status: 0,
      data: null,
      error: "Unable to connect to the Creator AI Studio backend engine. Please verify the backend is running.",
      isOffline: true,
    };
  }
}

/**
 * Checks whether the AI processing engine is reachable
 */
export async function checkEngineHealth(): Promise<EngineStatus> {
  const res = await safeFetch<any>("/api/health", { method: "GET" }, 5000);
  if (res.ok && res.data) {
    if (res.data.status === "healthy") {
      return {
        online: true,
        status: "online",
        service: res.data.service || "creator-ai-studio",
        message: "AI Processing Engine is connected and operational.",
      };
    }
    if (res.data.status === "showcase") {
      return {
        online: false,
        status: "showcase",
        service: "creator-ai-studio-showcase",
        message: res.data.message || "Vercel Showcase Mode. Processing engine runs locally on Mac.",
      };
    }
  }
  return {
    online: false,
    status: "offline",
    service: "creator-ai-studio",
    message: "Local processing backend is offline. Run ./start.sh or connect your private tunnel.",
  };
}

export const api = {
  get: <T = any>(endpoint: string, timeoutMs?: number) =>
    safeFetch<T>(endpoint, { method: "GET" }, timeoutMs),

  post: <T = any>(endpoint: string, body?: any, isFormData: boolean = false, timeoutMs?: number) => {
    const headers: Record<string, string> = {};
    let formattedBody = body;
    if (!isFormData && body && typeof body === "object") {
      headers["Content-Type"] = "application/json";
      formattedBody = JSON.stringify(body);
    }
    return safeFetch<T>(
      endpoint,
      {
        method: "POST",
        headers,
        body: formattedBody,
      },
      timeoutMs
    );
  },

  patch: <T = any>(endpoint: string, body?: any, timeoutMs?: number) => {
    return safeFetch<T>(
      endpoint,
      {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      },
      timeoutMs
    );
  },

  delete: <T = any>(endpoint: string, timeoutMs?: number) =>
    safeFetch<T>(endpoint, { method: "DELETE" }, timeoutMs),
};
