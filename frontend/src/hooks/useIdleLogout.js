import { useEffect, useRef } from "react";

export const IDLE_TIMEOUT_MS = 10 * 60 * 1000; // 10 minutes
const ACTIVITY_STORAGE_KEY = "wingroo_last_activity_ts";
const THROTTLE_MS = 1000;

/**
 * Automatically invokes `onIdleLogout` when the user has no mouse, keyboard,
 * scroll, or touch activity on the website for `timeoutMs` (default 10 mins).
 */
export function useIdleLogout(isActive, onIdleLogout, timeoutMs = IDLE_TIMEOUT_MS) {
  const onLogoutRef = useRef(onIdleLogout);
  onLogoutRef.current = onIdleLogout;

  const lastActivityRef = useRef(Date.now());
  const loggedOutRef = useRef(false);

  useEffect(() => {
    if (!isActive) {
      loggedOutRef.current = false;
      return;
    }

    const now = Date.now();
    lastActivityRef.current = now;
    loggedOutRef.current = false;
    try {
      localStorage.setItem(ACTIVITY_STORAGE_KEY, String(now));
    } catch {}

    let lastRecorded = now;

    const markActive = () => {
      const current = Date.now();
      if (current - lastRecorded < THROTTLE_MS) return;
      lastRecorded = current;
      lastActivityRef.current = current;
      try {
        localStorage.setItem(ACTIVITY_STORAGE_KEY, String(current));
      } catch {}
    };

    const getLastActivity = () => {
      let latest = lastActivityRef.current;
      try {
        const stored = Number(localStorage.getItem(ACTIVITY_STORAGE_KEY));
        if (Number.isFinite(stored) && stored > latest) {
          latest = stored;
        }
      } catch {}
      return latest;
    };

    const checkIdle = () => {
      if (loggedOutRef.current) return;
      const elapsed = Date.now() - getLastActivity();
      if (elapsed >= timeoutMs) {
        loggedOutRef.current = true;
        try {
          sessionStorage.setItem("wingroo_idle_logout", "1");
        } catch {}
        onLogoutRef.current?.();
      }
    };

    const events = [
      "mousemove",
      "mousedown",
      "keydown",
      "scroll",
      "touchstart",
      "wheel",
      "click",
    ];

    events.forEach((evt) => window.addEventListener(evt, markActive, { passive: true }));
    window.addEventListener("focus", checkIdle);
    const onVisibility = () => {
      if (document.visibilityState === "visible") {
        checkIdle();
      }
    };
    document.addEventListener("visibilitychange", onVisibility);

    const intervalId = window.setInterval(checkIdle, 10000);

    return () => {
      events.forEach((evt) => window.removeEventListener(evt, markActive));
      window.removeEventListener("focus", checkIdle);
      document.removeEventListener("visibilitychange", onVisibility);
      window.clearInterval(intervalId);
    };
  }, [isActive, timeoutMs]);
}
