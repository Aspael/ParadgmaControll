"use client";

import { LANGUAGES, setLanguage, tr, type Language } from "@/lib/i18n";
import { useLanguage } from "@/lib/useLanguage";
import { cn } from "@/components/ui/primitives";

/** Português, inglês ou espanhol. Cada idioma aparece com o próprio nome. */
export function LanguagePicker({ onPick }: { onPick?: (language: Language) => void }) {
  const language = useLanguage();
  return (
    <div role="radiogroup" aria-label={tr("Idioma")} className="grid grid-cols-3 gap-2">
      {LANGUAGES.map((l) => {
        const selected = language === l.id;
        return (
          <button
            key={l.id}
            type="button"
            role="radio"
            aria-checked={selected}
            lang={l.locale}
            onClick={() => {
              setLanguage(l.id);
              onPick?.(l.id);
            }}
            className={cn(
              "min-h-11 rounded-xl border px-2 text-sm font-medium transition-colors",
              selected ? "border-accent text-accent ring-1 ring-accent" : "border-border text-muted hover:border-accent",
            )}
          >
            {l.name}
          </button>
        );
      })}
    </div>
  );
}
