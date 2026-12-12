"""Public data only. No cookies, solution text or live contest endpoints."""
import json
from review import ALIASES, VERDICTS
import time
import threading
from urllib.parse import urlencode
from urllib.request import Request, urlopen

lock = threading.Lock()
last = 0
catalog = {}
cached_at = 0


def request(url, payload=None):
    data = json.dumps(payload).encode() if payload else None
    req = Request(url, data, headers={"Content-Type": "application/json",
                                      "User-Agent": "CodeForensics/1.0", "Referer": url.split("/graphql")[0]+"/"})
    with urlopen(req, timeout=12) as response:
        return json.load(response)


def cf_call(method, **params):
    global last
    time.sleep(max(0, last + 2.1 - time.monotonic()))
    last = time.monotonic()
    body = request("https://codeforces.com/api/" + method + "?" + urlencode(params))
    if body.get("status") != "OK":
        raise ValueError("Codeforces rejected request")
    return body["result"]


def codeforces(handle):
    global catalog, cached_at
    with lock:
        if not catalog or time.time() - cached_at > 300:
            catalog = {c["id"]: c for c in cf_call("contest.list", gym="false")}
            cached_at = time.time()
        items = cf_call("user.status", handle=handle, count=1000)
        rows,_=normalize_cf(items, catalog)
        history=[]
        try:
            for r in cf_call("user.rating",handle=handle):
                c=catalog.get(r['contestId'])
                if c and c['phase']=='FINISHED':
                    history.append(dict(title=c['name'],start=c['startTimeSeconds'],rank=r['rank'],rating=r['newRating']))
        except (OSError,ValueError,KeyError,TypeError):
            history=None
        return rows,history


def normalize_cf(items, contests):
    rows = []
    for s in items:
        p = s["problem"]
        cid = s.get("contestId")
        c = contests.get(cid)
        v = s.get("verdict")
        if not c or c["phase"] != "FINISHED" or not v or v in {
            "TESTING", "SKIPPED", "FAILED", "REJECTED", "PARTIAL", "PRETESTS_PASSED"
        }:
            continue
        kind = s["author"]["participantType"]
        if kind not in ("PRACTICE", "CONTESTANT", "OUT_OF_COMPETITION"):
            continue
        row = dict(platform="codeforces", problem=f"{cid}{p['index']}",
                   timestamp=s["creationTimeSeconds"], verdict=v,
                   tags=p.get("tags", []), difficulty=p.get("rating"),
                   id=str(s["id"]))
        if v not in {"OK",*VERDICTS}: continue
        row.update(title=p["name"], event=c["name"])
        if kind != "PRACTICE":
            if not c["startTimeSeconds"]<=row["timestamp"]<=c["startTimeSeconds"]+c["durationSeconds"]: continue
            row.update(contest=str(cid), start=c["startTimeSeconds"],
                       duration=c["durationSeconds"])
        rows.append(row)
    return rows, []


QUERY = """
query Review($username: String!) {
  matchedUser(username: $username) { username }
  recentSubmissionList(username: $username, limit: 20) {
    id title titleSlug timestamp statusDisplay
  }
  userContestRankingHistory(username: $username) {
    attended ranking rating problemsSolved totalProblems
    contest { title startTime }
  }
}
"""


def leetcode(handle):
    body = request("https://leetcode.com/graphql/",
                   {"query": QUERY, "variables": {"username": handle}})
    data = body.get("data") or {}
    if not data.get("matchedUser"):
        raise ValueError("Profile unavailable")
    rows=[]
    warnings=[]
    if data.get("recentSubmissionList") is None:
        warnings.append("LeetCode submissions unavailable.")
    if data.get("userContestRankingHistory") is None:
        warnings.append("LeetCode contest history unavailable.")
    for s in reversed(data.get("recentSubmissionList") or []):
        status=str(s["statusDisplay"]).upper().replace(" ","_")
        v=ALIASES.get(status,status)
        ts=int(s["timestamp"])
        if v not in {"OK",*VERDICTS} or ts+86400>time.time(): continue
        rows.append(dict(platform="leetcode",problem=s["titleSlug"],id=str(s["id"]),title=s["title"],
                         timestamp=ts,verdict=v,scope="unlinked"))
    if rows:
        slugs=list(dict.fromkeys(r['problem'] for r in rows))
        fields=' '.join('q%d: question(titleSlug:%s){difficulty topicTags{name}}'%(i,json.dumps(slug)) for i,slug in enumerate(slugs))
        try:
            meta=request("https://leetcode.com/graphql/",{"query":"query Details {"+fields+"}"})["data"]
            for r in rows:
                m=meta.get('q'+str(slugs.index(r['problem']))) or {}
                r.update(difficulty=m.get('difficulty'),tags=[t['name'] for t in m.get('topicTags') or []])
        except (OSError,ValueError,KeyError,TypeError,AttributeError):
            warnings.append("LeetCode difficulty and tags unavailable.")
    history = []
    for h in data.get("userContestRankingHistory") or []:
        c = h["contest"]
        if h["attended"] and c["startTime"] + 86400 < time.time():
            history.append(dict(title=c["title"], start=c["startTime"],
                                rank=h["ranking"], rating=h["rating"],
                                solved=h["problemsSolved"], total=h["totalProblems"]))
    return rows, sorted(history, key=lambda h: h["start"]), warnings


