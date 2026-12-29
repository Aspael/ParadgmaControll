"use client";

import { useState } from "react";
import { useChat } from "@/components/chat/ChatProvider";
import { ProcessList } from "@/components/processes/ProcessList";
import { ToolsPanel } from "@/components/tools/ToolsPanel";
import { Icon } from "@/components/ui/Icon";
import { Sheet } from "@/components/ui/Sheet";
import { AppsPanel } from "./AppsPanel";
import { MetricsSummary, MetricsView, useDashboard } from "./MetricsPanel";
import { tr } from "@/lib/i18n";
import { useLanguage } from "@/lib/useLanguage";

type Panel = "metrics" | "processes" | "apps";

export function HomeScreen() {
  useLanguage();
  const chat = useChat();
  const metrics = useDashboard();
  const [panel, setPanel] = useState<Panel | null>(null);

  return (
    <div className="grid items-start gap-6 lg:grid-cols-2 lg:gap-8">
      <div className="space-y-6">
        <MetricsSummary state={metrics} onDetails={() => setPanel("metrics")} onProcesses={() => setPanel("processes")} />

        <button
          type="button"
          onClick={chat.open}
          className="flex min-h-13 w-full items-center gap-3 rounded-2xl border border-border bg-surface pr-1.5 pl-4 text-left text-sm text-muted transition-colors hover:border-accent"
        >
          <span className="flex-1">{tr("Peça algo ao seu PC")}</span>
          <span className="grid size-10 place-items-center rounded-xl bg-accent text-white">
            <Icon name="send" className="size-5" />
          </span>
        </button>
      </div>

      <ToolsPanel onApps={() => setPanel("apps")} />

      <Sheet icon="chart" open={panel === "metrics"} onClose={() => setPanel(null)} title={tr("Métricas do PC")}>
        <MetricsView state={metrics} onShowProcesses={() => setPanel("processes")} />
      </Sheet>

      <Sheet icon="processes" open={panel === "processes"} onClose={() => setPanel(null)} title={tr("Processos")}>
        {/* Monta só quando aberto: a lista é recarregada a cada abertura. */}
        {panel === "processes" && <ProcessList />}
      </Sheet>

      <Sheet icon="apps" open={panel === "apps"} onClose={() => setPanel(null)} title={tr("Programas instalados")}>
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
