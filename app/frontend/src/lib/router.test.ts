import { describe, expect, it } from "vitest";
import {
  DEFAULT_VIEW,
  emitRoute,
  navigate,
  parseRoute,
  subscribe,
  type Route,
  type ViewName,
} from "./router";

describe("parseRoute", () => {
  it("falls back to the default view for empty or root hashes", () => {
    expect(parseRoute("")).toEqual({ view: DEFAULT_VIEW });
    expect(parseRoute("#")).toEqual({ view: DEFAULT_VIEW });
    expect(parseRoute("#/")).toEqual({ view: DEFAULT_VIEW });
  });

  it("parses every canonical single-view hash", () => {
    expect(parseRoute("#/intake")).toEqual({ view: "intake" });
    expect(parseRoute("#/explore")).toEqual({ view: "explore" });
    expect(parseRoute("#/plan")).toEqual({ view: "plan" });
    expect(parseRoute("#/saved")).toEqual({ view: "saved" });
    expect(parseRoute("#/compare")).toEqual({ view: "compare" });
  });

  it("parses the share slug parameter", () => {
    expect(parseRoute("#/share/x7Kp2mQa")).toEqual({ view: "share", param: "x7Kp2mQa" });
  });

  it("accepts hash-shape variants without the leading slash", () => {
    expect(parseRoute("#intake")).toEqual({ view: "intake" });
    expect(parseRoute("/share/AbCd-12")).toEqual({ view: "share", param: "AbCd-12" });
    expect(parseRoute("compare")).toEqual({ view: "compare" });
  });

  it("treats '#/majors' as an alias of the explore view", () => {
    expect(parseRoute("#/majors")).toEqual({ view: "explore" });
    expect(parseRoute("#majors")).toEqual({ view: "explore" });
  });

  it("falls back to the default view for unknown views (never crashes)", () => {
    expect(parseRoute("#/bogus-route")).toEqual({ view: DEFAULT_VIEW });
    expect(parseRoute("#main")).toEqual({ view: DEFAULT_VIEW });
  });

  it("decodes percent-encoded parameters", () => {
    expect(parseRoute("#/share/my%20plan")).toEqual({ view: "share", param: "my plan" });
  });
});

describe("emitRoute", () => {
  it("emits canonical hashes", () => {
    expect(emitRoute("intake")).toBe("#/intake");
    expect(emitRoute("explore")).toBe("#/explore");
    expect(emitRoute("plan")).toBe("#/plan");
    expect(emitRoute("saved")).toBe("#/saved");
    expect(emitRoute("compare")).toBe("#/compare");
    expect(emitRoute("share", "x7Kp2mQa")).toBe("#/share/x7Kp2mQa");
  });

  it("omits an empty param on the share route", () => {
    expect(emitRoute("share")).toBe("#/share");
    expect(emitRoute("share", "")).toBe("#/share");
  });

  it("ignores params on non-parameterized views", () => {
    expect(emitRoute("plan", "ignored")).toBe("#/plan");
  });

  it("percent-encodes the param", () => {
    expect(emitRoute("share", "my plan")).toBe("#/share/my%20plan");
  });
});

describe("parse/emit round-trip", () => {
  it("round-trips every view, share with a slug", () => {
    const views: ViewName[] = ["intake", "explore", "plan", "compare", "saved", "share"];
    for (const view of views) {
      const param = view === "share" ? "x7Kp2mQa" : undefined;
      expect(parseRoute(emitRoute(view, param))).toEqual({ view, param });
    }
  });
});

describe("navigate + subscribe (jsdom)", () => {
  it("navigate writes the canonical hash and is a no-op when already there", () => {
    window.location.hash = "";
    navigate("share", "x7Kp2mQa");
    expect(window.location.hash).toBe("#/share/x7Kp2mQa");
    // Navigating to the same route must not rewrite the hash (no dup history entry).
    const before = window.location.hash;
    navigate("share", "x7Kp2mQa");
    expect(window.location.hash).toBe(before);
    navigate("compare");
    expect(window.location.hash).toBe("#/compare");
  });

  it("subscribe delivers the parsed hash on hashchange and cleans up", () => {
    window.location.hash = "";
    const seen: Route[] = [];
    const off = subscribe((route) => seen.push(route));
    // Hermetic delivery: dispatch the event manually (jsdom may or may not also
    // auto-fire on hash assignment; assertions hold either way).
    window.location.hash = "#/saved";
    window.dispatchEvent(new Event("hashchange"));
    expect(seen[0]).toEqual({ view: "saved" });
    expect(seen.length).toBeGreaterThanOrEqual(1);
    const countAfterOff = seen.length;
    off();
    window.dispatchEvent(new Event("hashchange"));
    expect(seen.length).toBe(countAfterOff); // no deliveries after unsubscribe
  });
});