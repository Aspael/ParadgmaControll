import { readFile } from "node:fs/promises";
import path from "node:path";
import { parseChangelog } from "@/lib/changelog";

// Gerado no build a partir do CHANGELOG.en.md da raiz (vira out/changelog.en.json).
export const dynamic = "force-static";

export async function GET() {
  const text = await readFile(path.join(process.cwd(), "..", "CHANGELOG.en.md"), "utf8");
  return Response.json(parseChangelog(text));
}
