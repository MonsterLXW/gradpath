import { describe, expect, it } from "vitest";
import { count, deltaMoney, money, payback, pct } from "./format";

describe("money", () => {
  it("formats whole-dollar amounts with thousands separators", () => {
    expect(money(14200)).toBe("$14,200");
    expect(money(0)).toBe("$0");
    expect(money(999)).toBe("$999");
    expect(money(1000000)).toBe("$1,000,000");
  });

  it("signs negatives with a leading minus", () => {
    expect(money(-57616)).toBe("-$57,616");
  });

  it("rounds to whole dollars", () => {
    expect(money(14199.6)).toBe("$14,200");
    expect(money(14200.4)).toBe("$14,200");
  });

  it("renders missing data as a ledger ghost (em dash), never NaN", () => {
    expect(money(null)).toBe("—");
    expect(money(undefined)).toBe("—");
    expect(money(Number.NaN)).toBe("—");
    expect(money(Number.POSITIVE_INFINITY)).toBe("—");
  });
});

describe("deltaMoney", () => {
  it("signs positive deltas with + and negative with -", () => {
    expect(deltaMoney(1200)).toBe("+$1,200");
    expect(deltaMoney(-1200)).toBe("-$1,200");
  });

  it("leaves zero unsigned", () => {
    expect(deltaMoney(0)).toBe("$0");
  });

  it("rounds to whole dollars and ghosts missing data", () => {
    expect(deltaMoney(4199.5)).toBe("+$4,200");
    expect(deltaMoney(null)).toBe("—");
  });
});

describe("pct", () => {
  it("formats percentages, dropping the decimal for whole numbers", () => {
    expect(pct(82)).toBe("82%");
    expect(pct(82.5)).toBe("82.5%");
    expect(pct(0)).toBe("0%");
  });

  it("rounds beyond one decimal place", () => {
    expect(pct(66.66)).toBe("66.7%");
  });

  it("ghosts missing data", () => {
    expect(pct(null)).toBe("—");
    expect(pct(undefined)).toBe("—");
  });
});

describe("payback", () => {
  it("formats ratios with fixed 2 decimals and an x suffix", () => {
    expect(payback(0.96)).toBe("0.96x");
    expect(payback(1)).toBe("1.00x");
    expect(payback(1.5)).toBe("1.50x");
  });

  it("ghosts missing data", () => {
    expect(payback(null)).toBe("—");
  });
});

describe("count", () => {
  it("groups bare integers", () => {
    expect(count(1234)).toBe("1,234");
    expect(count(0)).toBe("0");
    expect(count(850)).toBe("850");
  });

  it("ghosts missing data", () => {
    expect(count(null)).toBe("—");
    expect(count(undefined)).toBe("—");
  });
});