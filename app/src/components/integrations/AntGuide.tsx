"use client";

import type { ReactNode } from "react";
import type { AntLevel } from "@/lib/types";
import { Sheet } from "@/components/ui/Sheet";

export const LEVEL: Record<AntLevel, { label: string; about: string }> = {
  read: { label: "Só leitura", about: "lê os arquivos da pasta e não muda nada." },
  edit: { label: "Editar arquivos", about: "cria e altera arquivos da pasta. Não tem terminal nem abre programas." },
  commands: { label: "Arquivos e comandos", about: "também usa o terminal, abre programas e sites e pesquisa na web." },
  full: { label: "Acesso completo", about: "tudo isso, em qualquer pasta do PC." },
};

export function LevelInfo({ levels }: { levels: AntLevel[] }) {
  return (
    <>
      <p>Até onde os workers podem ir sem perguntar:</p>
      <ul className="space-y-1">
        {(Object.keys(LEVEL) as AntLevel[]).map((l) => (
          <li key={l}>
            <b className="text-text">{LEVEL[l].label}:</b> {LEVEL[l].about}
          </li>
        ))}
      </ul>
      <p>Com o terminal, um comando pode mexer fora da pasta e não tem botão de reverter.</p>
      {!levels.includes("full") && <p>Para liberar o acesso completo, use o painel do PC: Configuração › Integrações.</p>}
      {!levels.includes("commands") && <p>Arquivos e comandos está desligado no config.toml do PC ([ant] allow_commands).</p>}
    </>
  );
}

export function AntGuide({ open, onClose }: { open: boolean; onClose: () => void }) {
  return (
    <Sheet open={open} onClose={onClose} title="O que é o modo Ant" icon="info">
      <div className="space-y-5 text-sm leading-relaxed text-muted">
        <p>
          Você diz o que quer pronto e uma equipe de IAs faz o trabalho no seu PC, uma tarefa de cada vez. Como formigas, elas não
          conversam entre si: cada uma deixa o que descobriu num quadro, e a próxima continua dali.
        </p>
        <Part title="Como usar">
          <ol className="list-decimal space-y-1.5 pl-5">
            <li>Toque em <b className="text-text">Novo plano</b> e escreva o objetivo. Se o plano já está num arquivo, use <b className="text-text">Importar Markdown</b>, que mostra o modelo.</li>
            <li>Escolha a IA de cada worker. Com mais de um, dá para dizer quem só começa depois que outro encerrar.</li>
            <li>Toque em <b className="text-text">Pedir ao orquestrador</b> para ele montar as tarefas, ou escreva à mão.</li>
            <li>Escolha a pasta e a permissão. Se quiser, diga quantas vezes repetir, até que horas terminar e calcule o orçamento.</li>
            <li>Crie o plano, toque em <b className="text-text">Iniciar</b> e acompanhe no painel ao vivo.</li>
          </ol>
        </Part>
        <Part title="Quem é quem">
          <ul className="space-y-1.5">
            <li><b className="text-text">Orquestrador:</b> a IA que divide o objetivo em tarefas. Ele só sugere.</li>
            <li><b className="text-text">Worker:</b> a IA que executa as tarefas.</li>
            <li><b className="text-text">Quadro:</b> onde ficam os dados, padrões e conclusões que todos usam.</li>
            <li><b className="text-text">Neurix:</b> calcula quanto o plano deve custar.</li>
          </ul>
        </Part>
        <Part title="Se uma tarefa ficar bloqueada">
          <p>O motivo aparece nela. Se faltou terminal ou programa, mude a permissão do plano para Arquivos e comandos e toque em Continuar.</p>
        </Part>
      </div>
    </Sheet>
  );
}

function Part({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section>
      <h3 className="mb-1.5 text-base font-semibold text-text">{title}</h3>
      {children}
    </section>
  );
}
