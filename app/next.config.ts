import type { NextConfig } from "next";
import { PHASE_DEVELOPMENT_SERVER } from "next/constants";

// Endereço da API local em desenvolvimento (o script `npm run dev` da raiz ajusta).
const API_URL = process.env.PARADGMA_API_URL ?? "http://127.0.0.1:8000";

export default function config(phase: string): NextConfig {
  const isDev = phase === PHASE_DEVELOPMENT_SERVER;

  const base: NextConfig = {
    // O app é todo do lado do cliente e é servido pela própria API (mesma origem).
    // cacheComponents / partialPrefetching não funcionam com `output: "export"`,
    // por isso ficam desligados em todas as fases (dev igual à produção).
    turbopack: {
      rules: {
        "*.css": {
          loaders: ["@tailwindcss/turbopack"],
          as: "*.css",
        },
      },
    },
  };

  if (isDev) {
    return {
      ...base,
      // Libera o acesso pelo celular via IP da rede local (192.168.x.x) e via
      // Tailscale (100.x.x.x / *.ts.net). Sem isso o Next bloqueia o HMR.
      allowedDevOrigins: ["192.168.*.*", "10.*.*.*", "100.*.*.*", "**.ts.net"],
      // Em desenvolvimento, /api/* vai para a API FastAPI: o app chama a mesma
      // origem, como em produção.
      async rewrites() {
        return [{ source: "/api/:path*", destination: `${API_URL}/api/:path*` }];
      },
    };
  }

  return {
    ...base,
    // Produção: HTML/JS estáticos em `out/`, servidos pela API em 127.0.0.1:8000.
    output: "export",
    // /history -> out/history/index.html (servido direto pelo StaticFiles da API).
    trailingSlash: true,
    images: { unoptimized: true },
  };
}
