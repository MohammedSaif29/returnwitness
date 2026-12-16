import type { Status } from "./types";
import { statusWords } from "./words";

interface Props {
  status: Status | null;
  size?: "big" | "medium";
  fresh?: boolean;   // just decided: the stamp lands
  old?: boolean;     // an earlier decision that was replaced
  empty?: string;    // the words when there is no status
}

/** The rubber stamp. The word carries the meaning, so it never depends on colour alone. */
export function Stamp({ status, size = "medium", fresh, old, empty = "Not decided" }: Props) {
  const name = ["stamp", `stamp-${size}`, status ? `ink-${status}` : "stamp-empty", fresh && "stamp-fresh", old && "stamp-old"];
  return (
    <span className={name.filter(Boolean).join(" ")}>
      {old && <span className="unseen">Earlier decision: </span>}
      {status ? statusWords[status] : empty}
    </span>
  );
}
