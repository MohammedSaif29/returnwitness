import { Stamp } from "./Stamp";
import { Backstage } from "./Backstage";
import type { Note, ReturnCase, Step } from "./types";
import { causeWords, shown } from "./words";

interface Props {
  note: Note;
  items: ReturnCase[];
  memoryOn: boolean;
  busy: string | null;
  errors: Record<string, string>;
  fresh: Set<string>;
  steps: Step[];
  onOpen: (id: string) => void;
  onCheck: (id: string) => void;
}

/** The moment that matters: one note arrives, and old decisions are stamped again. */
export function ReopenedTray({ note, items, memoryOn, busy, errors, fresh, steps, onOpen, onCheck }: Props) {
  const done = items.filter((c) => c.state !== "reopened");
  const approved = items.every((c) => c.state === "closed");
  const cleared = done.filter((c) => c.current?.status === "genuine").length;
  const left = done.length - cleared;
  const finished = done.length === items.length;

  return (
    <section className="tray" aria-labelledby="tray-title">
      <header>
        <h1 id="tray-title" aria-live="polite">
          {!memoryOn ? "Without memory, the note changes nothing"
            : finished ? `${cleared} ${approved ? "cleared" : cleared === 1 ? "looks innocent" : "look innocent"}, ${left} still in question`
            : `This note reopened ${items.length} past ${items.length === 1 ? "decision" : "decisions"}`}
        </h1>
        <p>{note.finding?.summary}</p>
      </header>
      {memoryOn && <Backstage steps={steps} withNote />}
      <ul className="slips">
        {items.map((c) => {
          const answer = shown(c, memoryOn);
          const before = c.history.at(-2);
          const waiting = c.state === "reopened" && memoryOn;
          return (
            <li key={c.case_id} className="slip">
              {waiting && <p className="tape">Opened for inspection</p>}
              <h2>{c.case_id}</h2>
              <p>{c.customer}<br />{c.product}</p>
              <div className="stamps" aria-live="polite">
                {memoryOn && !waiting && before && <Stamp status={before.status} old />}
                <Stamp key={`${memoryOn}-${c.history.length}`} status={answer?.status ?? null} fresh={fresh.has(c.case_id)} />
              </div>
              <p className="slip-cause">
                {errors[c.case_id] ? <span role="alert">{errors[c.case_id]}</span>
                  : busy === c.case_id ? "Checking again"
                  : waiting ? "Waiting to be checked"
                  : answer && causeWords[answer.cause]}
              </p>
              {waiting && busy === null
                ? <button onClick={() => onCheck(c.case_id)}>Check again</button>
                : <button onClick={() => onOpen(c.case_id)}>Open {c.case_id}</button>}
            </li>
          );
        })}
      </ul>
    </section>
  );
}
