import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { DelayBanner, LiveBadge, ProvenanceBanner } from "./components";
import { dataAge } from "./dataAge";

afterEach(cleanup);

const LAST_HOUR = "2026-08-04T17:00:00+00:00";
const FRESH = dataAge(LAST_HOUR, new Date("2026-08-05T09:09:00Z"));
const DELAYED = dataAge(LAST_HOUR, new Date("2026-12-24T12:00:00Z"));

describe("dataAge", () => {
  it("is fresh up to three days after the newest hour and delayed right after", () => {
    expect(dataAge(LAST_HOUR, new Date("2026-08-07T17:00:00Z")).delayed).toBe(false);
    expect(dataAge(LAST_HOUR, new Date("2026-08-07T17:00:01Z")).delayed).toBe(true);
  });

  it("counts whole days and names the day in UTC", () => {
    expect(DELAYED).toEqual({ lastDay: "Aug 4, 2026", days: 141, delayed: true });
    expect(dataAge("2026-08-04T23:30:00+00:00", new Date("2026-08-05T00:00:00Z")).lastDay).toBe("Aug 4, 2026");
  });

  it("never calls a date it cannot read fresh", () => {
    expect(dataAge("", new Date("2026-08-05T00:00:00Z")).delayed).toBe(true);
  });
});

describe("the page's own words about its age", () => {
  it("shows the newest day next to the live state", () => {
    const { container } = render(<LiveBadge isReal={true} age={FRESH} />);
    expect(container.textContent).toBe("Live · to Aug 4, 2026");
  });

  it("says delayed instead of live once the data is old", () => {
    const { container } = render(<LiveBadge isReal={true} age={DELAYED} />);
    expect(container.textContent).toBe("Delayed · to Aug 4, 2026");
  });

  it("keeps the synthetic warning whatever the age", () => {
    render(<LiveBadge isReal={false} age={DELAYED} />);
    expect(screen.getByText("Synthetic data")).toBeDefined();
  });

  it("explains the delay in a banner with the day and the number of days", () => {
    render(<DelayBanner age={DELAYED} />);
    const banner = screen.getByRole("status");
    expect(banner.textContent).toContain("Aug 4, 2026");
    expect(banner.textContent).toContain("141 days");
  });

  it("does not head old real data with the word live", () => {
    render(<ProvenanceBanner isReal={true} warning={null} dataKind="eia_api_v2" generatedAt={LAST_HOUR} delayed />);
    expect(screen.queryByText("Live data")).toBeNull();
    expect(screen.getByText("Real data, delayed")).toBeDefined();
  });
});
