import { tr, type Language } from "./i18n";
// Novidades de cada versão. A fonte é o CHANGELOG.md (e o CHANGELOG.en.md) da raiz do projeto.

export type ReleaseNotes = {
  version: string;
  date: string; // AAAA-MM-DD
  groups: { title: string | null; items: { title: string | null; text: string }[] }[];
};

/** Lê só o formato usado no CHANGELOG.md: "## versão (data)", "### grupo" e "- **título:** texto". */
export function parseChangelog(markdown: string): ReleaseNotes[] {
  const releases: ReleaseNotes[] = [];
  for (const line of markdown.split(/\r?\n/)) {
    const version = /^## (\S+) \((\d{4}-\d{2}-\d{2})\)$/.exec(line);
    if (version) {
      releases.push({ version: version[1], date: version[2], groups: [] });
      continue;
    }
    const current = releases.at(-1);
    if (!current) continue;
    if (line.startsWith("### ")) {
      current.groups.push({ title: line.slice(4), items: [] });
    } else if (line.startsWith("- ")) {
      if (current.groups.length === 0) current.groups.push({ title: null, items: [] });
      const item = /^- (?:\*\*(.+?):\*\* )?(.+)$/.exec(line);
      if (item) current.groups.at(-1)!.items.push({ title: item[1] ?? null, text: item[2].replace(/\*\*|`/g, "") });
    }
  }
  return releases;
}

/** Em espanhol vale a lista em inglês: não há um CHANGELOG em espanhol. */
export async function getChangelog(language: Language): Promise<ReleaseNotes[]> {
  const response = await fetch(language === "pt" ? "/changelog.json" : "/changelog.en.json");
  if (!response.ok) throw new Error(tr("Não foi possível carregar as novidades."));
  return response.json();
}
