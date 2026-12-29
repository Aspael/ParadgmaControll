"use client";

import type { ReactNode } from "react";
import type { AntLevel } from "@/lib/types";
import { Sheet } from "@/components/ui/Sheet";
import { tr } from "@/lib/i18n";

export const LEVEL: Record<AntLevel, { label: string; about: string }> = {
  read: { get label() { return tr("Só leitura"); }, get about() { return tr("lê os arquivos da pasta e não muda nada."); } },
  edit: { get label() { return tr("Editar arquivos"); }, get about() { return tr("cria e altera arquivos da pasta. Não tem terminal nem abre programas."); } },
  commands: { get label() { return tr("Arquivos e comandos"); }, get about() { return tr("também usa o terminal, abre programas e sites e pesquisa na web."); } },
  full: { get label() { return tr("Acesso completo"); }, get about() { return tr("tudo isso, em qualquer pasta do PC."); } },
};

export function LevelInfo({ levels }: { levels: AntLevel[] }) {
  return (
    <>
      <p>{tr("Até onde os workers podem ir sem perguntar:")}</p>
      <ul className="space-y-1">
        {(Object.keys(LEVEL) as AntLevel[]).map((l) => (
          <li key={l}>
            <b className="text-text">{LEVEL[l].label}:</b> {LEVEL[l].about}
          </li>
        ))}
      </ul>
      <p>{tr("Com o terminal, um comando pode mexer fora da pasta e não tem botão de reverter.")}</p>
      {!levels.includes("full") && <p>{tr("Para liberar o acesso completo, use o painel do PC: Configuração › Integrações.")}</p>}
      {!levels.includes("commands") && <p>{tr("Arquivos e comandos está desligado no config.toml do PC ([ant] allow_commands).")}</p>}
    </>
  );
}

export function AntGuide({ open, onClose }: { open: boolean; onClose: () => void }) {
  return (
    <Sheet open={open} onClose={onClose} title={tr("O que é o modo Ant")} icon="info">
      <div className="space-y-5 text-sm leading-relaxed text-muted">
        <p>
          {tr("Você diz o que quer pronto e uma equipe de IAs faz o trabalho no seu PC, uma tarefa de cada vez. Como formigas, elas não conversam entre si: cada uma deixa o que descobriu num quadro, e a próxima continua dali.")}
        </p>
        <Part title={tr("Como usar")}>
          <ol className="list-decimal space-y-1.5 pl-5">
            <li>{tr("Toque em ")}<b className="text-text">{tr("Novo plano")}</b>{tr(" e escreva o objetivo. Se o plano já está num arquivo, use ")}<b className="text-text">{tr("Importar Markdown")}</b>{tr(", que mostra o modelo.")}</li>
            <li>{tr("Escolha a IA de cada worker. Com mais de um, dá para dizer quem só começa depois que outro encerrar.")}</li>
            <li>{tr("Toque em ")}<b className="text-text">{tr("Pedir ao orquestrador")}</b>{tr(" para ele montar as tarefas, ou escreva à mão.")}</li>
            <li>{tr("Escolha a pasta e a permissão. Se quiser, diga quantas vezes repetir, até que horas terminar e calcule o orçamento.")}</li>
            <li>{tr("Crie o plano, toque em ")}<b className="text-text">{tr("Iniciar")}</b>{tr(" e acompanhe no painel ao vivo.")}</li>
          </ol>
        </Part>
        <Part title={tr("Quem é quem")}>
          <ul className="space-y-1.5">
            <li><b className="text-text">{tr("Orquestrador:")}</b>{tr(" a IA que divide o objetivo em tarefas. Ele só sugere.")}</li>
            <li><b className="text-text">Worker:</b>{tr(" a IA que executa as tarefas.")}</li>
            <li><b className="text-text">{tr("Quadro:")}</b>{tr(" onde ficam os dados, padrões e conclusões que todos usam.")}</li>
            <li><b className="text-text">Neurix:</b>{tr(" calcula quanto o plano deve custar.")}</li>
          </ul>
        </Part>
        <Part title={tr("Se uma tarefa ficar bloqueada")}>
          <p>{tr("O motivo aparece nela. Se faltou terminal ou programa, mude a permissão do plano para Arquivos e comandos e toque em Continuar.")}</p>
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
