import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Só para `next dev`: libera o acesso pelo celular via IP da rede local
  // (192.168.x.x) e via Tailscale (100.x.x.x / nome *.ts.net). Sem isso o
  // Next 16 bloqueia os recursos internos de desenvolvimento (HMR) e a página
  // não funciona fora do localhost. Não afeta o build de produção.
  allowedDevOrigins: ["192.168.*.*", "10.*.*.*", "100.*.*.*", "**.ts.net"],
  cacheComponents: true,
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
