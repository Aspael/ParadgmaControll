import { SessionIcon } from "@/components/integrations/SessionIcon";
import { Logo } from "@/components/ui/Logo";

export function TopBar() {
  return (
    <header className="sticky top-0 z-20 border-b border-border bg-surface pt-[env(safe-area-inset-top)]">
      <div className="mx-auto flex min-h-14 max-w-xl items-center justify-between px-4 lg:max-w-5xl">
        <Logo />
        <SessionIcon />
      </div>
    </header>
  );
}
