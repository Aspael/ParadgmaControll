"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { useChat } from "@/components/chat/ChatProvider";
import { Icon, type IconName } from "@/components/ui/Icon";
import { cn } from "@/components/ui/primitives";
import { SettingsDrawer } from "@/components/settings/SettingsDrawer";
import { IntegrationsSheet } from "@/components/integrations/IntegrationsSheet";
import { tr } from "@/lib/i18n";
import { useLanguage } from "@/lib/useLanguage";

const ITEM = "relative flex min-h-16 w-full flex-col items-center justify-center gap-1 text-[0.6875rem] font-medium transition-colors";

/** Ícone com o nome embaixo. O item ativo fica vermelho, com uma linha no topo. */
function Item({ icon, label, active }: { icon: IconName; label: string; active: boolean }) {
  return (
    <>
      {active && <span className="absolute inset-x-3 top-0 h-0.5 bg-accent" aria-hidden />}
      <Icon name={icon} className="size-6" strokeWidth={active ? 2.2 : 1.8} />
      {label}
    </>
  );
}

const tone = (active: boolean) => cn(ITEM, active ? "text-accent" : "text-muted hover:text-text");

/** Barra de navegação. A conversa fica no centro. */
export function BottomNav() {
  useLanguage();
  const pathname = usePathname();
  const chat = useChat();
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [integrationsOpen, setIntegrationsOpen] = useState(false);

  const link = (href: string, label: string, icon: IconName) => {
    const active = (pathname.replace(/\/$/, "") || "/") === href;
    return (
      <li>
        <Link href={href} aria-current={active ? "page" : undefined} className={tone(active)}>
          <Item icon={icon} label={label} active={active} />
        </Link>
      </li>
    );
  };

  return (
    <nav
      aria-label={tr("Navegação principal")}
      className="fixed inset-x-0 bottom-0 z-20 border-t border-border bg-surface pb-[env(safe-area-inset-bottom)]"
    >
      <ul className="mx-auto grid max-w-xl grid-cols-5 items-center">
        {link("/", tr("Início"), "home")}
        <li>
          {/* Integrações: Claude Code, Codex, OpenCode e Ollama (pop-up). */}
          <button type="button" onClick={() => setIntegrationsOpen(true)} className={tone(integrationsOpen)}>
            <Item icon="plug" label={tr("Integrações")} active={integrationsOpen} />
          </button>
        </li>
        <li>
          <button type="button" onClick={chat.open} aria-label={tr("Abrir mini conversa")} className={cn(ITEM, "text-text")}>
            <span className="relative -my-1 grid h-8 w-14 place-items-center rounded-xl bg-accent text-white hover:bg-accent-strong">
              <Icon name="chat" className="size-5" />
              {(chat.needsAttention || chat.busy) && (
                <span
                  className="absolute -top-1 -right-1 size-3.5 rounded-full border-2 border-surface bg-warning"
                  role="img"
                  aria-label={chat.needsAttention ? tr("Confirmação pendente") : tr("Tarefa em andamento")}
                />
              )}
            </span>
            {tr("Conversar")}
          </button>
        </li>
        {link("/history", tr("Histórico"), "history")}
        <li>
          {/* Ajustes abre uma gaveta lateral em vez de uma tela inteira. */}
          <button type="button" onClick={() => setSettingsOpen(true)} className={tone(settingsOpen)}>
            <Item icon="settings" label={tr("Ajustes")} active={settingsOpen} />
          </button>
        </li>
      </ul>
      <SettingsDrawer open={settingsOpen} onClose={() => setSettingsOpen(false)} />
      <IntegrationsSheet open={integrationsOpen} onClose={() => setIntegrationsOpen(false)} />
    </nav>
  );
}
