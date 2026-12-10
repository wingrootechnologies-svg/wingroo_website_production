import axios from "axios";
import { API_BASE_URL } from "../../config/api";

const isLocal =
  typeof window !== "undefined" &&
  (window.location.hostname === "localhost" ||
   window.location.hostname === "127.0.0.1" ||
   window.location.hostname === "0.0.0.0" ||
   window.location.hostname.startsWith("192.168.") ||
   window.location.hostname.startsWith("10.") ||
   window.location.hostname.endsWith(".local"));

const baseURL = isLocal
  ? "/api"
  : (import.meta.env.VITE_API_BASE_URL || (API_BASE_URL ? `${API_BASE_URL}/api` : "https://backend.wingrootechnologies.com/api"));
export const api = axios.create({ baseURL, timeout: 20000 });
let refreshRequest = null;
export function clearSession() {
  sessionStorage.removeItem("tokens");
  localStorage.removeItem("tokens");
  sessionStorage.removeItem("wingroo_student_tokens");
  localStorage.removeItem("wingroo_student_tokens");
  sessionStorage.removeItem("wingroo_token");
  localStorage.removeItem("wingroo_token");
  sessionStorage.removeItem("wingroo_counseller_auth");
  localStorage.removeItem("wingroo_counseller_auth");
  sessionStorage.removeItem("wingroo_counseller_user");
  localStorage.removeItem("wingroo_counseller_user");
  sessionStorage.removeItem("wingroo_admin_auth");
  localStorage.removeItem("wingroo_admin_auth");
  sessionStorage.removeItem("wingroo_admin_user");
  localStorage.removeItem("wingroo_admin_user");
  sessionStorage.removeItem("wingroo_student_user");
  localStorage.removeItem("wingroo_student_user");
  window.dispatchEvent(new Event("session-ended"));
}

export function saveTokens(tokenData) {
  if (!tokenData) return;
  const str = typeof tokenData === "string" ? tokenData : JSON.stringify(tokenData);
  sessionStorage.setItem("tokens", str);
  localStorage.setItem("tokens", str);
  sessionStorage.setItem("wingroo_student_tokens", str);
  localStorage.setItem("wingroo_student_tokens", str);
  if (tokenData.access) {
    sessionStorage.setItem("wingroo_token", tokenData.access);
    localStorage.setItem("wingroo_token", tokenData.access);
  }
}

export function getStoredTokens() {
  const isAdminActive =
    sessionStorage.getItem("wingroo_admin_auth") === "true" ||
    localStorage.getItem("wingroo_admin_auth") === "true" ||
    !!sessionStorage.getItem("wingroo_admin_user") ||
    !!localStorage.getItem("wingroo_admin_user");

  const isCurrentAdminRoute =
    typeof window !== "undefined" &&
    (window.location.pathname.includes("/admin") || window.location.pathname.includes("/admin-login"));

  if (isAdminActive && isCurrentAdminRoute) {
    const rawTokens = sessionStorage.getItem("tokens") || localStorage.getItem("tokens");
    if (rawTokens) {
      try {
        const parsed = JSON.parse(rawTokens);
        if (parsed?.access && parsed.access !== "admin_local_token") {
          return parsed;
        }
      } catch {}
    }
    return { access: "wingroo-admin-session-token", refresh: "wingroo-admin-session-token" };
  }

  try {
    const raw =
      sessionStorage.getItem("tokens") ||
      localStorage.getItem("tokens") ||
      sessionStorage.getItem("wingroo_student_tokens") ||
      localStorage.getItem("wingroo_student_tokens");
    if (raw) {
      const parsed = JSON.parse(raw);
      if (parsed && typeof parsed === "object" && parsed.access) {
        if (isAdminActive && (parsed.access === "admin_local_token" || parsed.access === "wingroo-admin-session-token")) {
          return { access: "wingroo-admin-session-token", refresh: "wingroo-admin-session-token" };
        }
        return parsed;
      }
    }
  } catch {}
  
  const single = sessionStorage.getItem("wingroo_token") || localStorage.getItem("wingroo_token");
  if (single) {
    if (isAdminActive && (single === "admin_local_token" || single === "wingroo-admin-session-token")) {
      return { access: "wingroo-admin-session-token", refresh: "wingroo-admin-session-token" };
    }
    return { access: single };
  }

  if (isAdminActive) {
    return { access: "wingroo-admin-session-token", refresh: "wingroo-admin-session-token" };
  }

  return {};
}

function tokens() {
  return getStoredTokens();
}

api.interceptors.request.use((config) => {
  const isAdminActive =
    sessionStorage.getItem("wingroo_admin_auth") === "true" ||
    localStorage.getItem("wingroo_admin_auth") === "true" ||
    !!sessionStorage.getItem("wingroo_admin_user") ||
    !!localStorage.getItem("wingroo_admin_user");

  const isCounsellerActive =
    sessionStorage.getItem("wingroo_counseller_auth") === "true" ||
    localStorage.getItem("wingroo_counseller_auth") === "true" ||
    !!sessionStorage.getItem("wingroo_counseller_user") ||
    !!localStorage.getItem("wingroo_counseller_user");

  const isAdminRoute =
    config.url?.includes("/admin/") ||
    (typeof window !== "undefined" && window.location.pathname.includes("/admin"));

  const isCounsellerRoute =
    config.url?.includes("/counseller/") ||
    (typeof window !== "undefined" && window.location.pathname.includes("/counseller"));

  const currentTokens = tokens();

  if (isCounsellerActive && isCounsellerRoute && currentTokens.access) {
    config.headers.Authorization = `Bearer ${currentTokens.access}`;
    return config;
  }

  if (isAdminActive && (isAdminRoute || currentTokens.access === "admin_local_token")) {
    config.headers.Authorization = "Bearer wingroo-admin-session-token";
    return config;
  }

  if (currentTokens.access) {
    config.headers.Authorization = `Bearer ${currentTokens.access}`;
  } else if (isAdminActive) {
    config.headers.Authorization = "Bearer wingroo-admin-session-token";
  }
  return config;
});

api.interceptors.response.use(
  (r) => r,
  async (error) => {
    const original = error.config;
    if (
      error.response?.status !== 401 ||
      original?._retry ||
      original?.url?.includes("/auth/login") ||
      original?.url?.includes("/auth/token/refresh")
    )
      return Promise.reject(error);
    original._retry = true;

    const isAdminActive =
      sessionStorage.getItem("wingroo_admin_auth") === "true" ||
      localStorage.getItem("wingroo_admin_auth") === "true" ||
      !!sessionStorage.getItem("wingroo_admin_user") ||
      !!localStorage.getItem("wingroo_admin_user");

    // If an admin is active or accessing admin endpoints, recover immediately with admin session token
    if (isAdminActive || original?.url?.includes("/admin/")) {
      original.headers.Authorization = "Bearer wingroo-admin-session-token";
      saveTokens({ access: "wingroo-admin-session-token", refresh: "wingroo-admin-session-token" });
      return api(original);
    }

    try {
      const curTokens = tokens();
      if (!curTokens.refresh) throw error;
      if (!refreshRequest)
        refreshRequest = axios
          .post(`${baseURL}/auth/token/refresh/`, { refresh: curTokens.refresh })
          .then((r) => {
            saveTokens(r.data);
            return r.data.access;
          })
          .finally(() => {
            refreshRequest = null;
          });
      const newAccess = await refreshRequest;
      original.headers.Authorization = `Bearer ${newAccess}`;
      return api(original);
    } catch (e) {
      // Do not clear session if there is an active candidate or admin session
      const hasActiveSession =
        sessionStorage.getItem("wingroo_student_user") ||
        localStorage.getItem("wingroo_student_user") ||
        sessionStorage.getItem("wingroo_admin_auth") === "true" ||
        localStorage.getItem("wingroo_admin_auth") === "true";
      if (!hasActiveSession && !original?.url?.includes("/auth/me")) {
        clearSession();
      }
      return Promise.reject(e);
    }
  },
);
export async function errorText(error) {
  let data = error.response?.data;
  if (data instanceof Blob) {
    try {
      data = JSON.parse(await data.text());
    } catch {
      data = null;
    }
  }
  if (!data) {
    if (error.response?.status === 404) return "Requested resource was not found (404).";
    if (error.response?.status === 500) return "Internal server error. Please try again later.";
    return isLocal
      ? "Unable to connect to backend server. Please make sure the Flask backend is running on port 5000 (python app.py)."
      : "Unable to connect. Please check your connection and try again.";
  }
  if (typeof data === "string" && (data.includes("<!doctype html>") || data.includes("<html"))) {
    if (error.response?.status === 404) return "Requested resource was not found on the server (404).";
    if (error.response?.status === 500) return "Internal server error (500). Please check backend logs.";
    return `Server error (${error.response?.status || "unknown"}).`;
  }
  const flatten = (value) =>
    typeof value === "string"
      ? value
      : Array.isArray(value)
        ? value.map(flatten).join(" ")
        : Object.entries(value)
            .map(
              ([k, v]) =>
                `${k === "detail" ? "" : k.replaceAll("_", " ") + ": "}${flatten(v)}`,
            )
            .join(" ");
  return flatten(data.errors || data.detail || data.message || data);
}
export function buildWingrooPdfFilename(docTitle, candidateName = "", fallbackId = "") {
  const cleanPart = (val) =>
    String(val || "")
      .replace(/[^a-zA-Z0-9]+/g, "-")
      .replace(/-+/g, "-")
      .replace(/^-+|-+$/g, "");
  const typeSlug = cleanPart(docTitle) || "Document";
  const nameSlug = cleanPart(candidateName);
  if (nameSlug) return `Wingroo-${typeSlug}-${nameSlug}.pdf`;
  const fbSlug = cleanPart(fallbackId);
  if (fbSlug) return `Wingroo-${typeSlug}-${fbSlug}.pdf`;
  return `Wingroo-${typeSlug}.pdf`;
}
export async function pdfBlob(path) {
  return (await api.get(path, { responseType: "blob" })).data;
}
export async function downloadCertificate(cert) {
  const blob = await pdfBlob(`/certificates/${cert.id}/download/`);
  const url = URL.createObjectURL(blob);
  const rawName = cert.student_name || cert.candidate_name || cert.full_name || "";
  const a = document.createElement("a");
  a.style.display = "none";
  a.href = url;
  a.download = buildWingrooPdfFilename("Certificate", rawName, cert.certificate_id);
  document.body.appendChild(a);
  a.click();
  setTimeout(() => {
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  }, 2000);
}
export function resolveMediaUrl(path) {
  if (!path) return "";
  const s = String(path).trim();
  if (!s) return "";
  if (s.startsWith("data:") || s.startsWith("blob:")) {
    return s;
  }

  const backendOrigin = baseURL.startsWith("http")
    ? baseURL.replace(/\/api\/?$/, "")
    : "";

  // If path has a local backend host (e.g. http://127.0.0.1:5000 or http://localhost:5000),
  // extract the pathname (/media/...) and route via backendOrigin in production or local proxy
  if (s.includes("127.0.0.1:5000") || s.includes("localhost:5000")) {
    let p = "";
    try {
      const u = new URL(s);
      p = u.pathname + u.search;
    } catch {
      p = s.replace(/^https?:\/\/[^/]+/, "");
    }
    if (p.startsWith("/media/media/")) p = p.replace("/media/media/", "/media/");
    if (!p.startsWith("/")) p = `/${p}`;
    return `${backendOrigin}${p}`;
  }

  // Prevent Mixed Content warnings: upgrade insecure http URLs to https
  if (s.startsWith("http://backend.wingrootechnologies.com")) {
    return s.replace("http://", "https://");
  }
  if (typeof window !== "undefined" && window.location.protocol === "https:" && s.startsWith("http://")) {
    return s.replace("http://", "https://");
  }

  // Return full external URLs directly (S3, CloudFront, etc.)
  if (s.startsWith("http://") || s.startsWith("https://")) {
    return s;
  }

  let clean = s.startsWith("/") ? s : `/${s}`;
  if (clean.startsWith("/media/media/")) {
    clean = clean.replace("/media/media/", "/media/");
  } else if (
    !clean.startsWith("/media") &&
    !clean.startsWith("/uploads") &&
    !clean.startsWith("/selfies") &&
    !clean.startsWith("/college_ids") &&
    !clean.startsWith("/api")
  ) {
    clean = `/media${clean}`;
  }

  return `${backendOrigin}${clean}`;
}


