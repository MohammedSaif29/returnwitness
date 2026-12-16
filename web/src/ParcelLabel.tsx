import { useState } from "react";
import { api } from "./api";
import { Backstage } from "./Backstage";
import { Barcode } from "./Barcode";
import { Journey } from "./Journey";
import { Stamp } from "./Stamp";
import type { Memory, Note, ReturnCase, Step } from "./types";
import { backedBy, factWords, causeWords, day, evidenceWords, shown, sourceWords, statusWords } from "./words";

interface Props {
  item: ReturnCase;
  memoryOn: boolean;
  live: boolean;
  busy: boolean;
  error: string | undefined;
  fresh: boolean;
  notes: Note[];
  steps: Step[];
  onCheck: () => void;
  onApprove: (approved: boolean) => void;
}

export function ParcelLabel({ item, memoryOn, live, busy, error, fresh, notes, steps, onCheck, onApprove }: Props) {
  const answer = shown(item, memoryOn);
  const decision = memoryOn ? item.current : item.without_memory;
  const replaced = memoryOn ? item.history.filter((d) => d !== item.current && d.number !== item.current?.number) : [];
  const before = replaced.at(-1);
  const overturned = memoryOn && item.outcome && item.current && item.outcome.status !== item.current.status;

  return (
    <article className="label" aria-labelledby="return-number">
      {memoryOn && item.state === "reopened" && <p className="tape">Reopened because of note {item.reopened_by}</p>}
      <header className="label-top">
        <div>
          <h1 id="return-number">{item.case_id}</h1>
          <Barcode text={item.case_id} />
        </div>
        <div className="stamps" aria-live="polite">
          {(before || overturned) && <Stamp status={overturned ? item.current!.status : before!.status} old />}
          <Stamp key={`${memoryOn}-${decision && "number" in decision ? decision.number : 0}`}
            status={answer?.status ?? null} size="big" fresh={fresh} />
        </div>
      </header>

      <section className="who">
        <p><strong>{item.customer}</strong>{item.area}, order {item.order_id}</p>
        <p><strong>{item.product}</strong>“{item.customer_reason}”</p>
      </section>

      <Journey item={item} cause={answer?.cause ?? null} />

      {memoryOn && <Backstage steps={steps} withNote={false} first={item.history.length < 2} />}

      <section className="decision" aria-busy={busy}>
        {error && <p className="problem" role="alert">{error} <button onClick={onCheck}>Check again</button></p>}
        {busy && <p className="working">{memoryOn ? "Checking this return against memory" : "Checking this return without memory"}</p>}
        {!busy && !answer && !error && memoryOn && (
          <>
            <p className="cause">This return is waiting for a decision.</p>
            <button className="main" onClick={onCheck}>Check this return</button>
          </>
        )}
        {answer && (
          <>
            <h2>Where it went wrong</h2>
            <p className="cause">{causeWords[answer.cause]}</p>
            <p className="why">{memoryOn && item.outcome ? item.outcome.how_we_know : decision?.why}</p>
            {!memoryOn && <p className="aside">Same model and same rules, but no access to earlier returns or staff notes. It has no proof, so this is only a guess.</p>}
            {overturned && <p className="aside">The first decision was {statusWords[item.current!.status].toLowerCase()}: {item.current!.why}</p>}
            {!!decision?.evidence_used.length && !overturned && (
              <p className="aside">Based on the {list(decision.evidence_used.map(evidenceWords))}.</p>
            )}
          </>
        )}
        {memoryOn && !!decision?.proof.length && (
          <div className="proof">
            <h2>What memory added</h2>
            <ul>{decision.proof.map((m) => <li key={m.text}><p>{factWords(m)}</p><p className="source">{sourceWords(m, notes)}</p></li>)}</ul>
          </div>
        )}
        {memoryOn && item.state === "review" && item.current && (
          <div className="approve">
            <p>You have the last word.</p>
            <button className="main" disabled={busy} onClick={() => onApprove(true)}>Approve {statusWords[item.current.status].toLowerCase()}</button>
            <button disabled={busy} onClick={() => onApprove(false)}>{before ? `Keep ${statusWords[before.status].toLowerCase()}` : "Reject this answer"}</button>
          </div>
        )}
        {memoryOn && !!replaced.length && (
          <div className="earlier">
            <h2>Earlier decisions</h2>
            <ul>{replaced.map((d) => (
              <li key={d.number}><strong>{statusWords[d.status]}</strong> on {day(d.at)} by {d.by === "ReturnWitness" ? d.by : `the ${d.by}`}. {d.why}</li>
            ))}</ul>
          </div>
        )}
      </section>
      {memoryOn && <Beliefs key={item.case_id} item={item} live={live} />}
    </article>
  );
}

function list(words: string[]): string {
  return words.length < 2 ? words.join("") : `${words.slice(0, -1).join(", ")} and ${words.at(-1)}`;
}

/** What Hindsight has come to believe about each place this parcel passed through. */
function Beliefs({ item, live }: { item: ReturnCase; live: boolean }) {
  const [open, setOpen] = useState<string | null>(null);
  const [found, setFound] = useState<Memory[] | null>(null);
  const [problem, setProblem] = useState("");
  const { packed, picked_up, hub } = item.journey;

  async function show(place: string) {
    setOpen(place);
    setFound(null);
    setProblem("");
    if (!live) return;
    try {
      setFound(await api.beliefs(place));
    } catch (e) {
      setProblem((e as Error).message);
    }
  }

  return (
    <section className="beliefs">
      <h2>What has it learned about</h2>
      <div className="places">
        {[packed.table, picked_up.van, hub.name].map((place) => (
          <button key={place} aria-pressed={open === place} onClick={() => show(place)}>{place}</button>
        ))}
      </div>
      {open && (
        <div aria-live="polite">
          {!live ? <p>Learned beliefs come from Hindsight. Add the keys to see them here.</p>
            : problem ? <p role="alert">{problem}</p>
            : !found ? <p>Asking Hindsight about {open}</p>
            : !found.length ? <p>No beliefs about {open} yet. They form after a few returns.</p>
            : <ul>{found.map((m) => <li key={m.text}><p>{factWords(m)}</p>{!!m.supported_by && <p className="source">Learned belief, {backedBy(m.supported_by)}</p>}</li>)}</ul>}
        </div>
      )}
    </section>
  );
}
