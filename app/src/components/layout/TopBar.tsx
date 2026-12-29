"use client";

import Link from "next/link";
import { SessionIcon } from "@/components/integrations/SessionIcon";
import { Icon } from "@/components/ui/Icon";
import { Logo } from "@/components/ui/Logo";
import { tr } from "@/lib/i18n";
import { useLanguage } from "@/lib/useLanguage";

export function TopBar() {
  useLanguage();
  return (
    <header className="sticky top-0 z-20 border-b border-border bg-surface pt-[env(safe-area-inset-top)]">
      <div className="mx-auto flex min-h-14 max-w-xl items-center justify-between pr-[max(1rem,env(safe-area-inset-right))] pl-[max(1rem,env(safe-area-inset-left))] lg:max-w-5xl">
        <Logo />
        <div className="flex items-center gap-1">
          <SessionIcon />
          <Link href="/board" aria-label={tr("Abrir o quadro em tela cheia")} title={tr("Abrir o quadro em tela cheia")} className="-mr-2 grid size-11 place-items-center rounded-xl text-muted hover:text-accent">
            <Icon name="board" className="size-5" />
          </Link>
        </div>
      </div>
    </header>
  );
}
