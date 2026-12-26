"""
A run: the report written, the run itself, --repeat and the self-test's run.

Part of tools/playtest/route.py, not a module of its own: route.py runs its parts in order (its _PARTS) in its own
namespace, so the names here are its globals, and the parts before this one's are seen here.
"""


# ---------------------------------------------------------------------------------------------------------------------
# A run


def write_report(out, report):
    (out / "playtest.json").write_text(json.dumps(report, indent=1) + "\n")
    (out / "playtest.md").write_text(summary_md(report))
    (out / "verdict.txt").write_text(verdict(report) + "\n")


def run(args, steps, game_class, rom, elf_path):
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="playtest-"))
    report = {"route": args.route, "result": "error", "failure": None, "steps": [], "checkpoints": [],
              "memory": {}, "timeline": [], "emulator": {}, "build": {}}
    if getattr(args, "only", None):
        report["only"] = args.only  # (Only these steps, with what they need: select_steps)
    code = 3
    emu = None
    try:
        elf = mm.Elf(elf_path)
        if game_class is mm.Game:
            for name in ("gSaveContext", "gGameStateOverlayTable", "malloc_arena", "sZeldaArena", "sFaultInstance",
                         "Play_Main", "FileSelect_Main"):
                if elf.find(name) is None:
                    raise emulib.EmulatorError(f"the symbol {name} isn't in {elf_path}")
            code_start, code_end = elf.find("_codeSegmentStart"), elf.find("_codeSegmentBssEnd")
            if code_start and code_end:
                report["build"]["code_segment"] = code_end[0] - code_start[0]
        seed, jitter = getattr(args, "seed", None), not getattr(args, "no_jitter", False)
        cpu = getattr(args, "cpu", None) or "dynarec"
        report["emulator"] = {"seed": seed, "jitter": jitter, "cpu": cpu}
        emu = emulib.Emulator(str(rom), args.plugins, str(work), render=args.render, log=print, seed=seed,
                              jitter=jitter, cpu=emulib.CPUS[cpu])
        if args.hang_seconds:
            emu.HANG_SECONDS = args.hang_seconds
        emu.start_core()
        emu.open_rom()
        emu.attach_plugins()
        game = game_class(emu, elf, args.mod) if game_class is mm.Game else game_class(emu, elf)
        runner = Runner(emu, game, steps, args.route, args)
        print(f"play test: route {args.route}, {len(steps)} steps", flush=True)
        last_write = [time.monotonic(), 0]  # (when the report so far was last written, and its steps then)

        def write_running():
            # The report so far ("running"): if the emulator takes the whole process down, what was seen up to then
            # is still there to read, and the CI job says where the run stopped rather than that it never ran
            if not runner.lock.acquire(timeout=1):  # (never waiting on a frame callback that's stuck: on_tick ends it)
                return
            try:
                partial = dict(report, result="running", failure=runner.failure, steps=list(runner.step_results),
                               checkpoints=list(runner.checkpoints), memory=dict(runner.memory),
                               timeline=list(runner.timeline),
                               emulator=dict(report["emulator"], frames=runner.frame, step=runner.current_step(),
                                             deferred=runner.deferred, deferred_run_max=runner.deferred_run_max,
                                             read_mid_draw=runner.read_mid_draw))
            finally:
                runner.lock.release()
            last_write[:] = [time.monotonic(), len(partial["steps"])]
            write_report(out, partial)

        def tick(why):
            # The report so far again whenever a step has ended since, and every ten seconds
            done = runner.on_tick(why)
            if not done and (len(runner.step_results) != last_write[1] or time.monotonic() - last_write[0] > 10):
                write_running()
            return done

        write_running()  # (before the first frame: a run that dies at once still leaves a report)

        why = emu.run(runner.on_frame, tick, args.minutes * 60)
        if emu.error is not None:
            runner.fail(Fail("harness", f"{type(emu.error).__name__}: {emu.error}"))
        if why == "exited" and runner.result is None:
            runner.fail(Fail("hang", f"the emulator stopped by itself (CoreDoCommand EXECUTE returned {emu.exec_rc})"))
        if runner.result is None:
            runner.finish()
        seconds = time.monotonic() - emu.started_at
        stopped = emu.stop()
        report.update(result=runner.result, failure=runner.failure, steps=runner.step_results,
                      checkpoints=runner.checkpoints, memory=runner.memory, timeline=runner.timeline,
                      traces=runner.traces)
        if runner.sound_route["samples"] or getattr(emu, "audio", None) is not None:
            report["sound"] = dict(sound_numbers(runner.sound_route), samples=runner.sound_route["samples"],
                                   rate=runner.sound_route["rate"])
        if runner.screen_lags:
            report["screen_lag"] = runner.screen_lags
        report["emulator"] = {"seed": seed, "jitter": jitter, "cpu": cpu, "frames": runner.frame, "seconds": round(seconds, 1),
                              "deferred": runner.deferred, "deferred_run_max": runner.deferred_run_max,
                              "read_mid_draw": runner.read_mid_draw,
                              "frames_per_second": round(runner.frame / max(seconds, 0.001), 1),
                              "pad_reads": getattr(runner, "pad_reads", None), "stopped": stopped, "render": args.render,
                              "core_messages": [f"{lvl}: {text}" for lvl, text in emu.messages[:40]]}
        code = {"pass": 0, "error": 3}.get(runner.result, 1)
    except emulib.EmulatorError as e:
        report["result"] = "not run"
        report["failure"] = {"kind": "emulator", "step": "(setup)", "message": str(e)}
        code = 2
    except Exception as e:  # noqa: BLE001
        report["failure"] = {"kind": "harness", "step": "(setup)", "message": f"{type(e).__name__}: {e}",
                             "trace": traceback.format_exc()}
        code = 3
    finally:
        if emu is not None and emu.messages:
            report["emulator"].setdefault("core_messages", [f"{lvl}: {t}" for lvl, t in emu.messages[:40]])
        write_report(out, report)
        shutil.rmtree(work, ignore_errors=True)
    print(summary_md(report), flush=True)
    if report["timeline"] and (code != 0 or args.verbose):
        print("Timeline (frame, what):")
        for frame, text in report["timeline"][-80:]:
            print(f"  {frame:6d}  {text}")
    if emu is not None:
        emu.shutdown()
    return code


def seeds_of(args):
    """The seeds --repeat N runs (1 to N), or --seeds A..B's"""
    if args.seeds:
        m = re.fullmatch(r"\s*(\d+)\s*\.\.\s*(\d+)\s*", args.seeds)
        if not m or int(m.group(1)) > int(m.group(2)):
            raise SystemExit(f"play test: --seeds takes A..B (1..8), not {args.seeds!r}")
        return list(range(int(m.group(1)), int(m.group(2)) + 1))
    return list(range(1, args.repeat + 1))


def without(argv, *options):
    """argv less the options given (each with its value: '--out X' or '--out=X')"""
    out, skip = [], False
    for a in argv:
        if skip:
            skip = False
            continue
        name = a.split("=", 1)[0]
        if name in options:
            skip = "=" not in a
            continue
        out.append(a)
    return out


def repeat_md(rep):
    lines = [f"## Play test ({rep['route']}), {len(rep['runs'])} runs, seeds {rep['seeds'][0]} to {rep['seeds'][-1]}: "
             f"{rep['passed']} passed", ""]
    if rep.get("only"):
        lines += [f"Only: {rep['only']}", ""]
    for run_ in rep["runs"]:
        if run_["result"] != "pass":
            f = run_.get("failure") or {}
            lines.append(f"- seed {run_['seed']}: {run_['result']}" +
                         (f", {f.get('kind')} at {f.get('step')}: {f.get('message')}" if f else "") +
                         f" (`{run_['reproduce']}`)")
    lines += ["", "| Step | Passed | Frames min / median / max | Tightest wait, highest share | Failed seeds |",
              "|---|---|---|---|---|"]
    for st in rep["steps"]:
        fr = st["frames"]
        frames = f"{fr['min']} / {fr['median']} / {fr['max']}" if fr else "-"
        t = st.get("tightest")
        tight = f"{t['what']}: {t['used']} of {t['allowed']} (seed {t['seed']})" if t else "-"
        failed = "; ".join(f"{f['seed']} ({f['kind']}: {f['message']})" for f in st["failed"]) or "-"
        lines.append(f"| {st['name']} | {st['passes']} of {st['runs']} | {frames} | {tight} | "
                     f"{failed.replace('|', '/')} |")
    return "\n".join(lines) + "\n"


def repeat(args):
    """--repeat: the route (or --only's steps) in a fresh process per seed, each into OUT/run-<seed>/, then each step's
    passes, frames and failures over the seeds in OUT/playtest-repeat.json and .md (numbers only). Exit 0 if every run
    passed, 1 if any failed, 2 if one couldn't run, 3 if the harness broke in one"""
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    seeds = seeds_of(args)
    base = without(sys.argv[1:], "--repeat", "--seeds", "--seed", "--out")
    runs, codes = [], []
    for seed in seeds:
        run_out = out / f"run-{seed}"
        cmd = [sys.executable, str(Path(__file__))] + base + ["--seed", str(seed), "--out", str(run_out)]
        print(f"play test: run {len(runs) + 1} of {len(seeds)}, seed {seed}", flush=True)
        proc = subprocess.run(cmd, stdout=subprocess.DEVNULL)
        codes.append(proc.returncode)
        try:
            report = json.loads((run_out / "playtest.json").read_text())
        except (OSError, ValueError):
            report = {"route": args.route, "result": "not run", "steps": [], "emulator": {"seed": seed},
                      "failure": {"kind": "harness", "step": "(setup)", "message": "no report written"}}
        report.setdefault("emulator", {}).setdefault("seed", seed)
        runs.append(report)
        print(f"play test: seed {seed}: {verdict(report)}", flush=True)
    names = []
    for report in runs:
        for st in report.get("steps", []):
            if st["name"] not in names:
                names.append(st["name"])
    steps = []
    for name in names:
        frames, failed, passes, ran, tight = [], [], 0, 0, None
        for report in runs:
            seed = report["emulator"]["seed"]
            for st in report.get("steps", []):
                if st["name"] != name:
                    continue
                ran += 1
                if st["result"] == "pass":
                    passes += 1
                    frames.append(st["frames"])
                elif st["result"] == "fail":
                    f = st.get("failure") or {}
                    failed.append({"seed": seed, "kind": f.get("kind"), "message": f.get("message")})
                t = st.get("tightest")
                if t and t.get("allowed") and (tight is None or
                                               t["used"] * tight["allowed"] > tight["used"] * t["allowed"]):
                    tight = dict(t, seed=seed)
        frames.sort()
        steps.append({"name": name, "runs": ran, "passes": passes, "failed": failed, "tightest": tight,
                      "frames": {"min": frames[0], "median": frames[len(frames) // 2], "max": frames[-1]}
                      if frames else None})
    rep = {"route": args.route, "only": args.only, "seeds": seeds,
           "passed": sum(1 for r_ in runs if r_.get("result") == "pass"),
           "runs": [{"seed": r_["emulator"]["seed"], "result": r_.get("result"), "failure": r_.get("failure"),
                     "frames": r_["emulator"].get("frames"), "reproduce": reproduce(r_) or ""} for r_ in runs],
           "steps": steps}
    (out / "playtest-repeat.json").write_text(json.dumps(rep, indent=1) + "\n")
    (out / "playtest-repeat.md").write_text(repeat_md(rep))
    print(repeat_md(rep), flush=True)
    print(f"The simulation beside these runs (a report to read, never a check): python3 tools/playtest/test_playtest.py "
          f"--against {out}/run-*/playtest.json", flush=True)
    if 2 in codes:
        return 2
    if 3 in codes:
        return 3
    return 0 if all(c == 0 for c in codes) else 1


def new_seed():
    """A fresh seed for a run (CI's runs keep their variety: the jitter finds timing-sensitive steps)"""
    return int.from_bytes(os.urandom(4), "big") % 1000000 + 1


def selftest(args):
    """Each self-test case in a process of its own (a core runs one ROM a process), then its report checked"""
    rom = Path(args.selftest_rom)
    elf = Path(args.selftest_elf)
    out = Path(args.out)
    results = []
    expect = {"selftest": None, "selftest-audio": None, "selftest-crash": "crash", "selftest-hang": "hang",
              "selftest-nodraw": "no draw"}
    if args.render:
        expect["selftest-render"] = "black"
    for case, kind in expect.items():
        case_out = out / case
        cmd = [sys.executable, str(Path(__file__)), "--case", case, "--rom", str(rom), "--elf", str(elf),
               "--plugins", args.plugins, "--out", str(case_out), "--minutes", "2", "--hang-seconds", "4",
               "--seed", str(args.seed), "--cpu", args.cpu]
        if case == "selftest-render":
            cmd += ["--render", "--hang-seconds", "15"]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        report_path = case_out / "playtest.json"
        report = json.loads(report_path.read_text()) if report_path.exists() else {}
        failure = report.get("failure") or {}
        if kind is None:
            ok = proc.returncode == 0 and report.get("result") == "pass"
            detail = failure.get("message", "passed")
        else:
            ok = report.get("result") == "fail" and failure.get("kind") == kind
            numbers = failure.get("numbers") or {}
            if kind == "crash":
                ok = ok and numbers.get("cause_code") == 2 and numbers.get("badvaddr") == "0x00000000" and \
                    (numbers.get("where") or "").startswith("Selftest_Crash+0x")
            detail = failure.get("message", "no failure seen")
        results.append((case, ok, detail))
        print(f"== {case}: {'ok' if ok else 'FAILED'}: {detail}")
        if not ok:
            print(proc.stdout[-3000:])
            print(proc.stderr[-3000:])
    # The seed: the plain case again with the same seed plays the same frames, and the report names the seed
    again_out = out / "selftest-seed"
    cmd = [sys.executable, str(Path(__file__)), "--case", "selftest", "--rom", str(rom), "--elf", str(elf),
           "--plugins", args.plugins, "--out", str(again_out), "--minutes", "2", "--hang-seconds", "4",
           "--seed", str(args.seed), "--cpu", args.cpu]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300)

    def frames_of(path):
        try:
            rep = json.loads((path / "playtest.json").read_text())
        except (OSError, ValueError):
            return None, None
        return [(s["name"], s["frames"], s.get("notes")) for s in rep.get("steps", [])], rep.get("emulator", {})
    first, first_emu = frames_of(out / "selftest")
    second, second_emu = frames_of(again_out)
    ok = (proc.returncode == 0 and first is not None and first == second and
          first_emu.get("seed") == second_emu.get("seed") == args.seed)
    detail = (f"seed {args.seed} twice, the same steps' frames" if ok else
              f"seed {args.seed} twice: {first} against {second} (seeds {first_emu and first_emu.get('seed')}, "
              f"{second_emu and second_emu.get('seed')})")
    results.append(("selftest-seed", ok, detail))
    print(f"== selftest-seed: {'ok' if ok else 'FAILED'}: {detail}")
    return 0 if all(ok for _, ok, _ in results) else 1
