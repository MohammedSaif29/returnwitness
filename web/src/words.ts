import type { Cause, Memory, Note, ReturnCase, Status, Verdict } from "./types";

export const causeWords: Record<Cause, string> = {
  none: "Nothing went wrong",
  customer: "It points to the customer",
  courier: "The courier, between pickup and the hub",
  warehouse: "Our warehouse packed it wrongly",
  scale_error: "A weighing scale, not the customer",
  unknown: "Not known yet",
};

export const statusWords: Record<Status, string> = { genuine: "Genuine", suspicious: "Suspicious", unclear: "Unclear" };

export function day(iso: string | null): string {
  if (!iso) return "No date";
  return new Date(iso).toLocaleDateString("en-IN", { day: "numeric", month: "short", timeZone: "Asia/Kolkata" });
}

export function evidenceWords(key: string): string {
  const [kind, place] = key.split(":");
  if (kind === "hub_weight") return `weight at ${place}`;
  if (kind === "packed_weight") return `packed weight at ${place}`;
  return { seal: "seal number", serial: "serial number", inspection: "warehouse check" }[kind] ?? kind;
}

/** Hindsight adds "| When: ... | Where: ..." to a fact. The label shows the fact itself. */
export function factWords(memory: Memory): string {
  return memory.text.split(" | ")[0];
}

export function backedBy(count: number): string {
  return `backed by ${count} ${count === 1 ? "fact" : "facts"}`;
}

/** Where a remembered fact came from, in words a clerk would use. */
export function sourceWords(memory: Memory, notes: Note[]): string {
  const id = memory.doc_id ?? "";
  if (memory.kind === "belief")
    return `Learned belief${memory.supported_by ? `, ${backedBy(memory.supported_by)}` : ""}`;
  const note = notes.find((n) => n.note_id === id);
  if (note) return `Staff note from ${note.author}, ${day(note.at)}`;
  const match = id.match(/^([RU]-\d+)-(decision|outcome)/);
  if (match) {
    const kind = match[2] === "outcome" ? "Final result" : id.endsWith("-approved") ? "Approved decision" : "Earlier decision";
    return `${kind}, return ${match[1]}, ${day(memory.date)}`;
  }
  return day(memory.date);
}

/** The answer to show. A closed return shows its final answer. */
export function shown(c: ReturnCase, memoryOn: boolean): Pick<Verdict, "status" | "cause"> | null {
  if (!memoryOn) return c.without_memory;
  return c.outcome ?? c.current;
}
