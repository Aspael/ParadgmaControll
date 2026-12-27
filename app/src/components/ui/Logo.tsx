/** Marca do Paradgma: o "P" num quadrado vermelho, com o nome ao lado. */
export function Logo() {
  return (
    <span className="flex items-center gap-2.5 text-lg font-bold tracking-tight">
      <svg viewBox="0 0 256 256" className="size-7" aria-hidden>
        <rect width="256" height="256" rx="44" className="fill-accent" />
        <path d="M84 196V60h58a40 40 0 0 1 0 80h-30v56Z" fill="none" stroke="#fff" strokeWidth="28" strokeLinejoin="round" />
        <circle cx="176" cy="188" r="16" fill="#fff" />
      </svg>
      Paradgma
    </span>
  );
}
