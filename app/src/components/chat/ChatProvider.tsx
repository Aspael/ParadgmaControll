"use client";

import { createContext, useCallback, useContext, useMemo, useRef, useState, type ReactNode } from "react";
import { Sheet } from "@/components/ui/Sheet";
import { MiniChat } from "./MiniChat";
import { tr } from "@/lib/i18n";
import { useLanguage } from "@/lib/useLanguage";

interface ChatContextValue {
  isOpen: boolean;
  /** Há tarefa em andamento ou confirmação esperando resposta. */
  busy: boolean;
  needsAttention: boolean;
  open: () => void;
  /** Abre a conversa com o campo PREENCHIDO. O envio continua dependendo do usuário. */
  openWith: (text: string) => void;
}

const ChatContext = createContext<ChatContextValue | null>(null);

export function useChat() {
  const ctx = useContext(ChatContext);
  if (!ctx) throw new Error("useChat precisa estar dentro de <ChatProvider>");
  return ctx;
}

export function ChatProvider({ children }: { children: ReactNode }) {
  useLanguage();
  const [isOpen, setIsOpen] = useState(false);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [needsAttention, setNeedsAttention] = useState(false);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  const focusInput = useCallback(() => {
    requestAnimationFrame(() => {
      const input = inputRef.current;
      if (!input) return;
      input.focus();
      input.setSelectionRange(input.value.length, input.value.length);
    });
  }, []);

  const open = useCallback(() => {
    setIsOpen(true);
    focusInput();
  }, [focusInput]);

  const openWith = useCallback(
    (text: string) => {
      setDraft(text);
      setIsOpen(true);
      focusInput();
    },
    [focusInput],
  );

  // Confirmação pendente: a conversa abre sozinha para o usuário decidir.
  const onConfirmationNeeded = useCallback(() => {
    setNeedsAttention(true);
    setIsOpen(true);
  }, []);

  const clearAttention = useCallback(() => setNeedsAttention(false), []);

  const value = useMemo(
    () => ({ isOpen, busy, needsAttention, open, openWith }),
    [isOpen, busy, needsAttention, open, openWith],
  );

  return (
    <ChatContext.Provider value={value}>
      {children}
      {/* Sempre montado: fechar o pop-up não perde a conversa nem a tarefa em andamento. */}
      <Sheet
        open={isOpen}
        onClose={() => setIsOpen(false)}
        title={tr("Mini conversa")} icon="chat"
        className="h-[88dvh] sm:h-[70dvh]"
        bodyClassName="flex flex-col"
      >
        <MiniChat
          draft={draft}
          onDraftChange={setDraft}
          inputRef={inputRef}
          onBusyChange={setBusy}
          onConfirmationNeeded={onConfirmationNeeded}
          onConfirmationsResolved={clearAttention}
        />
      </Sheet>
    </ChatContext.Provider>
  );
}
