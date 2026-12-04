/**
 * NYSE session clock. Calendar holidays are hardcoded for 2026-2027 only,
 * ported from the verified trader-skill alerts logic; beyond that window the
 * clock degrades to weekday/session times and says so.
 */
export const NYSE_HOLIDAYS = new Set([
  "2026-01-01",
  "2026-01-19",
  "2026-02-16",
  "2026-04-03",
  "2026-05-25",
  "2026-06-19",
  "2026-07-03",
  "2026-09-07",
  "2026-11-26",
  "2026-12-25",
  "2027-01-01",
  "2027-01-18",
  "2027-02-15",
  "2027-03-26",
  "2027-05-31",
  "2027-06-18",
  "2027-07-05",
  "2027-09-06",
  "2027-11-25",
  "2027-12-24",
]);

export const EARLY_CLOSES = new Map([
  ["2026-11-27", 13 * 60],
  ["2026-12-24", 13 * 60],
  ["2027-11-26", 13 * 60],
]);

const ET = "America/New_York";

export function etParts(now = new Date()) {
  const parts = new Intl.DateTimeFormat("en-US", {
    timeZone: ET,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hourCycle: "h23",
    weekday: "short",
  }).formatToParts(now);

  const get = (type) => parts.find((p) => p.type === type)?.value ?? "";
  const year = get("year");
  const month = get("month");
  const day = get("day");
  const hour = Number(get("hour"));
  const minute = Number(get("minute"));
  return {
    date: `${year}-${month}-${day}`,
    minutes: hour * 60 + minute,
    hour,
    minute,
    weekday: get("weekday"),
    display: `${String(hour).padStart(2, "0")}:${String(minute).padStart(2, "0")}`,
  };
}

export function marketStatus(now = new Date()) {
  const { date, minutes, display } = etParts(now);
  const dow = new Date(`${date}T00:00:00Z`).getUTCDay();
  const year = Number(date.slice(0, 4));
  const calendarCovered = year === 2026 || year === 2027;
  const base = { etTime: `${display} ET`, etDate: date, calendarCovered };

  if (dow === 0 || dow === 6) {
    return { ...base, status: "weekend", label: "Closed", detail: "Weekend" };
  }
  if (NYSE_HOLIDAYS.has(date)) {
    return { ...base, status: "holiday", label: "Closed", detail: "NYSE holiday" };
  }

  const close = EARLY_CLOSES.get(date) ?? 16 * 60;
  if (minutes < 4 * 60) {
    return { ...base, status: "closed", label: "Closed", detail: "Overnight" };
  }
  if (minutes < 9 * 60 + 30) {
    return { ...base, status: "premarket", label: "Pre-market", detail: "Regular session 09:30" };
  }
  if (minutes < close) {
    return {
      ...base,
      status: "open",
      label: "Open",
      detail: close === 13 * 60 ? "Early close 13:00" : "Regular session",
    };
  }
  if (minutes < 20 * 60) {
    return { ...base, status: "afterhours", label: "After hours", detail: "Regular session ended" };
  }
  return { ...base, status: "closed", label: "Closed", detail: "Overnight" };
}