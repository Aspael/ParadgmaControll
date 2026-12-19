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

// Cores para o ícone gerado (quando não há ícone real do executável).
const PALETTE = ["#ea580c", "#2563eb", "#16a34a", "#9333ea", "#db2777", "#0891b2", "#ca8a04", "#4f46e5"];

function colorFor(name: string) {
  let hash = 0;
  for (const ch of name) hash = (hash * 31 + ch.charCodeAt(0)) >>> 0;
  return PALETTE[hash % PALETTE.length];
}

/**
 * Ícone do programa. Com `iconUrl` (PNG extraído do .exe pelo back-end, mesma origem)
 * mostra a imagem; sem ela, ou se falhar, gera um ícone com a inicial e o símbolo da categoria.
 */
export function AppIcon({
  name,
  category,
  iconUrl,
  size = "md",
}: {
  name: string;
  category: AppCategory;
  iconUrl: string | null;
  size?: "md" | "lg";
}) {
  const [failed, setFailed] = useState(false);
  const box = size === "lg" ? "size-16 rounded-2xl text-2xl" : "size-11 rounded-xl text-base";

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

  const initial = name.trim().charAt(0).toUpperCase() || "?";
  return (
    <span
      className={cn(box, "relative grid shrink-0 place-items-center font-bold text-white shadow-sm")}
      style={{ background: colorFor(name) }}
      aria-hidden
    >
      {initial}
      <span className="absolute -right-1 -bottom-1 grid size-5 place-items-center rounded-full border-2 border-surface bg-surface text-text">
        <Icon name={CATEGORY_ICONS[category]} className="size-3" />
      </span>
    </span>
  );
}
