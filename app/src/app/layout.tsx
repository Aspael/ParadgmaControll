import type { Metadata, Viewport } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import { LanguageLoader } from "@/components/layout/LanguageLoader";
import { LANGUAGE_INIT_SCRIPT } from "@/lib/i18n";
import { DEFAULT_THEME, THEME_INIT_SCRIPT } from "@/lib/theme";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "Paradgma",
  manifest: "/manifest.webmanifest",
  icons: { apple: "/icons/icon-192.png" },
  description: "Controle seu computador pelo smartphone com ajuda da IA.",
};

export const viewport: Viewport = {
  // theme-color fica com o tema escolhido (ver src/lib/theme.ts).
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="pt-BR"
      data-theme={DEFAULT_THEME}
      // Os scripts abaixo mexem nos atributos antes do React hidratar.
      suppressHydrationWarning
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
    >
      <head>
        <script dangerouslySetInnerHTML={{ __html: `${THEME_INIT_SCRIPT};${LANGUAGE_INIT_SCRIPT}` }} />
      </head>
      <body className="flex min-h-full flex-col font-sans">
        {children}
        <LanguageLoader />
      </body>
    </html>
  );
}
