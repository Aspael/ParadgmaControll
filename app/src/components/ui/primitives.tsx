import type { ButtonHTMLAttributes, ReactNode } from "react";
import type { AlertLevel } from "@/lib/types";
import { Icon, type IconName } from "./Icon";
import { tr } from "@/lib/i18n";

export function cn(...classes: (string | false | null | undefined)[]) {
  return classes.filter(Boolean).join(" ");
}

/** Título de tela: um por página. */
export function PageTitle({ title, detail, action }: { title: ReactNode; detail?: ReactNode; action?: ReactNode }) {
  return (
    <header className="flex items-start justify-between gap-3">
      <div className="min-w-0">
        <h1 className="text-2xl font-bold tracking-tight break-words">{title}</h1>
        {detail && <p className="mt-0.5 text-sm text-muted">{detail}</p>}
      </div>
      {action}
    </header>
  );
}

/** Título de uma parte da tela, com o ícone em vermelho. */
export function Heading({ icon, children, action }: { icon: IconName; children: ReactNode; action?: ReactNode }) {
  return (
    <div className="flex min-h-8 items-center justify-between gap-2">
      <h2 className="flex items-center gap-2 text-base font-semibold">
        <Icon name={icon} className="size-5 text-accent" />
        {children}
      </h2>
      {action}
    </div>
  );
}

type Variant = "primary" | "ghost" | "danger" | "outline";

const VARIANTS: Record<Variant, string> = {
  primary: "bg-accent text-white hover:bg-accent-strong",
  ghost: "text-muted hover:bg-surface-2 hover:text-text",
  danger: "bg-critical text-white hover:opacity-90",
  outline: "border border-border bg-surface text-text hover:border-accent hover:text-accent",
};

export function Button({
  variant = "primary",
  icon,
  className,
  children,
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant; icon?: IconName }) {
  return (
    <button
      type="button"
      className={cn(
        "inline-flex items-center justify-center gap-2 rounded-xl text-sm font-semibold transition-colors",
        "disabled:cursor-not-allowed disabled:opacity-50",
        // Quem passa a própria altura ou margem interna substitui a padrão.
        !className?.includes("min-h-") && "min-h-11",
        !className?.includes("px-") && "px-4",
        VARIANTS[variant],
        className,
      )}
      {...props}
    >
      {icon && <Icon name={icon} className="size-4 shrink-0" />}
      {children}
    </button>
  );
}

type Tone = "ok" | "warning" | "error" | "info";

const TONES: Record<Tone, { box: string; mark: string; icon: IconName }> = {
  ok: { box: "border-ok/40 bg-ok/10", mark: "text-ok", icon: "check" },
  warning: { box: "border-warning/50 bg-warning/10", mark: "text-warning", icon: "alert" },
  error: { box: "border-critical/50 bg-critical/10", mark: "text-critical", icon: "alert" },
  info: { box: "border-border bg-surface-2", mark: "text-accent", icon: "info" },
};

/** Aviso com ícone: erro e ação são vermelhos, então o tom nunca depende só da cor. */
export function Message({ tone, children, className }: { tone: Tone; children: ReactNode; className?: string }) {
  const t = TONES[tone];
  return (
    <div
      role={tone === "error" ? "alert" : "status"}
      className={cn("flex items-start gap-2.5 rounded-xl border px-3 py-2.5 text-sm", t.box, className)}
    >
      <Icon name={t.icon} className={cn("mt-0.5 size-4 shrink-0", t.mark)} />
      <div className="min-w-0 flex-1 break-words">{children}</div>
    </div>
  );
}

/** Tela sem nada para mostrar: diz o que falta e, se der, o que fazer. */
export function Empty({ icon, children, action }: { icon: IconName; children: ReactNode; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center gap-3 px-4 py-8 text-center text-sm text-muted">
      <Icon name={icon} className="size-7 text-accent" />
      <p className="max-w-xs">{children}</p>
      {action}
    </div>
  );
}

/** Abas com sublinhado vermelho na ativa. */
export function Tabs<T extends string>({
  label,
  tabs,
  value,
  onChange,
}: {
  label: string;
  tabs: readonly { id: T; label: string; icon: IconName }[];
  value: T;
  onChange: (id: T) => void;
}) {
  return (
    <div role="tablist" aria-label={label} className="flex border-b border-border">
      {tabs.map((t) => (
        <button
          key={t.id}
          type="button"
          role="tab"
          aria-selected={value === t.id}
          onClick={() => onChange(t.id)}
          className={cn(
            "-mb-px flex min-h-11 flex-1 items-center justify-center gap-1.5 border-b-2 px-1 text-sm font-semibold transition-colors",
            value === t.id ? "border-accent text-accent" : "border-transparent text-muted hover:text-text",
          )}
        >
          <Icon name={t.icon} className={cn("size-4 shrink-0", tabs.length > 3 && "max-[359px]:hidden")} />
          {t.label}
        </button>
      ))}
    </div>
  );
}

export const LEVEL_TEXT: Record<AlertLevel, string> = {
  ok: "text-ok",
  warning: "text-warning",
  critical: "text-critical",
};

/** Barra vermelha. O nível de atenção muda a cor e deve vir escrito ao lado (ver LevelTag). */
export function Meter({ value, level = "ok", label }: { value: number; level?: AlertLevel; label?: string }) {
  return (
    <div
      className="h-2 w-full overflow-hidden rounded-full bg-surface-2"
      role="meter"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={value}
    >
      <div
        className={cn("h-full rounded-full transition-[width] duration-500", level === "warning" ? "bg-warning" : "bg-accent")}
        style={{ width: `${Math.min(100, Math.max(0, value))}%` }}
      />
    </div>
  );
}

/** "Alto" ou "Crítico" com ícone. Nada quando está normal. */
export function LevelTag({ level }: { level: AlertLevel }) {
  if (level === "ok") return null;
  return (
    <span className={cn("inline-flex items-center gap-1 text-xs font-semibold", LEVEL_TEXT[level])}>
      <Icon name="alert" className="size-3.5" />
      {level === "critical" ? tr("Crítico") : tr("Alto")}
    </span>
  );
}

export function Badge({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-lg border border-border px-1.5 py-0.5 text-xs font-medium",
        className ?? "text-muted",
      )}
    >
      {children}
    </span>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn("animate-pulse rounded-lg bg-surface-2 motion-reduce:animate-none", className)} />;
}

export function Spinner({ className = "size-4" }: { className?: string }) {
  return (
    <span
      className={cn("inline-block animate-spin rounded-full border-2 border-current border-t-transparent", className)}
      aria-hidden
    />
  );
}
