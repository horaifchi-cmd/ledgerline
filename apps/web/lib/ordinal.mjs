/** 1st, 2nd, 3rd, 4th, 11th, 52nd. */
export function ordinal(value) {
  const teens = value % 100;
  const suffix = teens >= 11 && teens <= 13 ? "th" : ({ 1: "st", 2: "nd", 3: "rd" })[value % 10] ?? "th";
  return `${value}${suffix}`;
}
