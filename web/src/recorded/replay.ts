/**
 * Used only by the website on GitHub, which has no server and no keys.
 * It replays one real run of the agent, saved by tools/record_demo.py, at the speed it really happened.
 * The answers, the proof and the times all come from that recording. Nothing here decides anything.
 */
import type { AppState, Decision, Finding, Memory, Note, ReturnCase, Step, Verdict } from "../types";

interface Run {
  recorded_at: string;
  start: AppState;
  beliefs: Record<string, Memory[]>;
  note: { result: { note: Note; finding: Finding; reopened: string[] }; steps: Step[]; state: AppState };
  checks: Record<string, { view: ReturnCase; steps: Step[] }>;
  without_memory: Record<string, { verdict: Verdict; ms: number }>;
}

const wait = (ms: number) => new Promise((r) => setTimeout(r, ms));
const copy = <T,>(value: T): T => structuredClone(value);

let loading: Promise<Run> | undefined;
const files = import.meta.glob<{ default: Run }>("./run.json"); // allowed to be missing, so a fresh copy still builds
const run = () => (loading ??= (async () => {
  const load = files["./run.json"];
  if (!load) throw new Error("There is no recorded run yet. Make one with: python tools/record_demo.py");
  const saved = (await load()).default;
  saved.start.recorded_at = saved.note.state.recorded_at = saved.recorded_at;
  return saved;
})());

let state: AppState | undefined;
let playing: { step: Step; from: number; to: number }[] = [];
let nextStep = 1;

const now = async () => (state ??= copy((await run()).start));
const find = async (id: string) => {
  const item = (await now()).cases.find((c) => c.case_id === id);
  if (!item) throw new Error(`There is no return called ${id}.`);
  return item;
};
const put = (item: ReturnCase) => {
  state!.cases = state!.cases.map((c) => (c.case_id === item.case_id ? item : c));
  return copy(item);
};

/** Lets the recorded steps run again, each for as long as it really took. */
async function play(steps: Step[]) {
  let at = performance.now();
  for (const step of steps) {
    playing.push({ step: { ...step, id: nextStep++ }, from: at, to: at + step.ms });
    at += step.ms;
  }
  await wait(at - performance.now());
}

const notRecorded = "This return is not part of the recorded run. To check it, run the app on your computer. The steps are on GitHub.";

export const replay = {
  state: async () => copy(await now()),

  async check(id: string, useMemory: boolean) {
    const saved = await run();
    const item = await find(id);
    if (!useMemory) {
      const answer = saved.without_memory[id];
      if (!answer) throw new Error(notRecorded);
      await wait(answer.ms);
      return put({ ...(await find(id)), without_memory: copy(answer.verdict) });
    }
    if (item.state !== "reopened" && item.state !== "new") return copy(item);
    const check = saved.checks[id];
    if (!check) throw new Error(notRecorded);
    await play(check.steps);
    return put({ ...copy(check.view), without_memory: (await find(id)).without_memory });
  },

  /** A person's answer needs no AI, so this follows the same rules as approve() in backend/service.py. */
  async approve(id: string, approved: boolean) {
    const item = await find(id);
    const current = item.current!;
    const earlier = item.history.filter((d) => d.review === "approved").at(-1);
    const final = approved || !earlier ? current : earlier;
    const history: Decision[] = item.history.map((d) =>
      d.number === current.number ? { ...d, review: approved ? "approved" : "rejected" } : d);
    return put({
      ...item, history, state: "closed", current: history.find((d) => d.number === final.number)!,
      outcome: {
        at: current.at, status: final.status, cause: final.cause,
        how_we_know: approved ? `A person checked and approved the new decision. ${current.why}`
          : `A person checked the new decision and kept the earlier one. ${final.why}`,
      },
    });
  },

  async addNote(note: { text: string; author: string; at: string }) {
    const saved = await run();
    const before = await now();
    if (note.text.trim() !== before.demo_note.text.trim())
      throw new Error("This website replays one recorded run, so it only knows the demo note. Clear the text, then press “Fill in the demo note”.");
    if (before.notes.length > saved.start.notes.length)
      throw new Error("The demo note is already added. To see it again, press “Reset demo”.");
    await play(saved.note.steps);
    const answers = new Map((await now()).cases.map((c) => [c.case_id, c.without_memory]));
    state = copy(saved.note.state);
    state.cases = state.cases.map((c) => ({ ...c, without_memory: answers.get(c.case_id) ?? null }));
    return copy(saved.note.result);
  },

  async beliefs(place: string) {
    return copy((await run()).beliefs[place] ?? []);
  },

  async trace(since: number) {
    const at = performance.now();
    const steps = playing.filter((p) => p.step.id >= since && p.from <= at)
      .map((p): Step => (p.to <= at ? p.step : { ...p.step, state: "running", detail: "", ms: 0 }));
    return { next: nextStep, steps };
  },

  async reset() {
    state = copy((await run()).start);
    playing = [];
    return copy(state);
  },
};
