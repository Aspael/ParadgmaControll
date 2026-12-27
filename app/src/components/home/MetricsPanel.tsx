"use client";

import { useCallback, useEffect, useState } from "react";
import { getDashboard, getInsight } from "@/lib/api";
import { cleanAiText } from "@/lib/sanitize";
import type { AlertLevel, Dashboard, Insight, MetricAlert, MetricKey } from "@/lib/types";
import { Icon, type IconName } from "@/components/ui/Icon";
import { Button, LevelTag, Message, Meter, PageTitle, Skeleton, Spinner } from "@/components/ui/primitives";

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
    { key: "cpu", label: "CPU", icon: "cpu", value: `${n(d.cpuPercent)}%`, detail: "uso atual", percent: d.cpuPercent, level: levelFor(d, "cpu") },
    { key: "ram", label: "RAM", icon: "ram", value: `${n(d.ramPercent)}%`, detail: `${n(d.ramUsedGb)} de ${n(d.ramTotalGb)} GB`, percent: d.ramPercent, level: levelFor(d, "ram") },
    { key: "disk", label: "Disco", icon: "disk", value: `${n(d.diskPercent)}%`, detail: `${n(d.diskFreeGb)} GB livres`, percent: d.diskPercent, level: levelFor(d, "disk") },
    {
      key: "temperature",
      label: "Temperatura",
      icon: "temperature",
      value: d.temperatureC === null ? "—" : `${n(d.temperatureC)} °C`,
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
        <li key={a.metric}>
          <Message tone={a.level === "critical" ? "error" : "warning"}>
            {a.message}
            {a.action && onShowProcesses && (
              <button type="button" onClick={onShowProcesses} className="block py-1 font-semibold text-accent hover:underline">
                {a.action.label}
              </button>
            )}
          </Message>
        </li>
      ))}
    </ul>
  );
}

const time = new Intl.DateTimeFormat("pt-BR", { hour: "2-digit", minute: "2-digit" });

/** Topo da tela inicial: nome do PC e uso atual. */
export function MetricsSummary({
  state,
  onDetails,
  onProcesses,
}: {
  state: ReturnType<typeof useDashboard>;
  onDetails: () => void;
  onProcesses: () => void;
}) {
  const { dashboard, loading, error, load } = state;
  const list = dashboard ? tiles(dashboard) : [];
  const extras = list.filter((t) => (t.key === "temperature" || t.key === "battery") && t.percent !== null);

  return (
    <section className="space-y-4" aria-label="Uso do PC">
      <PageTitle
        title={dashboard?.hostname ?? "Seu PC"}
        detail={dashboard ? `Atualizado às ${time.format(new Date(dashboard.updatedAt))}` : error ? "Sem resposta" : "Carregando"}
        action={
          <Button variant="outline" className="size-11 shrink-0 px-0" onClick={load} disabled={loading} aria-label="Atualizar" title="Atualizar">
            {loading ? <Spinner /> : <Icon name="refresh" className="size-5" />}
          </Button>
        }
      />
      {error && <Message tone="error">{error}</Message>}
      {!dashboard && !error && <Skeleton className="h-56" />}
      {dashboard && (
        <div className="rounded-2xl border border-border bg-surface">
          <ul className="space-y-4 p-4">
            {list
              .filter((t) => t.key === "cpu" || t.key === "ram" || t.key === "disk")
              .map((t) => (
                <li key={t.key}>
                  <div className="mb-1.5 flex items-center gap-2 text-sm">
                    <Icon name={t.icon} className="size-4 text-accent" />
                    <span className="font-medium">{t.label}</span>
                    <span className="truncate text-xs text-muted">{t.detail}</span>
                    <span className="ml-auto flex shrink-0 items-center gap-2">
                      <LevelTag level={t.level} />
                      <b className="text-base tabular-nums">{t.value}</b>
                    </span>
                  </div>
                  <Meter value={t.percent ?? 0} level={t.level} label={t.label} />
                </li>
              ))}
          </ul>
          {extras.length > 0 && (
            <ul className="flex flex-wrap gap-x-6 gap-y-2 border-t border-border px-4 py-3 text-sm">
              {extras.map((t) => (
                <li key={t.key} className="flex items-center gap-2">
                  <Icon name={t.icon} className="size-4 text-accent" />
                  <span className="text-muted">{t.key === "battery" ? `Bateria, ${t.detail}` : t.label}</span>
                  <b className="tabular-nums">{t.value}</b>
                  <LevelTag level={t.level} />
                </li>
              ))}
            </ul>
          )}
          <div className="grid grid-cols-2 divide-x divide-border border-t border-border">
            {[
              { label: "Processos", icon: "processes" as const, onClick: onProcesses },
              { label: "Métricas", icon: "chart" as const, onClick: onDetails },
            ].map((a) => (
              <button
                key={a.label}
                type="button"
                onClick={a.onClick}
                className="flex min-h-12 items-center justify-center gap-2 text-sm font-semibold text-accent hover:bg-surface-2"
              >
                <Icon name={a.icon} className="size-4" />
                {a.label}
              </button>
            ))}
          </div>
        </div>
      )}
    </section>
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
        <Button variant="ghost" className="px-3" onClick={load} disabled={loading}>
          {loading ? <Spinner /> : <Icon name="refresh" className="size-4" />} Atualizar
        </Button>
      </div>

      {error && <Message tone="error">{error}</Message>}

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
              <li key={t.key} className="rounded-xl border border-border p-3">
                <div className="flex items-center gap-1.5 text-sm font-medium">
                  <Icon name={t.icon} className="size-4 text-accent" />
                  {t.label}
                </div>
                <div className="mt-2 flex items-baseline justify-between gap-2">
                  <span className="text-2xl font-bold tracking-tight tabular-nums">{t.value}</span>
                  <LevelTag level={t.level} />
                </div>
                <div className="mb-2 text-xs text-muted">{t.detail}</div>
                {t.percent !== null && <Meter value={t.percent} level={t.level} label={t.label} />}
              </li>
            ))}
          </ul>

          <AlertList alerts={dashboard.alerts} onShowProcesses={onShowProcesses} />

          {insight !== null && (
          <div className="rounded-xl border border-border bg-surface-2 p-3">
            <div className="mb-1 flex items-center gap-1.5 text-sm font-semibold">
              <Icon name="sparkle" className="size-4 text-accent" />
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
