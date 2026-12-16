import { useCallback, useState } from "react";
import { api } from "./api";
import type { Step } from "./types";

const wait = (ms: number) => new Promise((r) => setTimeout(r, ms));
const calm = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

/**
 * Follows the backend while it works. Each step is a real one, reported by the server.
 * A quick step stays on screen long enough to read, so the result appears after its steps.
 */
export function useSteps() {
  const [steps, setSteps] = useState<Step[]>([]);

  const follow = useCallback(async <T,>(run: () => Promise<T>, keep = false): Promise<T> => {
    const first = (await api.trace(Number.MAX_SAFE_INTEGER)).next;
    if (!keep) setSteps([]);
    let finished = false;
    const job = run().then((value) => ({ value }), (error: Error) => ({ error })).finally(() => { finished = true; });

    const put = (step: Step) => setSteps((all) => [...all.filter((s) => s.id !== step.id), step]);
    for (let shown = 0; ; ) {
      const over = finished;  // read before asking, so the last steps are never missed
      const { steps: real } = await api.trace(first);
      const step = real[shown];
      if (!step) {
        if (over) break;
        await wait(200);
        continue;
      }
      put({ ...step, state: "running" });
      await wait(calm() ? 50 : 900);
      let now = step;
      while (now.state === "running") {
        await wait(250);
        now = (await api.trace(first)).steps.find((s) => s.id === step.id) ?? { ...now, state: "failed" };
      }
      put(now);
      shown += 1;
      await wait(calm() ? 0 : 250);
    }
    const result = await job;
    if ("error" in result) throw result.error;
    return result.value;
  }, []);

  return { steps, follow, clear: useCallback(() => setSteps([]), []) };
}
