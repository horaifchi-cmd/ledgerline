/** The count is taken from the same flags as the marks, so they cannot disagree. */
export function checkSummary(passed) {
  const count = passed.filter(Boolean).length;
  return `${count} of ${passed.length} checks passed`;
}
