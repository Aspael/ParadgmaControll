"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { useChat } from "@/components/chat/ChatProvider";
import { Icon, type IconName } from "@/components/ui/Icon";
import { cn } from "@/components/ui/primitives";
import { SettingsDrawer } from "@/components/settings/SettingsDrawer";
import { IntegrationsSheet } from "@/components/integrations/IntegrationsSheet";

type Item = { href: string; label: string; icon: IconName };

const LEFT: Item[] = [{ href: "/", label: "Início", icon: "home" }];
const RIGHT: Item[] = [{ href: "/history", label: "Histórico", icon: "history" }];

/** Barra só com ícones, estilo Instagram/Facebook. A conversa fica no centro. */
export function BottomNav() {
  const pathname = usePathname();
  const chat = useChat();
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [integrationsOpen, setIntegrationsOpen] = useState(false);

  const link = (item: Item) => {
    const active = pathname === item.href;
    return (
      <li key={item.href} className="flex">
        <Link
          href={item.href}
          aria-label={item.label}
          title={item.label}
          aria-current={active ? "page" : undefined}
          className={cn(
            "relative flex flex-1 items-center justify-center py-3.5 transition active:scale-90",
            active ? "text-text" : "text-muted hover:text-text",
          )}
        >
          {/* Indicador da aba ativa no topo, como no Facebook. */}
          <span
            className={cn(
              "absolute top-0 h-0.5 w-8 rounded-full bg-accent transition-opacity",
              active ? "opacity-100" : "opacity-0",
            )}
            aria-hidden
          />
          <Icon name={item.icon} className="size-6" strokeWidth={active ? 2.4 : 1.8} />
        </Link>
      </li>
    );
  };

  return (
    <nav
      aria-label="Navegação principal"
      className="fixed inset-x-0 bottom-0 z-20 border-t border-border bg-bg/95 pb-[env(safe-area-inset-bottom)] backdrop-blur"
    >
      <ul className="mx-auto grid max-w-xl grid-cols-5 items-center">
        {LEFT.map(link)}
        <li className="flex">
          {/* Integrações: Claude Code, Codex, OpenCode e Ollama (pop-up). */}
          <button
            type="button"
            onClick={() => setIntegrationsOpen(true)}
            aria-label="Integrações"
            title="Integrações"
            className={cn(
              "flex flex-1 items-center justify-center py-3.5 transition active:scale-90",
              integrationsOpen ? "text-text" : "text-muted hover:text-text",
            )}
          >
            <Icon name="plug" className="size-6" strokeWidth={integrationsOpen ? 2.4 : 1.8} />
          </button>
        </li>
        <li className="flex justify-center">
          <button
            type="button"
            onClick={chat.open}
            aria-label="Abrir mini conversa"
            title="Mini conversa"
            className={cn(
              "relative grid size-12 place-items-center rounded-2xl text-white shadow-lg transition active:scale-90",
              "bg-gradient-to-br from-accent to-accent-strong",
            )}
          >
            <Icon name="chat" className="size-6" />
            {(chat.needsAttention || chat.busy) && (
              <span
                className={cn(
                  "absolute -top-1 -right-1 size-3.5 rounded-full border-2 border-bg",
                  chat.needsAttention ? "animate-pulse bg-critical" : "bg-warning",
                )}
                aria-label={chat.needsAttention ? "Confirmação pendente" : "Tarefa em andamento"}
              />
            )}
          </button>
        </li>
        {RIGHT.map(link)}
        <li className="flex">
          {/* Ajustes abre uma gaveta lateral em vez de uma tela inteira. */}
          <button
            type="button"
            onClick={() => setSettingsOpen(true)}
            aria-label="Ajustes"
            title="Ajustes"
            className={cn(
              "flex flex-1 items-center justify-center py-3.5 transition active:scale-90",
              settingsOpen ? "text-text" : "text-muted hover:text-text",
            )}
          >
            <Icon name="settings" className="size-6" strokeWidth={settingsOpen ? 2.4 : 1.8} />
          </button>
        </li>
      </ul>
      <SettingsDrawer open={settingsOpen} onClose={() => setSettingsOpen(false)} />
      <IntegrationsSheet open={integrationsOpen} onClose={() => setIntegrationsOpen(false)} />
    </nav>
  );
}
