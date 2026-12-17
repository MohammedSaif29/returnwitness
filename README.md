# ReturnWitness

**The returns agent that corrects its own mistakes.**

When a product return looks wrong, the customer usually gets blamed. But the real cause may be a packing
mistake, the courier, or a faulty weighing scale. When the truth comes out later, nobody goes back to fix
the old decisions.

ReturnWitness follows each return from packing to warehouse and works out where it went wrong, with dated
proof. It remembers every decision and the evidence behind it using [Hindsight](https://hindsight.vectorize.io/).
When new information proves that evidence wrong, it reopens the affected returns. A person always has the last word.

![Two customers are cleared. The third stays suspicious, because the serial number is also wrong.](docs/images/correction.png)

**Same return, same model, same rules. Only the memory is different:**

![Asha's return: suspicious with memory off, genuine with memory on](docs/images/before-after-asha.png)

## See it

| | |
|---|---|
| **Website** | **[mohammedsaif29.github.io/returnwitness](https://mohammedsaif29.github.io/returnwitness/)** |
| **Demo video** | [One minute, with voice](video/story-with-voice.mp4) |
| **The working app** | [Set it up](#set-it-up) with six commands |
| **How Hindsight is used** | [How ReturnWitness uses Hindsight](docs/HINDSIGHT.md) |
| **Our real scores** | [Every run](#our-real-scores-including-the-bad-ones), including what it got wrong |

The app opens with an animated story that explains the idea in about a minute. Use the arrow keys to move through it.
**Open the live desk** leads to the working app, where you can watch each backend step as it runs.

The website has no server and holds no keys. Its desk replays one recorded run of the real agent, at the speed it
really happened, and says so on the screen. To add your own notes and check other returns, run the app yourself.

## The demo in one minute

1. Three returns are marked suspicious. Their parcels were about 200 g light at Hub 7.
2. A technician adds a note: the Hub 7 scale was reading 200 g low since 3 December.
3. ReturnWitness finds every open decision that relied on that scale and checks each one again.
4. Two customers look innocent. The third stays suspicious, because the serial number is also wrong.
5. Switch memory off, and the same model can only guess. It has no proof to show.

We ran this with the real model on 16 and 17 December. Steps 3 and 4 came out right both times.

## How it works

```mermaid
flowchart LR
  N[Staff note] --> R[Groq reads the note:<br/>which place, which dates]
  R --> F[Find affected decisions]
  H[(Hindsight memory)] --> F
  L[(Decision record)] --> F
  F --> J[Groq judges each return again<br/>using what Hindsight remembers]
  H --> J
  J --> P[A person approves]
  P --> H
```

- **Plain code** compares serial numbers, seals, weights and dates. The model never does arithmetic.
- **Hindsight** stores decisions, approvals, final results and staff notes, and forms beliefs about each hub, table and van.
- **Groq** (`openai/gpt-oss-120b`) judges a return and reads staff notes, including Hindi and English mixed.
- **A small decision record** (SQLite) lists which evidence each decision used, so the app can find the decisions that trusted a faulty measurement.
- **Proof cannot be invented.** The model points to numbered memories, and the app copies the text from memory.

More detail: [How we use Hindsight](docs/HINDSIGHT.md).

## Set it up

You need Python 3.11 or newer and Node 22 or newer.

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
npm --prefix web install
npm --prefix web run build
python -m backend.api
```

Open http://localhost:8000. Without keys the app runs in **practice mode**: fixed rules instead of the real
agent, with a black banner that says so. Use it to work on the screen, not for judging.

### Turn on the real agent

1. Copy `.env.example` to `.env`, then add your Hindsight and Groq keys. Never commit `.env`.
2. Load the memory once: `python -m backend.load_memory`
3. Start the app again: `python -m backend.api`

## Test it

```bash
python -m pytest                 # the app's own tests, no keys needed
python tools/check_data.py       # checks the sample data
python -m backend.score fresh    # memory off against memory on, needs keys and the right answers, which the team keeps private
```

### Our real scores, including the bad ones

Every return is judged twice by the same model with the same rules. Only the memory is different.

| Test | Fixed rule | Memory off | Memory on |
|---|---|---|---|
| 10 returns, 16 December | 5 right | 8 right (6 causes) | 7 right (7 causes) |
| The same 10, 17 December | 5 right | 8 right (8 causes) | 7 right (7 causes) |
| **10 fresh returns, 17 December, one run** | 4 right | **7 right (6 causes)** | **7 right (7 causes)** |

One of the first 10 records (U-04) contradicted itself until we corrected it on 17 December, so read the first two rows
with care.

**At first, memory made the agent worse.** The warehouse had forgotten chargers for a week in November, so the agent
blamed the warehouse again for a box that was complete when it was packed in December. We changed this:

- Our code says whether the box was complete when packed, and what a changed or unchanged seal means.
- Our code drops a remembered problem if the parcel wasn't there on those days. We had asked the model to check the
  dates, and it didn't do it reliably.
- Other returns are marked as other returns, so their warehouse checks are not mistaken for this one's.

**Then we tested on 10 fresh returns.** They were saved in this repository before the agent saw them
([the commit](https://github.com/MohammedSaif29/returnwitness/commit/aabd651)), and we ran them once. It was a tie on
decisions, and memory found one more correct cause.

One miss was our own bug. Hindsight had found the note about the scale, but routine notes had pushed it off the end of
our list. We fixed that afterwards and left the score as it was. The agent's answers from every run are in `results/`.

**Where memory clearly wins** is when the truth arrives late. In the recorded run on our website, the agent reopens
three old decisions because of one note and gets all three right. With memory off it got none of them right, and in an
earlier recording one of three. Without memory, the answer is a guess and can change from run to run.

## What to know before trusting it

- All people, companies and returns are made up. See the [data guide](DATA_GUIDE.md).
- The test returns and the agent were written by the same team, with the same AI coding agent. The fresh returns were
  new to ReturnWitness, but a test written by an outsider would be stronger. Ten returns is also a small test.
- A person's approval closes a return, but a later note can still reopen it. Only a return whose cause was proved
  stays closed.
- A note is matched to one place. A note about two hubs should be added as two notes.
- The agent lists the evidence it used itself. If it leaves a measurement out, the decision record cannot find that
  return, and only Hindsight's search can still connect it.
- There is no login. Anyone with a shared link can add notes and reset the demo.
- It works out where a return went wrong. It does not score customers, and it must not refuse a refund by itself.

## Where things are

| Folder | What is inside |
|---|---|
| `backend/memory.py` | Every Hindsight call |
| `backend/judge.py` | Every Groq call, and the rules the agent follows |
| `backend/service.py` | The steps: check, reopen, approve, reset |
| `backend/trace.py` | Reports each real step, so the screen can show it live |
| `backend/practice.py` | The stand-in used when keys are missing |
| `web/src/` | The screen (React). The animated story is in `web/src/story/` |
| `web/src/recorded/` | Replays a recorded run of the real agent, for a website that has no server |
| `tools/record_demo.py` | Makes that recording |
| `data/` | Made-up returns and notes |
| `tests/` | Tests for all of the above |

---

Built with [Hindsight](https://github.com/vectorize-io/hindsight), Groq, Python and React. We used an AI coding agent
while building it.
