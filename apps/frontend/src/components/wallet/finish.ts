export type CardFinish = "ember" | "cobalt" | "pine" | "plum";

const FINISHES: CardFinish[] = ["ember", "cobalt", "pine", "plum"];

// Written out in full because Tailwind only keeps class names that it can find in the code.
export const FINISH_CLASS: Record<CardFinish, string> = {
  ember: "finish-ember",
  cobalt: "finish-cobalt",
  pine: "finish-pine",
  plum: "finish-plum",
};

/** A project keeps its colour on every page, however the list is sorted. */
export function finishOf(project: { number: number }): CardFinish {
  return FINISHES[(project.number - 1) % FINISHES.length]!;
}
