import type { ReactNode } from "react";
import { ChatProvider } from "@/components/chat/ChatProvider";
import { BottomNav } from "@/components/layout/BottomNav";
import { TopBar } from "@/components/layout/TopBar";

export default function MainLayout({ children }: { children: ReactNode }) {
  return (
    <ChatProvider>
      <TopBar />
      <main className="mx-auto w-full max-w-xl flex-1 px-4 pt-4 pb-28">{children}</main>
      <BottomNav />
    </ChatProvider>
  );
}
