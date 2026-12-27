"use client";

import { useEffect, useState, type FormEvent } from "react";
import { getAccess } from "@/lib/api";
import { addMcp, getLessons, getMcps, removeMcp, switchMcp } from "@/lib/mcps";
import type { AccessStatus, McpList, McpServer } from "@/lib/types";
import { AccessForm } from "@/components/tools/AccessSheet";
import { Icon, type IconName } from "@/components/ui/Icon";
import { WithInfo } from "@/components/ui/Info";
import { ConfirmSheet, Sheet } from "@/components/ui/Sheet";
import { Switch } from "@/components/ui/Switch";
import { Badge, Button, Skeleton, Spinner, cn } from "@/components/ui/primitives";
import { ErrorText, FIELD, Field, reason } from "./antUi";

const ICONS: Record<string, IconName> = { memoria: "doc", web: "globe", tailscale: "phone", playwright: "monitor" };

/** Aba MCP: o que cada um faz, ligar e desligar, e acrescentar outros. */
export function McpTab() {
  const [access, setAccess] = useState<AccessStatus | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    getAccess()
      .then((a) => alive && setAccess(a))
      .catch((e) => alive && setError(reason(e)));
    return () => {
      alive = false;
    };
  }, []);

  if (error) return <ErrorText>{error}</ErrorText>;
  if (!access) return <Skeleton className="h-40" />;
  if (access.grantedUntil === null) return <AccessForm status={access} onGranted={setAccess} />;
  return <McpServers />;
}

function McpServers() {
  const [list, setList] = useState<McpList | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [adding, setAdding] = useState(false);
  const [removing, setRemoving] = useState<McpServer | null>(null);
  const [lessons, setLessons] = useState(false);
  const [version, setVersion] = useState(0);
  const checking = list?.servers.some((s) => s.state === "checking") ?? false;

  useEffect(() => {
    let alive = true;
    const load = () =>
      getMcps()
        .then((found) => alive && setList(found))
        .catch((e) => alive && setError(reason(e)));
    void load();
    const timer = checking ? setInterval(load, 1500) : undefined;
    return () => {
      alive = false;
      clearInterval(timer);
    };
  }, [version, checking]);

  async function run(id: string, action: () => Promise<McpServer | void>) {
    if (busy) return;
    setBusy(id);
    setError(null);
    try {
      const changed = await action();
      if (changed) setList((all) => all && { ...all, servers: all.servers.map((s) => (s.id === changed.id ? changed : s)) });
    } catch (e) {
      setError(reason(e));
    } finally {
      setBusy(null);
      setRemoving(null);
      setVersion((v) => v + 1);
    }
  }

  if (!list) return error ? <ErrorText>{error}</ErrorText> : <Skeleton className="h-60" />;

  return (
    <div className="space-y-4">
      <WithInfo
        about="MCP"
        info={
          <>
            <p>MCP é um jeito padrão de dar ferramentas a uma IA. Os que estão ligados aqui valem para os agentes do modo Ant.</p>
            <p>Os marcados com “pede comandos” só funcionam em planos com a permissão Arquivos e comandos ou Acesso completo.</p>
            <p>Em cada worker do plano dá para escolher quais ele usa.</p>
          </>
        }
      >
        <p className="text-sm text-muted">Ferramentas a mais para os agentes do modo Ant.</p>
      </WithInfo>

      {error && <ErrorText>{error}</ErrorText>}

      <ul className="divide-y divide-border">
        {list.servers.map((s) => (
          <li key={s.id} className="space-y-2 py-3">
            <div className="flex items-start gap-3">
              <Icon name={ICONS[s.id] ?? "tools"} className="mt-0.5 size-5 shrink-0 text-accent" />
              <div className="min-w-0 flex-1 space-y-1">
                <p className="flex flex-wrap items-center gap-2 text-base font-semibold break-words">
                  {s.name}
                  {s.commands && <Badge>pede comandos</Badge>}
                </p>
                <p className="text-sm leading-relaxed break-words text-muted">{s.about || "Sem descrição."}</p>
              </div>
              {s.state === "checking" || busy === s.id ? (
                <span className="grid h-7 w-12 shrink-0 place-items-center" role="status" aria-label={`Testando ${s.name}`}>
                  <Spinner className="size-5" />
                </span>
              ) : s.missing && s.state === "off" ? (
                <Badge className="shrink-0 text-muted">indisponível</Badge>
              ) : (
                <Switch
                  checked={s.state === "on"}
                  label={`Usar ${s.name}`}
                  onChange={(on) => run(s.id, () => switchMcp(s.id, on))}
                />
              )}
            </div>
            <div className="space-y-2 pl-8">
              {s.state === "checking" && <p className="text-xs text-muted">Abrindo e testando. Na primeira vez pode baixar o programa.</p>}
              {s.missing && <p className="text-xs text-warning">{s.missing}</p>}
              {s.error && s.state === "off" && <ErrorText>{s.error}</ErrorText>}
              <details>
                <summary className="min-h-8 cursor-pointer py-1.5 text-sm font-semibold text-accent">
                  {s.tools.length ? `Ferramentas (${s.tools.length})` : "Detalhes"}
                </summary>
                <div className="space-y-2 pt-1 text-xs leading-relaxed text-muted">
                  {!s.tools.length && <p>As ferramentas aparecem depois de ligar.</p>}
                  <ul className="space-y-1.5">
                    {s.tools.map((t) => (
                      <li key={t.name} className="break-words">
                        <span className="font-mono text-text">{t.name}</span>
                        {t.description && ` · ${t.description}`}
                      </li>
                    ))}
                  </ul>
                  {s.run && <p className="font-mono break-all">{s.run}</p>}
                  {s.env.length > 0 && <p className="break-all">Variáveis do Windows: {s.env.join(", ")}</p>}
                </div>
              </details>
              {s.id === "memoria" && (
                <Button variant="outline" icon="eye" className="min-h-9" onClick={() => setLessons(true)}>
                  Ver lessons.md
                </Button>
              )}
              {s.kind === "custom" && (
                <Button variant="outline" icon="x" className="min-h-9 text-critical" disabled={busy !== null} onClick={() => setRemoving(s)}>
                  Apagar
                </Button>
              )}
            </div>
          </li>
        ))}
      </ul>

      {list.canAdd ? (
        <Button icon="plus" className="w-full" onClick={() => setAdding(true)}>
          Adicionar MCP
        </Button>
      ) : (
        <p className="text-xs leading-relaxed text-muted">
          Para adicionar outros, ligue <span className="font-mono text-text">allow_commands</span> em{" "}
          <span className="font-mono text-text">[ant]</span> no config.toml do PC.
        </p>
      )}

      <section className="space-y-2 rounded-2xl border border-border p-3 text-sm">
        <h3 className="font-semibold">O Paradgma já usa sozinho</h3>
        <p className="flex gap-2 text-muted">
          <Icon name="board" className="mt-0.5 size-4 shrink-0 text-accent" />
          <span><b className="text-text">Quadro:</b> onde os agentes do plano leem e publicam o trabalho.</span>
        </p>
        <p className="flex gap-2 text-muted">
          <Icon name="coin" className="mt-0.5 size-4 shrink-0 text-accent" />
          <span>
            <b className="text-text">Neurix:</b> calcula o custo das IAs.
            {!list.neurix.available && ` ${list.neurix.reason ?? "Não está disponível."}`}
          </span>
        </p>
      </section>

      <Sheet open={adding} onClose={() => setAdding(false)} title="Adicionar MCP" icon="plus">
        {adding && (
          <AddForm
            onAdded={() => {
              setAdding(false);
              setVersion((v) => v + 1);
            }}
          />
        )}
      </Sheet>

      <Sheet open={lessons} onClose={() => setLessons(false)} title="lessons.md" icon="doc">
        {lessons && <Lessons />}
      </Sheet>

      <ConfirmSheet
        open={removing !== null}
        title={`Apagar ${removing?.name ?? ""}?`}
        message="Ele sai da lista e os agentes deixam de usar. O programa em si não é desinstalado do PC."
        confirmLabel="Sim, apagar"
        danger
        busy={busy !== null}
        onCancel={() => setRemoving(null)}
        onConfirm={() => removing && void run(removing.id, () => removeMcp(removing.id))}
      />
    </div>
  );
}

function Lessons() {
  const [found, setFound] = useState<{ file: string; text: string } | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    getLessons()
      .then((l) => alive && setFound(l))
      .catch((e) => alive && setError(reason(e)));
    return () => {
      alive = false;
    };
  }, []);

  if (error) return <ErrorText>{error}</ErrorText>;
  if (!found) return <Skeleton className="h-40" />;
  return (
    <div className="space-y-3">
      <p className="text-sm text-muted">
        Fica em <span className="font-mono break-all text-text">{found.file}</span>, no PC. Pode editar com qualquer editor de texto.
      </p>
      {found.text.trim() ? (
        <pre className="max-h-[60vh] overflow-auto rounded-xl bg-surface-2 p-3 text-xs leading-relaxed break-words whitespace-pre-wrap">{found.text}</pre>
      ) : (
        <p className="rounded-xl bg-surface-2 p-3 text-sm text-muted">Ainda vazio. Os agentes criam o arquivo quando registram a primeira decisão ou lição.</p>
      )}
    </div>
  );
}

function AddForm({ onAdded }: { onAdded: () => void }) {
  const [name, setName] = useState("");
  const [about, setAbout] = useState("");
  const [kind, setKind] = useState<"command" | "url">("command");
  const [run, setRun] = useState("");
  const [env, setEnv] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const names = env.split(/[\s,]+/).filter(Boolean);
  const badEnv = names.some((n) => !/^[A-Za-z_][A-Za-z0-9_]{0,79}$/.test(n)) || names.length > (kind === "url" ? 1 : 10);

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      await addMcp({ name: name.trim(), about: about.trim(), command: kind === "command" ? run.trim() : "", url: kind === "url" ? run.trim() : "", env: names });
      onAdded();
    } catch (err) {
      setError(reason(err));
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-4">
      <Field label="Nome">
        <input value={name} onChange={(e) => setName(e.target.value)} maxLength={40} placeholder="Context7" className={FIELD} />
      </Field>
      <Field label="Para que serve" hint="Os agentes leem isto para saber quando usar.">
        <input value={about} onChange={(e) => setAbout(e.target.value)} maxLength={300} placeholder="Documentação atual de bibliotecas" className={FIELD} />
      </Field>
      <div className="grid grid-cols-2 gap-2" role="group" aria-label="Tipo de MCP">
        {([["command", "Programa no PC"], ["url", "Endereço"]] as const).map(([id, label]) => (
          <button
            key={id}
            type="button"
            aria-pressed={kind === id}
            onClick={() => {
              setKind(id);
              setRun("");
            }}
            className={cn("min-h-11 rounded-xl border px-2 text-sm font-semibold", kind === id ? "border-accent bg-accent/10 text-accent" : "border-border text-muted")}
          >
            {label}
          </button>
        ))}
      </div>
      <Field label={kind === "command" ? "Comando" : "Endereço"} hint={kind === "command" ? "O mesmo que o site do MCP manda usar. Caminho com espaço vai entre aspas." : "Precisa ser https, ou http no próprio PC."}>
        <input
          value={run}
          onChange={(e) => setRun(e.target.value)}
          maxLength={kind === "command" ? 1000 : 500}
          inputMode={kind === "url" ? "url" : undefined}
          autoCapitalize="none"
          autoCorrect="off"
          spellCheck={false}
          placeholder={kind === "command" ? "npx -y @upstash/context7-mcp" : "https://exemplo.com/mcp"}
          className={cn(FIELD, "font-mono")}
        />
      </Field>
      <WithInfo
        about="chave do MCP"
        info={
          <>
            <p>Alguns MCPs pedem uma chave. Crie uma variável de ambiente no Windows com ela, reabra o Paradgma e escreva aqui só o nome da variável.</p>
            <p>A chave nunca passa pelo celular nem fica guardada no Paradgma.</p>
          </>
        }
      >
        <Field label={kind === "command" ? "Variáveis com chaves (opcional)" : "Variável com o token (opcional)"}>
          <input value={env} onChange={(e) => setEnv(e.target.value)} autoCapitalize="none" autoCorrect="off" spellCheck={false} placeholder="MINHA_CHAVE" aria-invalid={badEnv} className={cn(FIELD, "font-mono")} />
        </Field>
      </WithInfo>
      {badEnv && <ErrorText>{kind === "url" ? "Escreva só o nome de uma variável, sem a chave." : "Escreva só os nomes das variáveis, sem as chaves."}</ErrorText>}
      <p className="flex gap-2 rounded-xl bg-surface-2 p-3 text-xs leading-relaxed text-muted">
        <Icon name="shield" className="mt-0.5 size-3.5 shrink-0 text-accent" />
        {kind === "command"
          ? "O programa roda no seu PC com os seus acessos. Só adicione MCPs de quem você confia."
          : "Os agentes vão enviar dados do plano para esse endereço. Só adicione os de quem você confia."}
      </p>
      {error && <ErrorText>{error}</ErrorText>}
      <Button type="submit" className="w-full" disabled={busy || badEnv || !name.trim() || !run.trim()}>
        {busy ? <Spinner /> : "Adicionar e testar"}
      </Button>
    </form>
  );
}
