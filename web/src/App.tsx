import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api } from "./api";
import { Backstage } from "./Backstage";
import { NotePanel } from "./NotePanel";
import { ParcelLabel } from "./ParcelLabel";
import { ReopenedTray } from "./ReopenedTray";
import type { AppState, ReturnCase } from "./types";
import { useSteps } from "./useSteps";
import { day, shown, statusWords } from "./words";

type Tab = "open" | "new" | "closed";
type View = { case: string } | { note: string };

const tabs: { id: Tab; name: string; has: (c: ReturnCase) => boolean }[] = [
  { id: "open", name: "Open", has: (c) => ["open", "reopened", "review"].includes(c.state) },
  { id: "new", name: "New", has: (c) => c.state === "new" },
  { id: "closed", name: "Closed", has: (c) => c.state === "closed" },
];

/** On a phone the list sits above the result, so go past it. */
const showResult = () =>
  innerWidth <= 820 ? document.querySelector(".desk main")?.scrollIntoView() : scrollTo({ top: 0 });

const urgency = (c: ReturnCase) =>
  c.state === "reopened" ? 0 : c.state === "review" ? 1 : c.current?.status === "suspicious" ? 2 : c.current?.status === "unclear" ? 3 : 4;

export function App({ onStory }: { onStory: () => void }) {
  const [data, setData] = useState<AppState | null>(null);
  const [view, setView] = useState<View>({ case: "R-118" });
  const [tab, setTab] = useState<Tab>("open");
  const [memoryOn, setMemoryOn] = useState(true);
  const [busyCase, setBusyCase] = useState<string | null>(null);
  const [addingNote, setAddingNote] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [noteError, setNoteError] = useState("");
  const [pageError, setPageError] = useState("");
  const [fresh, setFresh] = useState<Set<string>>(new Set());
  const [confirmReset, setConfirmReset] = useState(false);
  const [resetting, setResetting] = useState(false);
  const working = useRef(false);
  const { steps, follow, clear } = useSteps();

  const load = useCallback(async () => {
    try {
      setData(await api.state());
      setPageError("");
    } catch (e) {
      setPageError((e as Error).message);
    }
  }, []);
  useEffect(() => void load(), [load]);

  const put = (item: ReturnCase) =>
    setData((d) => d && { ...d, cases: d.cases.map((c) => (c.case_id === item.case_id ? item : c)) });

  /** Checks returns one at a time, so people can follow along and we stay inside Groq's limits. */
  const checkAll = useCallback(async (ids: string[], useMemory: boolean, inNote = false) => {
    if (working.current) return;
    working.current = true;
    for (const id of ids) {
      setBusyCase(id);
      setErrors(({ [id]: _, ...rest }) => rest);
      try {
        // Without memory there is one quick question to the model, so there are no steps to follow.
        put(useMemory ? await follow(() => api.check(id, true), ids.length > 1 || inNote) : await api.check(id, false));
        setFresh((f) => new Set(f).add(id));
      } catch (e) {
        setErrors((all) => ({ ...all, [id]: (e as Error).message }));
      }
    }
    setBusyCase(null);
    working.current = false;
  }, [follow]);

  const note = data && "note" in view ? data.notes.find((n) => n.note_id === view.note) : undefined;
  const trayItems = useMemo(() => (note && data
    ? data.cases.filter((c) => c.reopened_by === note.note_id || c.history.some((d) => d.note_id === note.note_id)) : []), [data, note]);
  const item = data && "case" in view ? data.cases.find((c) => c.case_id === view.case) : undefined;

  // Memory off: get the answer for whatever is on screen. Each answer is saved, so it is asked only once.
  useEffect(() => {
    if (memoryOn || busyCase) return;
    const missing = (item ? [item] : trayItems).filter((c) => !c.without_memory && !errors[c.case_id]).map((c) => c.case_id);
    if (missing.length) void checkAll(missing, false);
  }, [memoryOn, busyCase, item, trayItems, errors, checkAll]);

  function switchMemory(on: boolean) {
    setMemoryOn(on);
    setErrors({});
    setFresh(new Set());
  }

  async function addNote(body: { text: string; author: string; at: string }) {
    setAddingNote(true);
    showResult();
    setNoteError("");
    try {
      const result = await follow(() => api.addNote(body));
      await load();
      setFresh(new Set());
      setMemoryOn(true);
      if (result.reopened.length) {
        setTab("open");
        setView({ note: result.note.note_id });
        showResult();
        void checkAll(result.reopened, true, true);
      } else {
        setNoteError("Note saved. It does not change any past decision.");
      }
      return true;
    } catch (e) {
      setNoteError((e as Error).message);
      return false;
    } finally {
      setAddingNote(false);
    }
  }

  async function approve(id: string, approved: boolean) {
    setBusyCase(id);
    setErrors({});
    try {
      put(await api.approve(id, approved));
    } catch (e) {
      setErrors({ [id]: (e as Error).message });
    }
    setBusyCase(null);
  }

  async function reset() {
    setResetting(true);
    try {
      setData(await api.reset());
      clear();
      setErrors({});
      setNoteError("");
      setPageError("");
      setFresh(new Set());
      setMemoryOn(true);
      setTab("open");
      setView({ case: "R-118" });
    } catch (e) {
      setPageError((e as Error).message);
    }
    setResetting(false);
    setConfirmReset(false);
  }

  if (!data) {
    return <main className="loading">{pageError
      ? <p role="alert">{pageError} <button onClick={load}>Try again</button></p> : <p>Opening the returns desk</p>}</main>;
  }

  const rows = data.cases.filter(tabs.find((t) => t.id === tab)!.has)
    .sort((a, b) => urgency(a) - urgency(b) || a.case_id.localeCompare(b.case_id));
  const lastReopening = data.notes.find((n) => data.cases.some((c) => c.reopened_by === n.note_id || c.history.some((d) => d.note_id === n.note_id)));
  const locked = busyCase !== null || addingNote || resetting;

  return (
    <>
      {data.mode === "practice" && (
        <p className="practice">
          <strong>Practice mode.</strong> These answers come from simple fixed rules, not the real agent.
          Add {data.missing_keys.join(" and ")} to .env, then restart.
        </p>
      )}
      {data.recorded_at && (
        <p className="practice">
          <strong>Recorded run.</strong> You are watching the real agent's answers from {day(data.recorded_at)}, at their real speed.
          To start, press Fill in the demo note, then Add note.
        </p>
      )}
      <header className="top">
        <p className="brand">ReturnWitness</p>
        <p className="line">Where did this return go wrong?</p>
        <button onClick={onStory}>How it works</button>
        <div className="switch" role="group" aria-label="Memory">
          <span aria-hidden="true">Memory</span>
          <button aria-pressed={memoryOn} disabled={locked} onClick={() => switchMemory(true)}>On</button>
          <button aria-pressed={!memoryOn} disabled={locked} onClick={() => switchMemory(false)}>Off</button>
        </div>
        {confirmReset
          ? <div className="reset"><button className="main" disabled={locked} onClick={reset}>{resetting ? "Resetting" : "Yes, reset"}</button>
              <button disabled={resetting} onClick={() => setConfirmReset(false)}>Cancel</button></div>
          : <div className="reset"><button disabled={locked} onClick={() => setConfirmReset(true)}>Reset demo</button></div>}
      </header>
      {pageError && <p className="problem" role="alert">{pageError}</p>}

      <div className="desk">
        <nav className="list" aria-label="Returns">
          <div className="tabs">
            {tabs.map((t) => (
              <button key={t.id} aria-pressed={tab === t.id} onClick={() => setTab(t.id)}>
                {t.name} <span>{data.cases.filter(t.has).length}</span>
              </button>
            ))}
          </div>
          {lastReopening && "case" in view && (
            <button className="back" onClick={() => setView({ note: lastReopening.note_id })}>Show the reopened returns</button>
          )}
          <ul>
            {rows.map((c) => {
              const answer = shown(c, true);
              return (
                <li key={c.case_id}>
                  <button className="row" aria-current={"case" in view && view.case === c.case_id} onClick={() => setView({ case: c.case_id })}>
                    <span className="row-id">{c.case_id}</span>
                    <span className={`row-status ink-${answer?.status ?? "none"}`}>
                      {c.state === "reopened" ? "Reopened" : answer ? statusWords[answer.status] : "To check"}
                    </span>
                    <span className="row-what">{c.customer}, {c.product}</span>
                    {c.state === "review" && <span className="row-wait">Waiting for your approval</span>}
                  </button>
                </li>
              );
            })}
            {!rows.length && <li className="empty">Nothing here right now.</li>}
          </ul>
        </nav>

        <main>
          {addingNote && (
            <section className="tray">
              <header><h1>A new note arrived</h1><p>Checking whether it changes anything we already decided.</p></header>
              <Backstage steps={steps} withNote />
            </section>
          )}
          {!addingNote && note && <ReopenedTray note={note} items={trayItems} memoryOn={memoryOn} busy={busyCase} errors={errors} fresh={fresh}
            onOpen={(id) => { setView({ case: id }); showResult(); }} onCheck={(id) => void checkAll([id], true, true)} steps={steps} />}
          {!addingNote && item && <ParcelLabel item={item} memoryOn={memoryOn} live={data.mode === "live"} busy={busyCase === item.case_id}
            error={errors[item.case_id]} fresh={fresh.has(item.case_id)} notes={data.notes}
            steps={steps.filter((s) => s.case_id === item.case_id)} onCheck={() => void checkAll([item.case_id], memoryOn)} onApprove={(ok) => void approve(item.case_id, ok)} />}
        </main>

        <NotePanel notes={data.notes} demoNote={data.demo_note} busy={addingNote} error={noteError} onAdd={addNote} />
      </div>
    </>
  );
}
