export interface Scene {
  stop: string;       // name on the route at the bottom
  title: string;
  text: string;
  tool?: string;      // what does the work behind this scene
  toolText?: string;
  picture: string;    // the scene in words, for screen readers
  ms: number;         // how long it plays before moving on
}

export const scenes: Scene[] = [
  {
    stop: "The mistake", ms: 7500,
    title: "The scale lied.\nAsha got blamed.",
    text: "Asha returned a phone. The hub weighed the box 202 g lighter than it was packed, so the returns desk marked Asha suspicious.",
    picture: "A parcel lands on a weighing scale. It was packed at 481 grams but the scale shows 279. Asha's return is stamped suspicious.",
  },
  {
    stop: "The problem", ms: 7500,
    title: "Nobody goes back to fix it.",
    text: "Nine days later, a technician reports that the scale was faulty. Nobody links that note to the returns it affects.",
    picture: "A calendar turns from 8 to 17 December. A note arrives, but three returns keep their suspicious stamps.",
  },
  {
    stop: "Memory", ms: 8000,
    title: "ReturnWitness\nremembers why.",
    text: "Every decision is saved with the evidence behind it, and filed under each place the parcel passed through.",
    tool: "Hindsight: retain", toolText: "Saves every decision, final result and staff note with its real date.",
    picture: "Evidence from three returns drops into memory drawers for Hub 7, Van 6 and Table 1.",
  },
  {
    stop: "The truth", ms: 8500,
    title: "Then the truth arrives.",
    text: "The agent reads the staff note and works out the place, the problem and the dates. English, Hindi or a mix.",
    tool: "Groq: gpt-oss-120b", toolText: "Turns a messy note into exact places and dates.",
    picture: "Key words in the note are highlighted: Hub 7, about 200 grams low, since 3 December.",
  },
  {
    stop: "Evidence", ms: 8500,
    title: "It follows the evidence back.",
    text: "Only decisions that trusted the Hub 7 scale on those days are reopened. Everything else is left alone.",
    tool: "Hindsight: recall", toolText: "Finds what we know about that place. A decision record lists the ones that used it.",
    picture: "Red threads run from the note to three returns. Three other returns are not touched.",
  },
  {
    stop: "Correction", ms: 9000,
    title: "It corrects itself, carefully.",
    text: "Two customers look innocent. The third stays suspicious, because the serial number is wrong too.",
    tool: "Groq judges again", toolText: "Same rules as before, now with the new memory. A person approves every change.",
    picture: "R-118 and R-121 are stamped genuine. R-124 is stamped suspicious again.",
  },
  {
    stop: "Learning", ms: 8000,
    title: "It learns for next time.",
    text: "It doesn't trust or doubt the scale blindly. It knows exactly which days were wrong.",
    tool: "Hindsight: observations", toolText: "Combines facts into a belief about each hub, table and van, and updates it when new evidence disagrees.",
    picture: "A timeline for the Hub 7 scale: right until 2 December, wrong from 3 to 16 December, right again after the repair.",
  },
  {
    stop: "The difference", ms: 0,
    title: "Same AI. Only memory is different.",
    text: "Flip the switch. Without memory, it can only guess about Asha. With memory, it has proof.",
    picture: "A memory switch. Off shows no proof, on shows genuine.",
  },
];
