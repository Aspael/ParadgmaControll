import { MAX_REPEAT } from "@/lib/planMarkdown";
import { WithInfo } from "@/components/ui/Info";
import { ErrorText, FIELD, Field } from "./antUi";
import { tr } from "@/lib/i18n";

/** O que está escrito no campo; null = inválido. */
export const readRepeat = (text: string) => (/^\d{1,3}$/.test(text.trim()) && +text >= 1 && +text <= MAX_REPEAT ? +text : null);

/** Quantas vezes repetir e até que horas terminar. */
export function ScheduleFields({ repeat, endTime, disabled, onRepeat, onEndTime }: {
  repeat: string;
  endTime: string;
  disabled?: boolean;
  onRepeat: (text: string) => void;
  onEndTime: (time: string) => void;
}) {
  const bad = readRepeat(repeat) === null;
  return (
    <div className="space-y-2">
      <WithInfo
        about={tr("repetição e horário")}
        info={
          <>
            <p>{tr("O plano inteiro roda o número de vezes que você escolher, uma rodada depois da outra. Se uma tarefa falhar, ele para naquela rodada.")}</p>
            <p>{tr("No horário de terminar, o PC para a sessão, mesmo no meio de uma tarefa ou das repetições. Tocar em Continuar retoma dali.")}</p>
            <p>{tr("Vale o relógio do PC. Se a hora já passou, é a do dia seguinte. O limite de gasto soma todas as rodadas da sessão.")}</p>
          </>
        }
      >
        <div className="grid gap-3 min-[360px]:grid-cols-2">
          <Field label={tr("Repetir (vezes)")}>
            <input value={repeat} onChange={(e) => onRepeat(e.target.value)} disabled={disabled} inputMode="numeric" aria-invalid={bad} className={FIELD} />
          </Field>
          <Field label={tr("Terminar até")}>
            <input type="time" value={endTime} onChange={(e) => onEndTime(e.target.value)} disabled={disabled} className={FIELD} />
          </Field>
        </div>
      </WithInfo>
      {bad && <ErrorText>{tr("Use de 1 a {0} vezes.", MAX_REPEAT)}</ErrorText>}
    </div>
  );
}
