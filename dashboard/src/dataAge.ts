/**
 * How old the newest demand hour is.
 *
 * It reads the data's own clock, not the time the pipeline ran: a run can succeed
 * every day while nothing it produced reaches this page.
 */

const DAY_MS = 24 * 60 * 60 * 1000;

/** The pipeline runs once a day, so three days without a new hour is a fault and not a late run. */
export const DELAYED_AFTER_DAYS = 3;

export interface DataAge {
  /** The day of the newest hour, in UTC, such as "Aug 4, 2026". */
  lastDay: string;
  /** Whole days since then. */
  days: number;
  delayed: boolean;
}

export function dataAge(lastDataUtc: string, now: Date): DataAge {
  const lastData = new Date(lastDataUtc);
  const elapsedDays = (now.getTime() - lastData.getTime()) / DAY_MS;
  return {
    lastDay: lastData.toLocaleDateString("en-US", {
      month: "short",
      day: "numeric",
      year: "numeric",
      timeZone: "UTC",
    }),
    days: Math.max(0, Math.floor(elapsedDays)),
    // An unreadable date gives NaN, which must not pass for fresh data.
    delayed: !(elapsedDays <= DELAYED_AFTER_DAYS),
  };
}
