"""Runs on GitHub twice an hour (.github/workflows/library-auto-add.yml) over every open pull request that only adds or
changes lap files in references/: each lap is checked with SimCoach's own rules (library_submission_problem: a complete, clean,
believable lap, faster than the library's lap for that sim / track / car). Every lap goes out to every SimCoach,
so a lap is only written into the library when a person vouches for it:
* the submitter is the owner, a collaborator, or listed in the LIBRARY_TRUSTED repository variable
  (comma-separated GitHub logins), or
* the lap passed every check above and LIBRARY_AUTO_APPROVE is not switched off (the default): it is added without
  waiting for a person. Set the repository variable LIBRARY_AUTO_APPROVE to "false" to go back to approval.
* or the owner approves the pull request by adding the "library-approved" label (only people with triage or write
  access can add labels). The approval covers the commit named in this script's own note, and only when the label
  was added after that note: a pull request that changes afterwards is checked and has to be approved again.
With auto-approve off, good laps wait: the pull request gets a "library-review" label and a note, and stays open. Laps are
written as SimCoach's own canonical JSON (share_payload), never as the submitted bytes, so nothing but lap data
gets in. The pull request is then closed with a note saying what was added and what wasn't, and why.

Pull requests that touch anything else are left alone for the owner. The submitted files are only read as data:
no code from the pull request is run.

Needs GITHUB_TOKEN (contents + pull requests write) and GITHUB_REPOSITORY, as Actions provides.
GITHUB_API_URL can point it at a stand-in server (tests)."""
import base64
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(REPO_DIR, "tools", "tests"))
from _common import load  # noqa: E402

sc = load()
API = os.environ.get("GITHUB_API_URL", "https://api.github.com").rstrip("/")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
REPO = os.environ["GITHUB_REPOSITORY"]
LAP_PATH = re.compile(r"references/([A-Za-z0-9_.-]+\.json)")
LIMIT = 3_000_000
APPROVED, WAITING = "library-approved", "library-review"
TRUSTED_ROLES = ("OWNER", "MEMBER", "COLLABORATOR")
BOT = "github-actions[bot]"         # who this script's own notes are from
MARK = "<!-- simcoach-checked:{} -->"


class HTTPFail(Exception):
    def __init__(self, code, msg):
        super().__init__(f"{code} {msg}")
        self.code = code


def call(method, path, body=None, raw=False):
    req = urllib.request.Request(API + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f"Bearer {TOKEN}", "User-Agent": "SimCoach-library-check",
                                          "Accept": "application/vnd.github.raw" if raw else "application/vnd.github+json",
                                          "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            data = r.read(LIMIT + 1)
    except urllib.error.HTTPError as e:
        raise HTTPFail(e.code, e.reason) from None
    if raw:
        return data
    return json.loads(data.decode("utf-8")) if data.strip() else {}


def trusted(pr):
    who = ((pr.get("user") or {}).get("login") or "").lower()
    extra = {x.strip().lower() for x in os.environ.get("LIBRARY_TRUSTED", "").split(",") if x.strip()}
    return pr.get("author_association") in TRUSTED_ROLES or (who and who in extra)


def pages(path):
    """Every item of a listing, 100 at a time."""
    out, n = [], 1
    while n <= 50:
        got = call("GET", f"{path}{'&' if '?' in path else '?'}per_page=100&page={n}")
        out += got
        if len(got) < 100:
            break
        n += 1
    return out


def approval(number, pr):
    """(when this script last said the pull request's present commit is waiting, that commit if the owner has
    approved it since). Only the script's own notes count: anybody can write a comment that looks like one."""
    sha = (pr.get("head") or {}).get("sha")
    notes = [c["created_at"] for c in pages(f"/repos/{REPO}/issues/{number}/comments")
             if (c.get("user") or {}).get("login") == BOT and MARK.format(sha) in (c.get("body") or "")]
    if not notes:
        return None, None
    labelled = [e["created_at"] for e in pages(f"/repos/{REPO}/issues/{number}/events")
                if e.get("event") == "labeled" and (e.get("label") or {}).get("name") == APPROVED]
    has = any(x.get("name") == APPROVED for x in pr.get("labels") or [])
    return max(notes), sha if has and labelled and max(labelled) > max(notes) else None


def sweep():
    """Check every open pull request. One that goes wrong doesn't stop the others. Returns how many went wrong."""
    failed = 0
    for pr in pages(f"/repos/{REPO}/pulls?state=open"):
        number = pr["number"]
        try:
            print(f"#{number}:", end=" ")
            files = call("GET", f"/repos/{REPO}/pulls/{number}/files?per_page=100")
            if not files or not all(LAP_PATH.fullmatch(f.get("filename", "")) for f in files):
                print("not a lap submission: left for the owner")
                continue
            told, approved = approval(number, pr)
            if told and not approved and not auto_approve() and not trusted(pr):
                print("still waiting for the owner")
                continue
            review(number, approved_sha=approved)
        except Exception as e:
            failed += 1
            print(f"failed: {type(e).__name__}: {e}")
    return failed


def auto_approve():
    return os.environ.get("LIBRARY_AUTO_APPROVE", "").strip().lower() not in ("false", "0", "no", "off")


def review(number, approved_sha=None):
    """approved_sha: the head commit the owner approved (see approval), or None."""
    pr = call("GET", f"/repos/{REPO}/pulls/{number}")
    if pr.get("state") != "open":
        print("closed already")
        return "skipped"
    files = call("GET", f"/repos/{REPO}/pulls/{number}/files?per_page=100")
    if not files or not all(LAP_PATH.fullmatch(f.get("filename", "")) for f in files):
        print("not a lap submission: left for the owner")
        return "skipped"
    head_repo = ((pr.get("head") or {}).get("repo") or {}).get("full_name")
    head_sha = (pr.get("head") or {}).get("sha")
    if approved_sha and approved_sha != head_sha:
        print("the pull request changed after it was approved: waiting for a new approval")
        approved_sha = None
    write = bool(approved_sha) or trusted(pr) or auto_approve()     # every lap below still has to pass the checks first
    waiting = []
    base = (pr.get("base") or {}).get("ref") or "main"
    who = (pr.get("user") or {}).get("login") or "a SimCoach driver"
    added, refused = [], []
    for f in files:
        path = f["filename"]
        name = LAP_PATH.fullmatch(path).group(1)
        try:
            if f.get("status") not in ("added", "modified"):
                raise ValueError("only adding or replacing laps is allowed")
            if not head_repo:
                raise ValueError("the submitted copy is gone")
            data = call("GET", f"/repos/{head_repo}/contents/{path}?ref={head_sha}", raw=True)
            if len(data) > LIMIT:
                raise ValueError("over 3 MB")
            d = json.loads(data.decode("utf-8"))
            try:
                cur_meta = call("GET", f"/repos/{REPO}/contents/{path}?ref={base}")
                current = json.loads(call("GET", f"/repos/{REPO}/contents/{path}?ref={base}", raw=True).decode("utf-8"))
            except HTTPFail as e:
                if e.code != 404:
                    raise
                cur_meta, current = {}, None
            k, prob = d.get("key"), None
            if current is None or sc.share_payload(d) != sc.share_payload(current):   # the same lap: an earlier run put it in
                prob = sc.library_submission_problem(d, name, current)
            if prob:
                raise ValueError(prob)
            when = sc.fmt_time(d['best_time']).replace(' ', ':')
            if current is not None and sc.share_payload(d) == sc.share_payload(current):
                added.append(f"{k[0]} · {k[1]} · {k[2]} ({when})")
                continue
            if not write:
                waiting.append(f"{k[0]} · {k[1]} · {k[2]} ({when})")
                continue
            data = sc.share_payload(d)              # canonical lap data only, never the submitted bytes
            put = {"message": f"Library lap: {k[0]} / {k[1]} / {k[2]} {sc.fmt_time(d['best_time']).replace(' ', ':')} (from {who}, #{number})",
                   "content": base64.b64encode(data).decode("ascii"), "branch": base}
            if cur_meta.get("sha"):
                put["sha"] = cur_meta["sha"]
            for attempt in range(4):                 # another lap landing at the same moment: try again
                try:
                    call("PUT", f"/repos/{REPO}/contents/{path}", put)
                    break
                except HTTPFail as e:
                    if e.code != 409 or attempt == 3:
                        raise
                    time.sleep(3)
            added.append(f"{k[0]} · {k[1]} · {k[2]} ({sc.fmt_time(d['best_time']).replace(' ', ':')})")
        except (HTTPFail, OSError) as e:
            if not isinstance(e, HTTPFail) or e.code >= 500 or e.code in (401, 403, 409, 429):
                raise                                # GitHub's trouble, not the lap's: left open for the next run
            refused.append(f"{name}: {e}")
        except Exception as e:
            refused.append(f"{name}: {e}")
    lines = []
    if waiting:
        lines.append("These laps passed SimCoach's checks and are waiting for the owner to approve them (add the "
                     f"`{APPROVED}` label, or take it off and add it again if it's already there):")
        lines += [f"- {w}" for w in waiting]
    if added:
        lines.append("Added to the SimCoach library, thanks! Every SimCoach picks it up at its next library check:")
        lines += [f"- {a}" for a in added]
    if refused:
        lines.append("Not added:")
        lines += [f"- {r}" for r in refused]
    note = "\n".join(lines) + (("\n\n" + MARK.format(head_sha)) if waiting else "")
    call("POST", f"/repos/{REPO}/issues/{number}/comments", {"body": note})
    print("\n".join(lines))
    if waiting:
        call("POST", f"/repos/{REPO}/issues/{number}/labels", {"labels": [WAITING]})
        return "waiting"
    call("PATCH", f"/repos/{REPO}/pulls/{number}", {"state": "closed"})
    return "added" if added and not refused else "partly" if added else "refused"


if __name__ == "__main__":
    sys.exit(1 if sweep() else 0)
