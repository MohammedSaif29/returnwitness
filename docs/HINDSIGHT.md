# How ReturnWitness uses Hindsight

## Why this needs memory

A single return never says "the scale was broken". That fact arrives days later, in a note about something else.
To use it, the agent must remember what it decided, why, and which evidence it trusted.

## What we save (`retain`)

| What | When | Example |
|---|---|---|
| A decision and its evidence | Each time a return is judged | "R-118: suspicious. Evidence used: weight at Hub 7." |
| What finally proved true | When a person settles it | "R-110: genuine. We never packed the charger." |
| A staff note | When someone adds it | "Hub 7 scale was reading 200 g low since 3 December." |

- Each memory keeps its real date, so the agent can tell whether a problem was happening on the day of the parcel.
- Each memory is tagged with the places involved, such as `hub-7`, `table-2` and `van-12`.
- Customer names from the return record are never sent. Staff should not type names into notes.

## What it learns (`observations`)

Hindsight combines facts into beliefs in the background. We use `observation_scopes="per_tag"`, so each hub,
table and van gets its own belief, and it is updated when later evidence disagrees. You can see these on the
screen under "What has it learned about".

## How it remembers (`recall`)

For every return, we ask two short questions about each place the parcel passed through: was anything there
faulty, repaired or changed, and what was finally proved about returns that went through it. One more search covers
the item itself. The agent gets the best 16 matches, each with its dates and where it came from.

Our code leaves four things out before the model sees anything:

- **The return's own old decision**, and any belief built from it. Otherwise the agent copies itself.
- **First decisions about other returns**, when judging a place. Nobody has proved them yet.
- **Problems that were over, or had not started, when this parcel was there.** Hindsight keeps the first and last day
  of each problem, so our code compares them with the parcel's own dates.
- **Warehouse checks of other parcels**, unless it is the same item coming back under another order.

We learned this from the first real run. With both questions in one long sentence, the note about the faulty scale
came 26th in the results and never reached the agent.

The second run taught us the last two rules. We had told the model to check the dates itself. It still blamed a packing
problem that had ended two weeks before the parcel was packed. Dates are arithmetic, so code does it now.

The fair test on fresh returns taught us two more things. A problem that covers the parcel's own day now always goes to
the top of the list, because routine notes had pushed the scale note off the end. And we read the dates from both places
Hindsight writes them. About one save in four left the date fields empty and had the dates only in the text.

## How it corrects itself

1. The note is saved to Hindsight.
2. We collect the decisions that relied on that place during those dates. The decision record lists each decision that
   used the faulty measurement, and Hindsight adds decisions it connects to the same place.
3. Each return is judged again with the new memory.
4. The new decision is saved next to the old one, and the person's final answer is saved too.

## Before and after

The Memory switch asks the same model, with the same rules, about the same return. The only difference is whether
it sees what Hindsight remembers. `python -m backend.score` does the same for 10 test returns, and `python -m backend.score fresh` for 10 more.

## Questions people ask

**Why not just a database?** A database can list returns weighed at Hub 7. It cannot read "purana scale galat tha",
connect it to a decision from last week, and judge that return again. We use both: a small record for the
exact list, and Hindsight for the meaning.

**Why not paste all the history into the prompt?** It grows with every return, costs more each time, and hides
the one note that matters. Recall sends only what concerns this parcel.
