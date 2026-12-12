import re
import time
from collections import defaultdict


GOALS = {
    "overflow": "Check maximum intermediate products against the type limit on five problems.",
    "boundary": "Test minimum size, final index and empty ranges before submitting.",
    "assumption": "Write the invariant and try to break it with three counterexamples.",
    "implementation": "Compile locally and trace a small example before the next submission.",
    "complexity": "Estimate worst-case operations and memory against limits on five problems.",
    "wrong_answer": "Compare with a simple reference on small inputs and record the first mismatch.",
    "runtime": "Reproduce the crash locally and record the diagnostic.",
    "other": "Review the judge message and log a concrete cause."
}
RULES = [
    ("overflow", r"integer overflow|signed overflow|overflowerror"),
    ("boundary", r"out of (bounds|range)|indexerror|buffer-overflow|off.by.one"),
    ("assumption", r"incorrect assumption|invalid invariant|counterexample disproves"),
    ("implementation", r"syntaxerror|null pointer|uninitialized|undefined variable")
]
ALIASES = {"ACCEPTED":"OK","AC":"OK","WA":"WRONG_ANSWER","TLE":"TIME_LIMIT_EXCEEDED",
           "RE":"RUNTIME_ERROR","MLE":"MEMORY_LIMIT_EXCEEDED","COMPILE_ERROR":"COMPILATION_ERROR",
           "CE":"COMPILATION_ERROR"}
VERDICTS = {"WRONG_ANSWER":"wrong_answer","RUNTIME_ERROR":"runtime",
            "TIME_LIMIT_EXCEEDED":"complexity","MEMORY_LIMIT_EXCEEDED":"complexity",
            "COMPILATION_ERROR":"implementation","IDLENESS_LIMIT_EXCEEDED":"other",
            "PRESENTATION_ERROR":"other","CHALLENGED":"wrong_answer",
            "CRASHED":"runtime","INPUT_PREPARATION_CRASHED":"other","DENIAL_OF_JUDGEMENT":"other"}


def classify(row):
    if row.get("cause") in GOALS:
        return row["cause"], "user label"
    for name, pattern in RULES:
        if re.search(pattern, row.get("diagnostic",""), re.I):
            return name, "diagnostic match"
    return VERDICTS.get(row["verdict"], "other"), "verdict only"


def stats(groups):
    n = len(groups)
    solved = sum(g["solved"] for g in groups)
    return dict(problems=n, solved=solved, solve_rate=round(solved/n,3) if n else None,
                failures=sum(g["failures"] for g in groups),
                retries=sum(g["attempts"]-1 for g in groups),
                first_try_failures=sum(g["failures"]>0 for g in groups))


def review(rows):
    if not isinstance(rows,list) or len(rows)>5000:
        raise ValueError("Expected up to 5000 records")
    grouped, clocks, seen = defaultdict(list), {}, set()
    now = time.time()
    skipped = 0
    for raw in rows:
        if not isinstance(raw,dict):
            raise ValueError("Expected record objects")
        r = raw.copy()
        platform, pid, ts = r.get("platform"), r.get("problem"), r.get("timestamp")
        if platform not in ("codeforces","leetcode") or not isinstance(pid,str) or not pid.strip():
            raise ValueError("Missing platform or problem")
        if type(ts)!=int or not 0 < ts <= now:
            raise ValueError("Expected past Unix timestamp in seconds")
        if not isinstance(r.get("tags",[]),list) or not all(isinstance(t,str) for t in r.get("tags",[])):
            raise ValueError("Invalid tags")
        if not isinstance(r.get("diagnostic",""),str) or r.get("cause") not in [None,*GOALS]:
            raise ValueError("Invalid diagnostic or cause")
        v = str(r.get("verdict","")).strip().upper().replace(" ","_")
        r["verdict"] = ALIASES.get(v,v)
        if r["verdict"] not in {"OK",*VERDICTS}:
            raise ValueError("Unknown verdict: "+v[:50])
        cid = r.get("contest")
        scope = "unlinked" if r.get("scope")=="unlinked" else "practice"
        if cid is not None:
            start, dur = r.get("start"), r.get("duration")
            if type(start)!=int or type(dur)!=int or dur<=0 or not start<=ts<=start+dur:
                raise ValueError("Invalid contest clock")
            if start+dur > now:
                skipped += 1
                continue
            scope = "contest/"+str(cid)
            if clocks.setdefault((platform,scope),(start,dur)) != (start,dur):
                raise ValueError("Conflicting contest clocks")
        if r.get("id") is not None:
            key = platform,str(r["id"])
            if key in seen:
                skipped += 1
                continue
            seen.add(key)
        grouped[platform,scope,pid].append(r)

    errors, contests, topics, bands = (defaultdict(list) for _ in range(4))
    pressure = {"early":[], "last_quarter":[]}
    problems = []
    ordered = sorted(grouped.items(),key=lambda pair:min(r["timestamp"] for r in pair[1]))
    for (platform,scope,pid), attempts in ordered:
        attempts.sort(key=lambda r:r["timestamp"])
        first = attempts[0]
        tags = sorted(set(first.get("tags",[])))
        level = first.get("difficulty")
        g = dict(platform=platform,scope=scope,problem=pid,tags=tags,difficulty=level,
                 solved=False,failures=0,attempts=0,first=first["timestamp"])
        clock = clocks.get((platform,scope))
        if clock:
            start,dur = clock
            order = len(contests[platform,scope])
            contests[platform,scope].append(g)
            g["first_attempt_order"] = order+1
            g["first_elapsed_seconds"] = g["first"]-start
        for r in attempts:
            g["attempts"] += 1
            g["span_seconds"] = r["timestamp"]-g["first"]
            g["solved"] = r["verdict"]=="OK"
            if clock:
                pressure["last_quarter" if r["timestamp"]-start >= .75*dur else "early"].append(not g["solved"])
            if g["solved"]:
                g["accepted_at"] = r["timestamp"]
                break
            g["failures"] += 1
            name,basis = classify(r)
            errors[name].append(dict(platform=platform,scope=scope,problem=pid,tags=tags,
                                     timestamp=r["timestamp"],verdict=r["verdict"],basis=basis))
        problems.append(g)
        for tag in tags:
            topics[tag].append(g)
        bands[f"{platform}/{level or 'unknown'}"].append(g)
    timeline = []
    for key, groups in sorted(contests.items(), key=lambda item:clocks[item[0]][0]):
        solves = sorted((g for g in groups if g["solved"]),key=lambda g:g["accepted_at"])
        timeline.append(dict(platform=key[0],contest=key[1],start=clocks[key][0],
                             solve_order=[g["problem"] for g in solves],
                             unresolved=[g["problem"] for g in groups if not g["solved"]], **stats(groups)))
    patterns = []
    for name, events in errors.items():
        count = len({(e["platform"],e["problem"]) for e in events})
        patterns.append(dict(category=name, failures=len(events), distinct_problems=count,
                             recurring=count>=2, objective=GOALS[name],
                             contests=len({(e["platform"],e["scope"]) for e in events if e["scope"].startswith("contest/")}),
                             topics=sorted({tag for e in events for tag in e["tags"]}), evidence=events))
    patterns.sort(key=lambda p:(p["distinct_problems"],p["failures"]),reverse=True)
    return dict(summary=stats(problems), skipped=skipped, patterns=patterns,
                by_topic={k:stats(v) for k,v in topics.items()},
                by_difficulty={k:stats(v) for k,v in bands.items()},
                pressure={k:dict(attempts=len(v),failures=sum(v),failure_rate=round(sum(v)/len(v),3) if v else None)
                          for k,v in pressure.items()},
                timeline=timeline, problems=problems,
                notes=["Counts stop at first observed acceptance per problem and scope.",
                       "Submission spans exclude thinking before first attempt. Unresolved does not prove abandonment.",
                       "Verdicts and diagnostic matches are clues. Associations do not establish causes."])
