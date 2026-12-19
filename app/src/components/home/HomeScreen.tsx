"use client";

import { useState } from "react";
import { useChat } from "@/components/chat/ChatProvider";
import { ProcessList } from "@/components/processes/ProcessList";
import { Icon, type IconName } from "@/components/ui/Icon";
import { Sheet } from "@/components/ui/Sheet";
import { AppsPanel } from "./AppsPanel";
import { MetricsView, useDashboard } from "./MetricsPanel";

type Panel = "metrics" | "processes" | "apps";

const PANEL_TITLES: Record<Panel, string> = {
  metrics: "Métricas do PC",
  processes: "Processos",
  apps: "Programas instalados",
};

/** Mini ícone com texto. Toque abre o pop-up correspondente. */
function Tile({ icon, label, onClick }: { icon: IconName; label: string; onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="flex flex-col items-center gap-2 rounded-2xl border border-border bg-surface px-2 py-4 text-center shadow-sm transition hover:border-accent/50 active:scale-95"
    >
      <span className="grid size-14 place-items-center rounded-2xl bg-gradient-to-br from-accent to-accent-strong text-white shadow-md">
        <Icon name={icon} className="size-7" />
      </span>
      <span className="text-sm font-semibold">{label}</span>
    </button>
  );
}

export function HomeScreen() {
  const chat = useChat();
  const metrics = useDashboard();
  const [panel, setPanel] = useState<Panel | null>(null);

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-3 gap-3">
        <Tile icon="cpu" label="Métricas" onClick={() => setPanel("metrics")} />
        <Tile icon="processes" label="Processos" onClick={() => setPanel("processes")} />
        <Tile icon="apps" label="Programas" onClick={() => setPanel("apps")} />
      </div>

      <Sheet open={panel === "metrics"} onClose={() => setPanel(null)} title={PANEL_TITLES.metrics}>
        <MetricsView state={metrics} onShowProcesses={() => setPanel("processes")} />
      </Sheet>

      <Sheet open={panel === "processes"} onClose={() => setPanel(null)} title={PANEL_TITLES.processes}>
        {/* Monta só quando aberto: a lista é recarregada a cada abertura. */}
        {panel === "processes" && <ProcessList />}
      </Sheet>

      <Sheet open={panel === "apps"} onClose={() => setPanel(null)} title={PANEL_TITLES.apps}>
        {/* Sugestão: abre a conversa com o campo PREENCHIDO; o envio depende do usuário. */}
        <AppsPanel
          onSuggestion={(prompt) => {
            setPanel(null);
            chat.openWith(prompt);
          }}
        />
      </Sheet>
    </div>
  );
}
