"use client";

import { useEffect, useState } from "react";
import { cleanText } from "@/lib/sanitize";
import type { Confirmation, RiskLevel } from "@/lib/types";
import { Icon } from "@/components/ui/Icon";
import { Button, cn } from "@/components/ui/primitives";
import { tr } from "@/lib/i18n";

export type ConfirmationState = "pending" | "approved" | "denied" | "expired";

const RISK_LABEL: Record<RiskLevel, string> = {
  get read() { return tr("Leitura"); },
  get low() { return tr("Risco baixo"); },
  get medium() { return tr("Risco médio"); },
  get high() { return tr("Risco alto"); },
  get critical() { return tr("Crítico"); },
};

function secondsLeft(expiresAt: string) {
  return Math.max(0, Math.round((new Date(expiresAt).getTime() - Date.now()) / 1000));
}

export function ConfirmationCard({
  confirmation,
  state,
  onDecide,
}: {
  confirmation: Confirmation;
  state: ConfirmationState;
  onDecide: (approved: boolean) => void;
}) {
  const [left, setLeft] = useState(() => secondsLeft(confirmation.expiresAt));
  const high = confirmation.risk === "high" || confirmation.risk === "critical";

  useEffect(() => {
    if (state !== "pending") return;
    const timer = setInterval(() => {
      const s = secondsLeft(confirmation.expiresAt);
      setLeft(s);
      // Sem resposta no prazo, a ação é negada (o servidor também nega).
      if (s === 0) onDecide(false);
    }, 1000);
    return () => clearInterval(timer);
  }, [state, confirmation.expiresAt, onDecide]);

  return (
    <div
      className={cn(
        "rounded-xl border p-3",
        high ? "border-critical/50 bg-critical/10" : "border-warning/50 bg-warning/10",
      )}
    >
      <div className="mb-2 flex items-center justify-between gap-2 text-xs">
        <span className={cn("flex items-center gap-1.5 font-semibold", high ? "text-critical" : "text-warning")}>
          <Icon name="shield" className="size-3.5" />
          {tr("Confirmação necessária · {0}", RISK_LABEL[confirmation.risk])}
        </span>
        {state === "pending" && (
          <span className="tabular-nums text-muted">
            {Math.floor(left / 60)}:{String(left % 60).padStart(2, "0")}
          </span>
        )}
      </div>

      {/* Resumo gerado pelo código com a ação e os argumentos reais. */}
      <p className="text-sm font-medium">{cleanText(confirmation.summary, 200)}</p>
      <p className="mt-0.5 font-mono text-xs text-muted">{confirmation.tool}</p>

      {confirmation.warning && (
        <p className="mt-2 flex items-start gap-1.5 text-xs text-critical">
          <Icon name="alert" className="mt-0.5 size-3.5 shrink-0" />
          {cleanText(confirmation.warning, 200)}
        </p>
      )}

      {state === "pending" ? (
        <div className="mt-3 grid grid-cols-2 gap-2">
          <Button variant="outline" onClick={() => onDecide(false)}>
            <Icon name="x" className="size-4" />{tr(" Negar")}
          </Button>
          <Button variant={high ? "danger" : "primary"} onClick={() => onDecide(true)}>
            <Icon name="check" className="size-4" />{tr(" Aprovar")}
          </Button>
        </div>
      ) : (
        <p className={cn("mt-2 text-xs font-medium", state === "approved" ? "text-ok" : "text-muted")}>
          {state === "approved" ? tr("Aprovado") : state === "expired" ? tr("Expirou — negado") : tr("Negado")}
        </p>
      )}
    </div>
  );
}
