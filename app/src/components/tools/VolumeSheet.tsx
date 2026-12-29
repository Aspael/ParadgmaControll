"use client";

import { useEffect, useRef, useState } from "react";
import { getVolume, setVolume } from "@/lib/api";
import { Icon } from "@/components/ui/Icon";
import { Sheet } from "@/components/ui/Sheet";
import { Message, Skeleton, Spinner, cn } from "@/components/ui/primitives";
import { tr } from "@/lib/i18n";

/** Pop-up de volume com controle deslizante (0–100%). Ferramenta `set_volume`, risco baixo. */
export function VolumeSheet({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [level, setLevel] = useState<number | null>(null);
  const [muted, setMuted] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    getVolume()
      .then((v) => {
        if (cancelled) return;
        setLevel(v.level);
        setMuted(v.muted);
        setError(null);
      })
      .catch(() => !cancelled && setError(tr("Não foi possível ler o volume do PC.")));
    return () => {
      cancelled = true;
    };
  }, [open]);

  async function send(state: { level?: number; muted?: boolean }) {
    setSaving(true);
    try {
      const v = await setVolume(state);
      setMuted(v.muted);
      setError(null);
    } catch {
      setError(tr("Não foi possível alterar o volume."));
    } finally {
      setSaving(false);
    }
  }

  // Enquanto o dedo desliza, envia no máximo a cada 200 ms.
  function change(value: number) {
    const v = Math.max(0, Math.min(100, value));
    setLevel(v);
    if (timer.current) clearTimeout(timer.current);
    timer.current = setTimeout(() => void send({ level: v, muted: false }), 200);
    if (muted) setMuted(false);
  }

  const shown = muted ? 0 : (level ?? 0);

  return (
    <Sheet open={open} onClose={onClose} title={tr("Volume do PC")} icon="volume">
      {error && <Message tone="error" className="mb-3">{error}</Message>}

      {level === null && !error ? (
        <Skeleton className="h-40" />
      ) : (
        <div className="space-y-6 pb-2">
          <div className="flex flex-col items-center gap-1">
            <Icon name={muted || shown === 0 ? "mute" : "volume"} className="size-10 text-accent" />
            <p className="text-5xl font-bold tabular-nums">
              {shown}
              <span className="text-2xl text-muted">%</span>
            </p>
            <p className="flex h-4 items-center gap-1.5 text-xs text-muted">
              {saving ? (
                <>
                  <Spinner className="size-3" />{tr(" aplicando no PC…")}
                </>
              ) : muted ? (
                tr("no mudo")
              ) : null}
            </p>
          </div>

          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => change((level ?? 0) - 10)}
              aria-label={tr("Diminuir 10%")}
              className="grid size-11 shrink-0 place-items-center rounded-xl border border-border hover:border-accent hover:text-accent"
            >
              <Icon name="minus" className="size-5" />
            </button>
            <input
              type="range"
              min={0}
              max={100}
              step={1}
              value={shown}
              onChange={(e) => change(Number(e.target.value))}
              aria-label={tr("Volume")}
              aria-valuetext={`${shown}%`}
              className="h-2 w-full cursor-pointer accent-accent"
            />
            <button
              type="button"
              onClick={() => change((level ?? 0) + 10)}
              aria-label={tr("Aumentar 10%")}
              className="grid size-11 shrink-0 place-items-center rounded-xl border border-border hover:border-accent hover:text-accent"
            >
              <Icon name="plus" className="size-5" />
            </button>
          </div>

          <div className="grid grid-cols-4 gap-2">
            {[0, 25, 50, 100].map((p) => (
              <button
                key={p}
                type="button"
                onClick={() => change(p)}
                className={cn(
                  "min-h-11 rounded-xl border text-sm font-medium transition-colors",
                  shown === p ? "border-accent bg-accent/10 text-accent" : "border-border hover:bg-surface-2",
                )}
              >
                {p}%
              </button>
            ))}
          </div>

          <button
            type="button"
            onClick={() => {
              setMuted(!muted);
              void send({ muted: !muted });
            }}
            className={cn(
              "flex w-full items-center justify-center gap-2 rounded-xl py-3 text-sm font-medium transition",
              muted ? "bg-accent text-white" : "border border-border hover:bg-surface-2",
            )}
          >
            <Icon name={muted ? "volume" : "mute"} className="size-4" />
            {muted ? tr("Tirar do mudo") : tr("Deixar no mudo")}
          </button>
        </div>
      )}
    </Sheet>
  );
}
