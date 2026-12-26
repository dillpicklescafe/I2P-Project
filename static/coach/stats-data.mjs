export const exercises = {11: "Squat", 4: "Push-up", 17: "Plank"};
const number = n => Number.isSafeInteger(n) && n >= 0 ? n : 0;
export const reps = item => Math.max(0, number(item.count) +
  (Number.isSafeInteger(item.adjust) ? item.adjust : 0));
