// Technique feedback requires reference and instructor approval. V5 ships observations only.
export const rules = Object.freeze(
  [4, 11, 17].map((id) =>
    Object.freeze({
      id: "descriptive-geometry-" + id,
      version: 1,
      movement: id,
      required: "selected side chain",
      camera: "one person, stable side view",
      measurement: "projected angle",
      minimumVisibility: 0.65,
      reference: "LockIn geometry module",
      review: "technical observation only",
      limitations: "Perspective and occlusion affect 2D measurements.",
      event: "movement",
    }),
  ),
);
export function evaluateRule(movement, result) {
  const rule = rules.find((r) => r.movement === movement);
  return {
    id: rule.id,
    version: rule.version,
    status: result?.ready ? "Measurement available" : "Suspended",
    techniqueFeedback: false,
  };
}
