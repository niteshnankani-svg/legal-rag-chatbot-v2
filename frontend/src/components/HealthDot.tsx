"use client";

import { useEffect, useState } from "react";
import { getHealth } from "@/lib/api";

type HealthState = "checking" | "online" | "offline";

const LABEL: Record<HealthState, string> = {
  checking: "Checking",
  online: "Online",
  offline: "Offline",
};

const DOT: Record<HealthState, string> = {
  checking: "bg-amber-400",
  online: "bg-emerald-400",
  offline: "bg-rose-400",
};

export function HealthDot() {
  const [state, setState] = useState<HealthState>("checking");

  useEffect(() => {
    const controller = new AbortController();
    let timer = 0;

    async function check() {
      try {
        const health = await getHealth(controller.signal);
        setState(health.status === "ok" ? "online" : "offline");
      } catch {
        if (controller.signal.aborted) return;
        setState("offline");
      }
    }

    void check();
    timer = window.setInterval(() => void check(), 30000);

    function onVisible() {
      if (document.visibilityState === "visible") void check();
    }
    document.addEventListener("visibilitychange", onVisible);

    return () => {
      controller.abort();
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, []);

  return (
    <p
      className="inline-flex items-center gap-2 rounded-full bg-white/10 px-2.5 py-1 text-xs font-medium text-slate-100 ring-1 ring-white/15"
      role="status"
    >
      <span className={`size-2.5 rounded-full ${DOT[state]}`} aria-hidden="true" />
      <span className="sr-only">API status: </span>
      <span className="max-[430px]:sr-only">{LABEL[state]}</span>
    </p>
  );
}
