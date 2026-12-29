"use client";

import { useEffect, useState } from "react";
import { disablePush, enablePush, getPushState, testPush, type PushState } from "@/lib/notices";
import { reason } from "@/components/integrations/antUi";
import { Button, Message } from "@/components/ui/primitives";
import { Switch } from "@/components/ui/Switch";
import { tr } from "@/lib/i18n";

/** Liga os avisos com o app fechado, neste aparelho. */
export function NotificationSettings({ demo }: { demo: boolean }) {
  const [state, setState] = useState<PushState | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    getPushState()
      .then((s) => alive && setState(s))
      .catch(() => alive && setState("unsupported"));
    return () => {
      alive = false;
    };
  }, []);

  async function run(action: () => Promise<PushState | void>) {
    setBusy(true);
    setError(null);
    try {
      setState((await action()) ?? state);
    } catch (e) {
      setError(e instanceof DOMException ? tr("O navegador não conseguiu ligar os avisos. Confira a internet e o Google Play Services.") : reason(e));
    } finally {
      setBusy(false);
    }
  }

  const locked = demo || busy || state === null || state === "unsupported" || state === "blocked";
  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between gap-4 rounded-xl bg-surface-2 p-3">
        <div>
          <p className="text-sm font-medium">{tr("Avisos no celular")}</p>
          <p className="mt-0.5 text-xs leading-snug text-muted">{tr("Aprovar ou negar tarefas e saber quando um plano termina, mesmo com o app fechado.")}</p>
        </div>
        <Switch checked={state === "on"} disabled={locked} onChange={(on) => run(on ? enablePush : disablePush)} label={tr("Avisos no celular")} />
      </div>
      {demo && <p className="text-xs text-muted">{tr("Desligue o modo demonstração para usar os avisos.")}</p>}
      {!demo && state === "blocked" && <Message tone="warning">{tr("Os avisos estão bloqueados. Libere nas permissões do site no Chrome e abra os Ajustes de novo.")}</Message>}
      {!demo && state === "unsupported" && <Message tone="info">{tr("Este navegador não recebe avisos. No celular, use o Chrome e o endereço https.")}</Message>}
      {!demo && state === "on" && (
        <Button variant="outline" className="w-full" disabled={busy} onClick={() => run(testPush)}>
          {tr("Enviar aviso de teste")}
        </Button>
      )}
      {error && <Message tone="error">{error}</Message>}
    </div>
  );
}
