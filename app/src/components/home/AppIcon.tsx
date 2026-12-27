"use client";

import { useState } from "react";
import type { AppCategory } from "@/lib/types";
import { Icon, type IconName } from "@/components/ui/Icon";
import { cn } from "@/components/ui/primitives";

export const CATEGORY_ICONS: Record<AppCategory, IconName> = {
  browser: "globe",
  code_editor: "code",
  music: "music",
  video: "video",
  communication: "chat",
  game: "game",
  office: "doc",
  other: "apps",
};

/**
 * Ícone do programa. Com `iconUrl` (PNG extraído do .exe pelo back-end, mesma origem)
 * mostra a imagem; sem ela, ou se falhar, mostra o símbolo da categoria.
 */
export function AppIcon({
  category,
  iconUrl,
  size = "md",
}: {
  category: AppCategory;
  iconUrl: string | null;
  size?: "md" | "lg";
}) {
  const [failed, setFailed] = useState(false);
  const box = size === "lg" ? "size-16 rounded-2xl" : "size-11 rounded-xl";

  if (iconUrl && !failed) {
    return (
      // eslint-disable-next-line @next/next/no-img-element -- ícone local do PC, sem otimização de imagem
      <img
        src={iconUrl}
        alt=""
        onError={() => setFailed(true)}
        className={cn(box, "shrink-0 bg-surface-2 object-contain p-1.5")}
      />
    );
  }

  return (
    <span className={cn(box, "grid shrink-0 place-items-center bg-surface-2 text-accent")} aria-hidden>
      <Icon name={CATEGORY_ICONS[category]} className={size === "lg" ? "size-8" : "size-5"} />
    </span>
  );
}
