import type { Metadata } from "next";
import { DesktopPanel } from "@/components/desktop/DesktopPanel";

export const metadata: Metadata = { title: "PARADGMA" };

export default function DesktopPage() {
  return <DesktopPanel />;
}
