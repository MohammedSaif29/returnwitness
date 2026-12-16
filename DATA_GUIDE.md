# ReturnWitness data guide

All people, companies, products and serial numbers here are made up.

## Files

| File | What it is | Load into Hindsight before the demo? |
|---|---|---|
| `data/past_returns.json` | 40 past returns with the decision made at the time, and what turned out to be true | Yes |
| `data/notes.json` | 15 staff notes, one in Hinglish | Yes |
| `data/live_demo_note.json` | The Hub 7 scale note, typed in during the demo | **No** |
| `data/unseen_returns.json` | 10 new returns for testing | **No** |
| `answers_SECRET/` | Answers to those 10 returns | **No.** Data and testing member only |

## What a return looks like

- `journey`: five steps, always in this order: `packed`, `delivered`, `picked_up`, `hub`, `warehouse`.
- `packed.weight_g` and `hub.weight_g` are the two weights to compare. `hub.weight_g` can be `null`.
- `picked_up.seal_no` and `hub.seal_no` should match. `null` means nobody wrote it down.
- `warehouse.serial_shipped` and `serial_received` should match. `null` means not inspected yet.
- `decision`: what the returns desk decided, why, and `evidence_used`.
- `outcome`: what was later proved. `null` means the case is still open.

## What the agent must return

```json
{
  "status": "genuine | suspicious | unclear",
  "cause": "none | customer | courier | warehouse | scale_error | unknown",
  "why": "One or two plain sentences.",
  "evidence_used": ["hub_weight:Hub 7", "serial"],
  "proof": [{"text": "...", "date": "2026-12-17", "doc_id": "L-01"}]
}
```

`status` is about the customer. If the courier or warehouse caused the problem, the return is `genuine`.

`proof` is copied from memory by the app. The model only picks which memories support its answer.

`evidence_used` is what makes reopening work. Use these names: `packed_weight:<table>`,
`hub_weight:<hub>`, `seal`, `serial`, `inspection`.

## The demo

1. R-118, R-121 and R-124 start as suspicious.
2. Add the note from `live_demo_note.json`.
3. The agent reopens those three. R-118 and R-121 turn green. R-124 stays red, because its serial number is also wrong.

## Rules that keep the test fair

- Members building the memory and the agent must not open `answers_SECRET/`.
- Never write a hint such as "Hub 7 is faulty" into the prompt or the code.
- Test memory off and memory on with the same model and the same returns.
- Report the real score, including the misses.

## Extra test returns (the testing member)

Write at least 5 more in `data/extra_returns.json`, in the same shape as `unseen_returns.json`, with numbers from
U-11 up. Put the answers in `answers_SECRET/extra_answers.json`. Do not show them to anyone building the agent,
including an AI assistant. The scoring script picks them up by itself.

## Check the data after any change

```bash
python3 tools/check_data.py
```
