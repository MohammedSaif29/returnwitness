export type Status = "genuine" | "suspicious" | "unclear";
export type Cause = "none" | "customer" | "courier" | "warehouse" | "scale_error" | "unknown";

export interface Memory {
  text: string;
  date: string | null;
  doc_id: string | null;
  kind: "fact" | "belief";
  supported_by: number | null;
}

export interface Verdict {
  status: Status;
  cause: Cause;
  why: string;
  evidence_used: string[];
  proof: Memory[];
  model: string;
}

export interface Decision extends Verdict {
  number: number;
  at: string;
  by: string;
  note_id: string | null;
  review: "waiting" | "approved" | "rejected";
}

export interface ReturnCase {
  case_id: string;
  order_id: string;
  customer: string;
  area: string;
  product: string;
  standard_weight_g: number;
  customer_reason: string;
  journey: {
    packed: { at: string; table: string; weight_g: number };
    delivered: { at: string };
    picked_up: { at: string; van: string; seal_no: string | null; note: string };
    hub: { at: string; name: string; weight_g: number | null; seal_no: string };
    warehouse: { at: string | null; serial_shipped: string; serial_received: string | null; inspection_note: string };
  };
  state: "new" | "open" | "reopened" | "review" | "closed";
  current: Decision | null;
  history: Decision[];
  outcome: { at: string; status: Status; cause: Cause; how_we_know: string } | null;
  reopened_by: string | null;
  without_memory: Verdict | null;
}

export interface Finding {
  affects_past_decisions: boolean;
  place: string | null;
  summary: string;
}

export interface Note {
  note_id: string;
  at: string;
  author: string;
  text: string;
  finding?: Finding | null;
}

/** One thing the backend did, reported while it happens. */
export interface Step {
  id: number;
  name: "read" | "save" | "find" | "recall" | "judge";
  who: string;
  case_id: string | null;
  state: "running" | "done" | "failed";
  detail: string;
  ms: number;
}

export interface AppState {
  mode: "live" | "practice";
  /** Only on the GitHub website: when the run it replays was recorded. */
  recorded_at?: string;
  missing_keys: string[];
  model: string;
  cases: ReturnCase[];
  notes: Note[];
  demo_note: Note;
  places: string[];
}
