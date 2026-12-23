"use client";

import { useEffect, useRef, type ReactNode } from "react";
import { Icon } from "./Icon";
import { cn } from "./primitives";

/**
 * Pop-up baseado em <dialog> nativo: foco preso dentro dele, Esc fecha, fundo escurecido.
 * - side="bottom" (padrão): sobe de baixo no celular, centralizado em telas maiores.
 * - side="right": gaveta lateral que desliza da direita (usada em Ajustes).
 */
export function Sheet({
  open,
  onClose,
  title,
  children,
  side = "bottom",
  className,
  bodyClassName,
}: {
  open: boolean;
  onClose: () => void;
  title: ReactNode;
  children: ReactNode;
  side?: "bottom" | "right";
  className?: string;
  bodyClassName?: string;
}) {
  const ref = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);

  return (
    <dialog
      ref={ref}
      // Ignora o fechamento de um pop-up aberto dentro deste (ex.: confirmação).
      onClose={(e) => e.target === ref.current && onClose()}
      // Toque no fundo escurecido fecha o pop-up.
      onClick={(e) => e.target === ref.current && onClose()}
      className={cn(
        "sheet bg-surface p-0 text-text shadow-2xl backdrop:bg-black/50 backdrop:backdrop-blur-[2px]",
        side === "bottom" && [
          "fixed inset-x-0 top-auto bottom-0 m-0 mx-auto w-full max-w-xl",
          "max-h-[88dvh] rounded-t-3xl border border-b-0 border-border",
          "sm:top-0 sm:bottom-0 sm:my-auto sm:h-fit sm:rounded-3xl sm:border-b",
        ].join(" "),
        side === "right" && [
          "sheet-right fixed inset-y-0 right-0 left-auto m-0 h-dvh max-h-none",
          "w-[86%] max-w-sm rounded-l-3xl border-l border-border",
        ].join(" "),
        className,
      )}
    >
      <div className="flex h-full max-h-[inherit] flex-col">
        {side === "bottom" && <div className="mx-auto mt-2 h-1 w-10 rounded-full bg-border sm:hidden" aria-hidden />}
        <header
          className={cn(
            "flex items-center justify-between gap-3 px-5 pb-2",
            side === "right" ? "pt-[max(1rem,env(safe-area-inset-top))]" : "pt-3",
          )}
        >
          <h2 className="min-w-0 truncate text-base font-semibold">{title}</h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Fechar"
            className="grid size-9 shrink-0 place-items-center rounded-full text-muted hover:bg-surface-2 hover:text-text"
          >
            <Icon name="x" className="size-5" />
          </button>
        </header>
        <div className={cn("min-h-0 flex-1 overflow-y-auto px-5 pb-[max(1.25rem,env(safe-area-inset-bottom))]", bodyClassName)}>
          {children}
        </div>
      </div>
    </dialog>
  );
}

/** Pop-up de confirmação "Sim / Não". */
export function ConfirmSheet({
  open,
  title,
  message,
  confirmLabel = "Sim",
  cancelLabel = "Não",
  danger = false,
  busy = false,
  onConfirm,
  onCancel,
}: {
  open: boolean;
  title: ReactNode;
  message: ReactNode;
  confirmLabel?: string;
  cancelLabel?: string;
  danger?: boolean;
  busy?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}) {
  return (
    <Sheet open={open} onClose={onCancel} title={title}>
      <div className="text-sm leading-relaxed text-muted">{message}</div>
      <div className="mt-5 grid grid-cols-2 gap-2">
        <button
          type="button"
          onClick={onCancel}
          className="min-h-11 rounded-xl border border-border text-sm font-medium hover:bg-surface-2"
        >
          {cancelLabel}
        </button>
        <button
          type="button"
          onClick={onConfirm}
          disabled={busy}
          className={cn(
            "min-h-11 rounded-xl text-sm font-medium text-white transition disabled:opacity-50",
            danger ? "bg-critical hover:brightness-110" : "bg-accent hover:bg-accent-strong",
          )}
        >
          {busy ? "Aguarde…" : confirmLabel}
        </button>
      </div>
    </Sheet>
  );
}
