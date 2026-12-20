// The latest check (DESIGN.md, "The contract": checks.js): makerkit's check run again about 300 ms after the last
// change. A change while a check runs makes that check's answer stale: it's dropped, and the next check runs.
//
//   useCheck()           {result, running, waiting, count, dropped, ms}: result is makerkit.api.check's answer
//   useProblems(prefix)  the diagnostics at or under a pointer (a field shows its own; "" every one)
//   useMeter()           {measures, diagnostics}: the meter's readings and its own warnings (code meter.*)
import { useLayoutEffect, useMemo, useReducer, useRef } from "./lib/html.js";
import { under } from "./lib/pointer.js";
import { kit } from "./kit.js";
import { store } from "./store.js";

const DELAY = 300;
const listeners = new Set();
export const checks = { result: null, project: null, running: false, waiting: false, count: 0, dropped: 0, ms: 0 };
let timer = null;
let again = false;

function emit() {
  for (const fn of [...listeners]) fn(checks);
}

export function scheduleCheck(delay = DELAY) {
  clearTimeout(timer);
  checks.waiting = true;
  timer = setTimeout(run, delay);
  emit();
}

async function run() {
  timer = null;
  if (checks.running) {
    again = true;
    return;
  }
  const project = store.project;
  if (project == null) return;
  checks.running = true;
  checks.waiting = false;
  emit();
  const t = performance.now();
  let res;
  try {
    res = await kit.check(project);
  } catch (e) {
    res = { ok: false, error: "the check couldn't run: " + e.message, internal: true, diagnostics: [], warnings: [],
            measures: null };
  }
  checks.running = false;
  if (project !== store.project) {
    checks.dropped++;  // stale: the project changed while it ran
    if (!timer) scheduleCheck(again ? 0 : DELAY);
  } else {
    checks.result = res;
    checks.project = project;
    checks.ms = performance.now() - t;
    checks.count++;
    if (again && !timer) scheduleCheck(0);
  }
  again = false;
  emit();
}

store.subscribe((info) => {
  if (info && info.kind === "load") {
    checks.result = null;  // (another project: its problems aren't this one's)
    checks.project = null;
  }
  scheduleCheck(info && info.kind === "load" ? 0 : DELAY);
});

function useChecks() {
  const [, force] = useReducer((n) => n + 1, 0);
  useLayoutEffect(() => {
    listeners.add(force);
    return () => listeners.delete(force);
  }, []);
  return checks;
}

export const useCheck = useChecks;

const NONE = [];

export function problemsUnder(prefix, exact = false) {
  const all = (checks.result && checks.result.diagnostics) || NONE;
  return all.filter((d) => (exact ? (d.path || "") === prefix : under(d.path || "", prefix)));
}

const sig = (list) => list.map((d) => d.level + "\u0001" + d.path + "\u0001" + d.message).join("\u0002");

// A field's problems: it renders again only when they change, not on every check
export function useProblems(prefix, exact = false) {
  const [, force] = useReducer((n) => n + 1, 0);
  const list = problemsUnder(prefix, exact);
  const seen = useRef(null);
  const args = useRef(null);
  seen.current = sig(list);
  args.current = [prefix, exact];
  useLayoutEffect(() => {
    const fn = () => {
      if (sig(problemsUnder(...args.current)) !== seen.current) force();
    };
    listeners.add(fn);
    return () => listeners.delete(fn);
  }, []);
  return list;
}

export function useMeter() {
  const c = useChecks();
  return useMemo(() => {
    const all = (c.result && c.result.diagnostics) || NONE;
    return { measures: (c.result && c.result.measures) || null,
             diagnostics: all.filter((d) => (d.code || "").startsWith("meter.")) };
  }, [c.result]);
}
