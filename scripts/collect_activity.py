#!/usr/bin/env python3
"""Collect one month of GitHub activity for a repository as JSON.

Usage: collect_activity.py <owner/repo> <YYYY-MM>

Talks to GitHub's official Remote MCP server (read-only) using the token in
<skill-dir>/secrets/github-ro-token.txt. The `gh` CLI is never used and there is
no fallback to it. The token is never printed. Any failure stops the script with
a message saying which step failed, why, and what to do.
"""
import calendar
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request

MCP_URL = "https://api.githubcopilot.com/mcp/"
PAT_URL = "https://github.com/settings/personal-access-tokens"
SKILL_DIR = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
TOKEN_FILE = os.path.join(SKILL_DIR, "secrets", "github-ro-token.txt")
PER_PAGE = 100
MAX_PAGES = 20
REQUIRED_TOOLS = ("search_pull_requests", "pull_request_read", "search_issues", "list_releases")

_token = ""


class Fail(Exception):
    def __init__(self, step, kind, detail, fixes):
        super().__init__(step)
        self.step, self.kind, self.detail, self.fixes = step, kind, detail, fixes


def redact(text):
    text = str(text)
    if _token:
        text = text.replace(_token, "[REDACTED]")
    return re.sub(r"(github_pat_|gh[pousr]_)[A-Za-z0-9_]+", "[REDACTED]", text)[:500]


def expired_fix():
    return [
        "The Fine-Grained PAT in secrets/github-ro-token.txt appears expired or invalid.",
        f"Renew or create it at {PAT_URL} (read-only permissions, access to the target repositories).",
        "Save the new token into secrets/github-ro-token.txt and re-run.",
    ]


def read_token():
    global _token
    step = "reading the token file secrets/github-ro-token.txt"
    try:
        with open(TOKEN_FILE, encoding="utf-8") as f:
            _token = f.read().strip()
    except FileNotFoundError:
        raise Fail(step, "FileNotFoundError", "the file does not exist", [
            "Create a Fine-Grained PAT with read-only access at " + PAT_URL,
            f"Save it into {TOKEN_FILE} and re-run."])
    except OSError as e:
        raise Fail(step, type(e).__name__, e.strerror or "unreadable", [
            f"Make {TOKEN_FILE} readable by your user and re-run."])
    if not _token or re.search(r"\s", _token):
        raise Fail(step, "EmptyOrMalformedToken",
                   "the token file is empty or does not contain a single token", expired_fix())


class Mcp:
    def __init__(self):
        self.session = None
        self.next_id = 0

    def _post(self, step, payload):
        headers = {
            "Authorization": "Bearer " + _token,
            "X-MCP-Readonly": "true",
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "User-Agent": "agama-summary-skill",
        }
        if self.session:
            headers["Mcp-Session-Id"] = self.session
        req = urllib.request.Request(MCP_URL, json.dumps(payload).encode(), headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                self.session = resp.headers.get("Mcp-Session-Id") or self.session
                body = resp.read().decode("utf-8", "replace")
                ctype = resp.headers.get("Content-Type", "")
        except urllib.error.HTTPError as e:
            detail = redact(e.read().decode("utf-8", "replace"))
            if e.code == 401:
                raise Fail(step, "HTTP 401 Unauthorized", detail, expired_fix())
            if e.code == 403 and "rate limit" in detail.lower() or e.code == 429:
                raise Fail(step, f"HTTP {e.code} rate limit", detail,
                           ["Wait until the rate limit resets (see the Retry-After / reset time) and re-run."])
            if e.code == 403:
                raise Fail(step, "HTTP 403 Forbidden", detail, [
                    "The token lacks permission or access to the repository.",
                    f"Edit it at {PAT_URL}: grant read-only Pull requests, Issues and Contents "
                    "access to the target repositories, then re-run."])
            raise Fail(step, f"HTTP {e.code}", detail, ["Check https://www.githubstatus.com/ and re-run."])
        except urllib.error.URLError as e:
            raise Fail(step, "Network/TLS error", redact(e.reason), [
                f"Check your network, proxy and TLS setup and that {MCP_URL} is reachable, then re-run."])
        except TimeoutError:
            raise Fail(step, "Timeout", "no response within 60 s", ["Check your network and re-run."])
        if "id" not in payload:
            return None
        return self._parse(step, body, ctype, payload["id"])

    def _parse(self, step, body, ctype, rid):
        msgs = []
        if "text/event-stream" in ctype:
            for line in body.splitlines():
                if line.startswith("data:"):
                    try:
                        msgs.append(json.loads(line[5:].strip()))
                    except ValueError:
                        pass
        else:
            try:
                msgs.append(json.loads(body))
            except ValueError:
                pass
        for m in msgs:
            if isinstance(m, dict) and m.get("id") == rid:
                if "error" in m:
                    err = m["error"]
                    raise Fail(step, f"MCP protocol error {err.get('code')}", redact(err.get("message")),
                               ["Re-run; if it persists, report this message to the skill maintainers."])
                return m.get("result")
        raise Fail(step, "MCPProtocolError", "no valid JSON-RPC response: " + redact(body[:200]),
                   ["Re-run; if it persists, check the MCP server status."])

    def request(self, step, method, params=None):
        self.next_id += 1
        return self._post(step, {"jsonrpc": "2.0", "id": self.next_id, "method": method,
                                 "params": params or {}})

    def initialize(self):
        step = "connecting/initializing the MCP session"
        self.request(step, "initialize", {
            "protocolVersion": "2025-03-26", "capabilities": {},
            "clientInfo": {"name": "agama-summary", "version": "1"}})
        self._post(step, {"jsonrpc": "2.0", "method": "notifications/initialized"})
        tools = {t["name"] for t in self.request(step, "tools/list").get("tools", [])}
        missing = [t for t in REQUIRED_TOOLS if t not in tools]
        if missing:
            raise Fail(step, "MissingTools", "the MCP server does not offer: " + ", ".join(missing), [
                "The server's tool set may have changed; update scripts/collect_activity.py."])

    def call(self, step, tool, args):
        res = self.request(step, "tools/call", {"name": tool, "arguments": args})
        text = "".join(c.get("text", "") for c in res.get("content", []) if c.get("type") == "text")
        if res.get("isError"):
            low = text.lower()
            if "bad credentials" in low or "unauthorized" in low or "401" in low:
                raise Fail(step, "MCP tool error (authentication)", redact(text), expired_fix())
            if "rate limit" in low:
                raise Fail(step, "MCP tool error (rate limit)", redact(text),
                           ["Wait for the rate limit to reset and re-run."])
            if "403" in low or "forbidden" in low or "not found" in low or "resource not accessible" in low:
                raise Fail(step, "MCP tool error (permission/scope)", redact(text), [
                    f"Check the token's repository access and read-only permissions at {PAT_URL}, then re-run."])
            raise Fail(step, f"MCP tool error ({tool})", redact(text), ["Re-run; check the arguments and repository name."])
        try:
            return json.loads(text)
        except ValueError:
            raise Fail(step, "MCPProtocolError", f"{tool} returned non-JSON output: " + redact(text[:200]),
                       ["Re-run; if it persists, the server's output format may have changed."])


def search_all(mcp, step, tool, query):
    items = []
    for page in range(1, MAX_PAGES + 1):
        data = mcp.call(f"{step} (page {page})", tool,
                        {"query": query, "perPage": PER_PAGE, "page": page})
        if isinstance(data, list):
            batch, total = data, None
        else:
            batch, total = data.get("items"), data.get("total_count")
        if batch is None:
            raise Fail(step, "PaginationError", f"unexpected response shape on page {page}",
                       ["Re-run; the server's output format may have changed."])
        if data.get("incomplete_results") if isinstance(data, dict) else False:
            raise Fail(step, "IncompleteResults", f"GitHub reported incomplete search results on page {page}",
                       ["Re-run in a few minutes."])
        items += batch
        if len(batch) < PER_PAGE or (total is not None and len(items) >= total):
            if total is not None and len(items) < total:
                raise Fail(step, "PaginationError", f"got {len(items)} of {total} items", ["Re-run."])
            return items
    raise Fail(step, "PaginationError", f"more than {MAX_PAGES * PER_PAGE} results; refusing to continue "
               "with incomplete data", ["Narrow the scope or raise MAX_PAGES in the script."])


def main():
    if len(sys.argv) != 3 or not re.fullmatch(r"[\w.-]+/[\w.-]+", sys.argv[1]) \
            or not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", sys.argv[2]):
        print(f"Usage: {sys.argv[0]} <owner/repo> <YYYY-MM>", file=sys.stderr)
        return 2
    repo, month = sys.argv[1:]
    owner, name = repo.split("/")
    year, mon = map(int, month.split("-"))
    start = f"{month}-01"
    end = f"{month}-{calendar.monthrange(year, mon)[1]:02d}"
    rng = f"{start}..{end}"

    read_token()
    mcp = Mcp()
    mcp.initialize()

    prs = []
    for it in search_all(mcp, "listing merged pull requests", "search_pull_requests",
                         f"repo:{repo} is:pr is:merged merged:{rng}"):
        n = it["number"]
        pr = mcp.call(f"fetching pull request #{n}", "pull_request_read",
                      {"method": "get", "owner": owner, "repo": name, "pullNumber": n})
        prs.append({
            "number": n, "title": it.get("title"), "url": it.get("html_url") or pr.get("html_url"),
            "author": {"login": (it.get("user") or {}).get("login")},
            "labels": [{"name": l["name"]} for l in it.get("labels") or []],
            "mergedAt": pr.get("merged_at"), "body": it.get("body") or "",
            "baseRefName": (pr.get("base") or {}).get("ref"),
            "headRefName": (pr.get("head") or {}).get("ref"),
        })
    bad = [p["number"] for p in prs if not p["baseRefName"] or not p["headRefName"]]
    if bad:
        raise Fail("fetching pull request details", "IncompleteData",
                   f"no branch information for PRs {bad}", ["Re-run; check token access to the repository."])
    try:
        classified = json.loads(subprocess.run(
            ["jq", "-f", os.path.join(SKILL_DIR, "scripts", "classify_prs.jq")],
            input=json.dumps(prs), capture_output=True, text=True, check=True).stdout)
    except (OSError, subprocess.CalledProcessError) as e:
        raise Fail("classifying pull requests with jq", type(e).__name__, redact(getattr(e, "stderr", e)),
                   ["Install jq and re-run."])

    issues = [{
        "number": i["number"], "title": i.get("title"), "url": i.get("html_url"),
        "author": {"login": (i.get("user") or {}).get("login")},
        "labels": [{"name": l["name"]} for l in i.get("labels") or []],
        "state": (i.get("state") or "").upper(), "createdAt": i.get("created_at"),
    } for i in search_all(mcp, "listing issues", "search_issues",
                          f"repo:{repo} is:issue created:{rng}")]

    releases = []
    for page in range(1, MAX_PAGES + 1):
        batch = mcp.call(f"listing releases (page {page})", "list_releases",
                         {"owner": owner, "repo": name, "perPage": PER_PAGE, "page": page})
        if not isinstance(batch, list):
            raise Fail("listing releases", "PaginationError", "unexpected response shape", ["Re-run."])
        releases += [{"tagName": r.get("tag_name"), "name": r.get("name"), "publishedAt": r.get("published_at")}
                     for r in batch if start <= (r.get("published_at") or "")[:10] <= end]
        oldest = (batch[-1].get("published_at") or "")[:10] if batch else ""
        if len(batch) < PER_PAGE or (oldest and oldest < start):
            break

    json.dump({"repo": repo, "month": month, "merged_prs": classified,
               "issues": issues, "releases": releases}, sys.stdout, indent=2)
    print()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Fail as f:
        print(f"ERROR while {f.step}\n  Type: {f.kind}\n  Details: {f.detail}\n  What to do:", file=sys.stderr)
        for s in f.fixes:
            print(f"   - {s}", file=sys.stderr)
        print("  No data was produced. Do not use `gh` as a workaround.", file=sys.stderr)
        sys.exit(1)
