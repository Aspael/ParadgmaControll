"use client";

import { useCallback, useEffect, useState } from "react";
import { getDashboard, getInsight } from "@/lib/api";
import { cleanAiText } from "@/lib/sanitize";
import type { AlertLevel, Dashboard, Insight, MetricAlert, MetricKey } from "@/lib/types";
import { Icon, type IconName } from "@/components/ui/Icon";
import { Button, LEVEL_TEXT, Meter, Skeleton, Spinner, cn } from "@/components/ui/primitives";

interface Tile {
  key: MetricKey;
  label: string;
  icon: IconName;
  value: string;
  detail: string;
  percent: number | null;
  level: AlertLevel;
}

function levelFor(dashboard: Dashboard, key: MetricKey): AlertLevel {
  return dashboard.alerts.find((a) => a.metric === key)?.level ?? "ok";
}

function tiles(d: Dashboard): Tile[] {
  const n = (v: number) => v.toLocaleString("pt-BR");
  return [
    { key: "cpu", label: "CPU", icon: "cpu", value: `${d.cpuPercent}%`, detail: "uso atual", percent: d.cpuPercent, level: levelFor(d, "cpu") },
    { key: "ram", label: "RAM", icon: "ram", value: `${d.ramPercent}%`, detail: `${n(d.ramUsedGb)} de ${n(d.ramTotalGb)} GB`, percent: d.ramPercent, level: levelFor(d, "ram") },
    { key: "disk", label: "Disco", icon: "disk", value: `${d.diskPercent}%`, detail: `${n(d.diskFreeGb)} GB livres`, percent: d.diskPercent, level: levelFor(d, "disk") },
    {
      key: "temperature",
      label: "Temperatura",
      icon: "temperature",
      value: d.temperatureC === null ? "—" : `${d.temperatureC} °C`,
      detail: d.temperatureC === null ? "sensor indisponível" : "CPU",
      percent: d.temperatureC,
      level: levelFor(d, "temperature"),
    },
    {
      key: "battery",
      label: "Bateria",
      icon: "battery",
      value: d.batteryPercent === null ? "—" : `${d.batteryPercent}%`,
      detail: d.batteryPercent === null ? "sem bateria" : d.batteryCharging ? "carregando" : "na bateria",
      percent: d.batteryPercent,
      level: levelFor(d, "battery"),
    },
  ];
}

/** Carrega as métricas ao abrir a tela e quando o usuário pede (sem streaming contínuo). */
export function useDashboard() {
  const [dashboard, setDashboard] = useState<Dashboard | null>(null);
  // undefined = carregando; null = IA indisponível (o quadro some).
  const [insight, setInsight] = useState<Insight | null | undefined>(undefined);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    setInsight(undefined);
    try {
      const d = await getDashboard();
      setDashboard(d);
      // A explicação da IA é opcional: falhar aqui não esconde as métricas.
      getInsight(d).then(setInsight).catch(() => setInsight(null));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Falha ao carregar as métricas.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load();
  }, [load]);

  return { dashboard, insight, loading, error, load };
}

export function AlertList({ alerts, onShowProcesses }: { alerts: MetricAlert[]; onShowProcesses?: () => void }) {
  if (alerts.length === 0) return null;
  return (
    <ul className="space-y-2">
      {alerts.map((a) => (
        <li
          key={a.metric}
          className={cn(
            "flex items-center justify-between gap-3 rounded-xl border p-3 text-sm",
            a.level === "critical" ? "border-critical/40 bg-critical/10" : "border-warning/40 bg-warning/10",
          )}
        >
          <span className="flex items-center gap-2">
            <Icon name="alert" className={cn("size-4 shrink-0", LEVEL_TEXT[a.level])} />
            {a.message}
          </span>
          {a.action && onShowProcesses && (
            <button type="button" onClick={onShowProcesses} className="shrink-0 text-xs font-semibold text-accent hover:underline">
              {a.action.label}
            </button>
          )}
        </li>
      ))}
    </ul>
  );
}

/** Conteúdo do pop-up "Métricas". */
export function MetricsView({
  state,
  onShowProcesses,
}: {
  state: ReturnType<typeof useDashboard>;
  onShowProcesses: () => void;
}) {
  const { dashboard, insight, loading, error, load } = state;

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <p className="text-sm text-muted">{dashboard ? dashboard.hostname : "Carregando…"}</p>
        <Button variant="ghost" className="min-h-8 px-2 text-xs" onClick={load} disabled={loading}>
          {loading ? <Spinner /> : <Icon name="refresh" className="size-4" />} Atualizar
        </Button>
      </div>

      {error && <p className="text-sm text-critical">{error}</p>}

      {!dashboard && !error && (
        <div className="grid grid-cols-2 gap-2">
          {Array.from({ length: 4 }, (_, i) => (
            <Skeleton key={i} className="h-20" />
          ))}
        </div>
      )}

      {dashboard && (
        <>
          <ul className="grid grid-cols-2 gap-2">
            {tiles(dashboard).map((t) => (
              <li key={t.key} className="rounded-xl bg-surface-2 p-3">
                <div className="mb-1 flex items-center gap-1.5 text-xs text-muted">
                  <Icon name={t.icon} className="size-3.5" />
                  {t.label}
                </div>
                <div className={cn("text-xl font-semibold tabular-nums", t.level !== "ok" && LEVEL_TEXT[t.level])}>
                  {t.value}
                </div>
                <div className="mb-2 text-[11px] text-muted">{t.detail}</div>
                {t.percent !== null && <Meter value={t.percent} level={t.level} />}
              </li>
            ))}
          </ul>

          <AlertList alerts={dashboard.alerts} onShowProcesses={onShowProcesses} />

          {insight !== null && (
          <div className="rounded-xl border border-accent/30 bg-accent/5 p-3">
            <div className="mb-1 flex items-center gap-1.5 text-xs font-medium text-accent">
              <Icon name="sparkle" className="size-3.5" />
              Análise da IA
            </div>
            {insight ? (
              // Texto da IA: sempre texto puro (o React escapa), nunca HTML.
              <p className="text-sm leading-relaxed whitespace-pre-line">{cleanAiText(insight.text, 600)}</p>
            ) : (
              <p className="flex items-center gap-2 text-sm text-muted">
                <Spinner className="size-3" /> Analisando…
              </p>
            )}
          </div>
          )}
        </>
      )}
    </div>
  );
}
