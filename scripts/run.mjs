#!/usr/bin/env node
// Sobe API + app com um comando só (chamado pelo package.json da raiz).
//
//   npm run dev   desenvolvimento: API (FastAPI) + Next dev com recarregamento.
//                 O Next repassa /api/* para a API.
//   npm start     uso real: compila o app e a API serve tudo em 127.0.0.1:8000
//                 (é essa porta que o `tailscale serve` publica).
//
// Portas: API_PORT (padrão 8000) e APP_PORT (padrão 3000, só no dev).

import { spawn, spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");
const API_DIR = join(ROOT, "api");
const APP_DIR = join(ROOT, "app");
const API_PORT = process.env.API_PORT ?? "8000";
const APP_PORT = process.env.APP_PORT ?? "3000";
const WIN = process.platform === "win32";

for (const [name, value] of [["API_PORT", API_PORT], ["APP_PORT", APP_PORT]]) {
  if (!/^\d{1,5}$/.test(value) || Number(value) < 1 || Number(value) > 65535) {
    console.error(`${name} inválida: "${value}"`);
    process.exit(1);
  }
}

// Os comandos são fixos e as portas já foram validadas; com shell: true (npm é
// um .cmd no Windows) a linha é montada aqui, sem repassar argumentos ao spawn.
const line = (cmd, args) => [cmd, ...args].join(" ");

const COLORS = { api: "\x1b[36m", app: "\x1b[35m", run: "\x1b[33m" };
const log = (tag, line) => console.log(`${COLORS[tag]}[${tag}]\x1b[0m ${line}`);

function requireTool(cmd, hint) {
  const ok = spawnSync(line(cmd, ["--version"]), { shell: true, stdio: "ignore" }).status === 0;
  if (!ok) {
    log("run", `"${cmd}" não encontrado. ${hint}`);
    process.exit(1);
  }
}

function ensureAppDeps() {
  if (existsSync(join(APP_DIR, "node_modules"))) return;
  log("run", "Instalando dependências do app (npm install)...");
  const r = spawnSync("npm install", { cwd: APP_DIR, shell: true, stdio: "inherit" });
  if (r.status !== 0) process.exit(r.status ?? 1);
}

const children = [];
let stopping = false;

function start(tag, cmd, args, cwd, env = {}) {
  const child = spawn(line(cmd, args), { cwd, shell: true, env: { ...process.env, ...env } });
  for (const stream of [child.stdout, child.stderr]) {
    let buf = "";
    stream.on("data", (chunk) => {
      buf += chunk;
      const lines = buf.split(/\r?\n/);
      buf = lines.pop();
      for (const line of lines) if (line.trim()) log(tag, line);
    });
  }
  child.on("exit", (code) => {
    if (!stopping) {
      log("run", `${tag} parou (código ${code}). Encerrando o resto.`);
      stopAll(code ?? 1);
    }
  });
  children.push(child);
  return child;
}

function kill(child) {
  if (child.exitCode !== null) return;
  // shell: true cria um processo intermediário; no Windows mata a árvore inteira.
  if (WIN) spawnSync("taskkill", ["/pid", String(child.pid), "/T", "/F"], { stdio: "ignore" });
  else child.kill("SIGTERM");
}

function stopAll(code = 0) {
  if (stopping) return;
  stopping = true;
  children.forEach(kill);
  process.exit(code);
}

process.on("SIGINT", () => stopAll(0));
process.on("SIGTERM", () => stopAll(0));

const apiEnv = { PARADGMA_NETWORK__PORT: API_PORT, PYTHONUNBUFFERED: "1" };
const mode = process.argv[2];

requireTool("uv", "Instale em https://docs.astral.sh/uv/");

if (mode === "dev") {
  ensureAppDeps();
  log("run", `API em http://127.0.0.1:${API_PORT}  ·  app em http://localhost:${APP_PORT}  (Ctrl+C encerra os dois)`);
  start("api", "uv", ["run", "python", "-m", "app"], API_DIR, apiEnv);
  start("app", "npm", ["run", "dev", "--", "-p", APP_PORT], APP_DIR, {
    PARADGMA_API_URL: `http://127.0.0.1:${API_PORT}`,
    // Com a API rodando, o app começa no modo real (o modo demonstração segue em Ajustes).
    NEXT_PUBLIC_API_MODE: "live",
  });
} else if (mode === "start") {
  ensureAppDeps();
  log("run", "Compilando o app (npm run build)...");
  const build = spawnSync("npm run build", {
    cwd: APP_DIR,
    shell: true,
    stdio: "inherit",
    env: { ...process.env, NEXT_PUBLIC_API_MODE: "live" },
  });
  if (build.status !== 0) {
    log("run", "O build do app falhou.");
    process.exit(build.status ?? 1);
  }
  log("run", `Abra http://127.0.0.1:${API_PORT}  (Ctrl+C encerra)`);
  start("api", "uv", ["run", "python", "-m", "app"], API_DIR, apiEnv);
} else {
  console.log("Uso: node scripts/run.mjs dev|start");
  process.exit(1);
}
