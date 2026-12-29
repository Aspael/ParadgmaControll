import type { ReactNode } from "react";
import { ChatProvider } from "@/components/chat/ChatProvider";
import { BottomNav } from "@/components/layout/BottomNav";
import { NoticeCenter } from "@/components/layout/NoticeCenter";
import { TopBar } from "@/components/layout/TopBar";

export default function MainLayout({ children }: { children: ReactNode }) {
  return (
    <ChatProvider>
      <TopBar />
      <main className="mx-auto w-full max-w-xl flex-1 pt-5 pr-[max(1rem,env(safe-area-inset-right))] pl-[max(1rem,env(safe-area-inset-left))] pb-[calc(6rem+env(safe-area-inset-bottom))] lg:max-w-5xl">{children}</main>
      <BottomNav />
      <NoticeCenter />
    </ChatProvider>
  );
}
