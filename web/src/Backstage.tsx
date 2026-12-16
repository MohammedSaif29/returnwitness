import type { Step } from "./types";

const names: Record<string, string> = {
  read: "Read the note", find: "Find the decisions", recall: "Remember", judge: "Judge again",
};

const title = (name: string, caseId: string | null, first: boolean) =>
  name === "save" ? (caseId ? "Save the answer" : "Save the note") : name === "judge" && first ? "Judge" : names[name];

/** A live view of the backend. The parcel moves from stop to stop as each real step finishes. */
export function Backstage({ steps, withNote, first = false }: { steps: Step[]; withNote: boolean; first?: boolean }) {
  if (!steps.length) return null;
  const caseId = steps.findLast((s) => s.case_id)?.case_id ?? null;
  const plan = [
    ...(withNote ? [["read", null], ["save", null], ["find", null]] as const : []),
    ...([["recall", caseId], ["judge", caseId], ["save", caseId]] as const),
  ];
  const stops = plan.map(([name, id], i) => ({
    key: `${i}-${name}`, name: title(name, withNote && i < 3 ? null : "case", first),
    step: steps.findLast((s) => s.name === name && (withNote && i < 3 ? s.case_id === null : s.case_id !== null && s.case_id === id)),
  }));
  const active = Math.max(0, stops.findLastIndex((s) => s.step));
  const running = steps.some((s) => s.state === "running");

  return (
    <section className="backstage" aria-labelledby="backstage-title">
      <h2 id="backstage-title">{running ? "Working behind the screen" : "What happened behind the screen"}{caseId && <span> {caseId}</span>}</h2>
      <ol style={{ "--stops": stops.length, "--at": active } as React.CSSProperties}>
        {stops.map(({ key, name, step }) => (
          <li key={key} className={step ? `is-${step.state}` : ""}>
            <i />
            <h3>{name}</h3>
            <p className="by">{step?.who ?? " "}</p>
            <p>{step?.state === "running" ? "Working" : step?.state === "failed" ? "This step failed" : step?.detail}</p>
          </li>
        ))}
        <li className={`mover ${running ? "moving" : ""}`} aria-hidden="true" />
      </ol>
      {!running && (
        <details>
          <summary>See all {steps.length} steps with their times</summary>
          <ol className="log">{steps.map((s) => (
            <li key={s.id}><span>{s.case_id ?? "Note"}</span><span>{title(s.name, s.case_id, first)}</span><span>{s.who}</span>
              <span>{s.detail || s.state}</span><span>{s.ms < 1 ? "under 1 ms" : s.ms < 1000 ? `${s.ms} ms` : `${(s.ms / 1000).toFixed(1)} s`}</span></li>
          ))}</ol>
        </details>
      )}
    </section>
  );
}
