import { accessToken } from "./auth";
/**
 * Centralized, Environment-Aware API Client for Creator AI Studio
 * Handles local development, private remote deployments, and Vercel showcase mode.
 * Features:
 * - Request timeout handling via AbortController / AbortSignal
 * - Content-Type validation to prevent JSON parsing crashes on HTML errors
 * - Network failure handling with user-friendly error messages
 * - Graceful fallback and offline detection
 */

function responseError(value:unknown,fallback:string):string {
 if(typeof value==='string')return value;
 if(Array.isArray(value))return value.map(v=>typeof v?.msg==='string'?v.msg:'Invalid form value').join('; ');
 return fallback;
}

export interface ApiResponse<T = any> {
  ok: boolean;
  status: number;
  data: T | null;
  error?: string;
  isOffline?: boolean;
}

export interface EngineStatus {
  online: boolean;
  mode?: "local" | "cloud";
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
  const effectiveTimeout=typeof FormData!=='undefined' && options.body instanceof FormData?Math.max(timeoutMs,600000):timeoutMs;
  const timeoutId = setTimeout(() => controller.abort(), effectiveTimeout);

  const signal = options.signal ? options.signal : controller.signal;

  try {
    const token = await accessToken();
    if(!token && typeof FormData!=='undefined' && options.body instanceof FormData){
      const mode=await safeFetch<{mode:string}>('/api/account',{method:'GET'},5000);
      if(!mode.ok || mode.data?.mode!=='local'){
        clearTimeout(timeoutId);
        return {ok:false,status:mode.status||401,data:null,error:'Sign in before uploading. File bytes were not sent to the application server.'};
      }
    }
    const headers = new Headers(options.headers);
    if (token) headers.set("Authorization", `Bearer ${token}`);
    let requestOptions=options;
    let assetCleanup:(()=>Promise<void>)|undefined;
    if(token && typeof FormData!=='undefined' && options.body instanceof FormData){
      const {uploadCloudForm}=await import('./cloud-upload');
      const target=new URL(url,window.location.origin).pathname;
      const transported=await uploadCloudForm(target,options.body,signal);
      assetCleanup=transported.cleanup;
      headers.set('Content-Type','application/json');
      requestOptions={...options,body:JSON.stringify(transported.payload)};
    }
    let res:Response;
    try{res = await fetch(url, {
      ...requestOptions,
      headers,
      signal,
    });}finally{if(assetCleanup)await assetCleanup();}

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
          error: responseError(data?.detail || data?.error, `Request failed with status ${res.status}`),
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
      const ready = await safeFetch<any>('/api/ready', {method:'GET'}, 5000);
      return {
        online: true,
        status: "online",
        mode: res.data.mode,
        service: res.data.service || "creator-ai-studio",
        message: ready.ok ? "Local engine and worker are ready." : "Engine connected; worker or disk is not ready. Check Settings and local logs.",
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

/**
 * Uploads a file with real-time progress callbacks and informative error handling
 */
export async function uploadWithProgress<T = any>(
  endpoint: string,
  formData: FormData,
  onProgress?: (percent: number, loaded: number, total: number) => void,
  timeoutMs: number = 600000
): Promise<ApiResponse<T>> {
  if(await accessToken()){
    onProgress?.(0,0,0);
    const response=await safeFetch<T>(endpoint,{method:'POST',body:formData},timeoutMs);
    if(response.ok)onProgress?.(100,1,1);
    return response;
  }
  const mode=await safeFetch<{mode:string}>('/api/account',{method:'GET'},5000);
  if(!mode.ok || mode.data?.mode!=='local')return {ok:false,status:mode.status||401,data:null,error:'Sign in before uploading. File bytes were not sent to the application server.'};
  const baseUrl = getApiBaseUrl();
  const url = endpoint.startsWith("http") ? endpoint : `${baseUrl}${endpoint}`;

  return new Promise((resolve) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", url);
    xhr.timeout = timeoutMs;

    if (xhr.upload && onProgress) {
      xhr.upload.onprogress = (e) => {
        if (e.lengthComputable && e.total > 0) {
          const percent = Math.min(100, Math.round((e.loaded / e.total) * 100));
          onProgress(percent, e.loaded, e.total);
        }
      };
    }

    xhr.onload = () => {
      const contentType = xhr.getResponseHeader("content-type") || "";
      const isJson = contentType.includes("application/json");

      if (isJson) {
        try {
          const data = JSON.parse(xhr.responseText);
          if (xhr.status >= 200 && xhr.status < 300) {
            resolve({ ok: true, status: xhr.status, data });
          } else {
            resolve({
              ok: false,
              status: xhr.status,
              data: null,
              error: responseError(data?.detail || data?.error, `Upload failed with status ${xhr.status}`),
              isOffline: xhr.status === 503 || data?.offline === true,
            });
          }
          return;
        } catch {}
      }

      // Non-JSON responses (e.g. Vercel 413, 500, 502, 504)
      let friendlyError = `Server returned ${xhr.status} (${xhr.statusText || "Error"}).`;
      const text = xhr.responseText || "";
      if (
        xhr.status === 413 ||
        text.includes("FUNCTION_PAYLOAD_TOO_LARGE") ||
        text.includes("Request Entity Too Large")
      ) {
        friendlyError =
          "Video file exceeds Vercel Serverless proxy limit (4.5 MB). Large videos (78 MB+) cannot be proxied through Vercel. Please run Creator AI Studio locally (./start.sh) or connect your private backend tunnel.";
      } else if (xhr.status === 500) {
        friendlyError =
          "Upload failed with Server 500. This occurs when large files exceed proxy body size buffers. Please verify the backend is running and proxy body limit is configured.";
      } else if (xhr.status === 502 || xhr.status === 504) {
        friendlyError = "Backend service gateway timed out or is unreachable.";
      }

      resolve({
        ok: false,
        status: xhr.status,
        data: null,
        error: friendlyError,
        isOffline: xhr.status === 502 || xhr.status === 503 || xhr.status === 504,
      });
    };

    xhr.onerror = () => {
      resolve({
        ok: false,
        status: 0,
        data: null,
        error: "Network error during video upload. Please check backend connection.",
        isOffline: true,
      });
    };

    xhr.ontimeout = () => {
      resolve({
        ok: false,
        status: 408,
        data: null,
        error: `Upload timed out after ${timeoutMs / 1000} seconds. The connection or file is too slow.`,
        isOffline: false,
      });
    };

    accessToken().then(token => {
      if (token) xhr.setRequestHeader("Authorization", `Bearer ${token}`);
      xhr.send(formData);
    }).catch(() => resolve({ok: false, status: 401, data: null, error: "Please sign in again."}));
  });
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

  upload: <T = any>(
    endpoint: string,
    formData: FormData,
    onProgress?: (percent: number, loaded: number, total: number) => void,
    timeoutMs?: number
  ) => uploadWithProgress<T>(endpoint, formData, onProgress, timeoutMs),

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

/** Resolve backend-issued media paths for local or explicitly configured engines. */
export function mediaUrl(path: string): string {
  return /^https?:\/\//.test(path) ? path : `${getApiBaseUrl()}${path}`;
}

/** Request a fresh ticket at click time so long-open projects do not use expired links. */
export async function downloadClip(clipId: string): Promise<void> {
  const result = await safeFetch<{ download_url: string }>(`/api/clips/${clipId}/download-token`);
  if (!result.ok || !result.data) throw new Error(result.error || "Unable to prepare download.");
  window.location.assign(mediaUrl(result.data.download_url));
}

export async function downloadZip(projectId: string): Promise<void> {
  const result=await api.post<{download_url:string}>(`/api/projects/${projectId}/export-ticket`);
  if (!result.ok || !result.data) throw new Error(result.error || "Unable to prepare ZIP.");
  window.location.assign(mediaUrl(result.data.download_url));
}
