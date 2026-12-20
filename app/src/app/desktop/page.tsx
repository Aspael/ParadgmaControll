import type { Metadata } from "next";
import { DesktopPanel } from "@/components/desktop/DesktopPanel";

export const metadata: Metadata = { title: "Paradgma · Painel do PC" };

export default function DesktopPage() {
  return <DesktopPanel />;
}
