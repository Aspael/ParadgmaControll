"use client";

import { useEffect, useState } from "react";

/** Mantém a tela acesa enquanto o componente está na página. false = o aparelho não deixou. */
export function useWakeLock(): boolean {
  const [awake, setAwake] = useState(false);
  useEffect(() => {
    let alive = true;
    let lock: WakeLockSentinel | null = null;
    const ask = async () => {
      if (document.hidden || !("wakeLock" in navigator)) return;
      try {
        const got = await navigator.wakeLock.request("screen");
        if (!alive) return void got.release();
        lock = got;
        setAwake(true);
        got.addEventListener("release", () => alive && setAwake(false));
      } catch {
        // Bateria fraca ou economia de energia: a tela apaga no tempo normal.
      }
    };
    void ask();
    // O sistema solta a trava quando o app sai da tela.
    document.addEventListener("visibilitychange", ask);
    return () => {
      alive = false;
      document.removeEventListener("visibilitychange", ask);
      void lock?.release();
    };
  }, []);
  return awake;
}

export function useFullscreen(): [boolean, () => void] {
  const [full, setFull] = useState(false);
  useEffect(() => {
    const update = () => setFull(document.fullscreenElement !== null);
    document.addEventListener("fullscreenchange", update);
    return () => {
      document.removeEventListener("fullscreenchange", update);
      if (document.fullscreenElement) void document.exitFullscreen();
    };
  }, []);
  const toggle = () => {
    if (document.fullscreenElement) void document.exitFullscreen();
    else void document.documentElement.requestFullscreen({ navigationUI: "hide" }).catch(() => undefined);
  };
  return [full, toggle];
}
