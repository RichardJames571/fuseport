#!/usr/bin/env python3
"""Post new RecompLauncher comments and player reports to a Discord webhook.

Run by .github/workflows/notify.yml on a schedule. Reads only public pages.
The webhook URL comes from the DISCORD_WEBHOOK environment variable (a
repository secret); it is never stored in the repository.

State (ids already posted) lives in a JSON file kept between runs by the
workflow's cache. On the very first run everything is marked as seen and
nothing is posted, so the channel isn't flooded with old messages.
"""
import json
import os
import sys
import time
import urllib.request

SITE = "https://recomplauncher.com"
GAME = "fuseport"
PAGE = f"{SITE}/game/{GAME}"
COMMENTS = f"{SITE}/api/comments.php?game=pc%3A{GAME}&sort=newest"
REPORTS = f"{SITE}/api/play.php?a=list&kind=pc&id={GAME}&sort=newest"
STATE = os.environ.get("NOTIFY_STATE", ".notify-state/seen.json")
DEV_NAME = "RichardJames571"  # our own replies are not announced
UA = "fuseport-notify/1.0 (+https://github.com/RichardJames571/fuseport)"


def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def clip(text, n=900):
    text = (text or "").strip()
    return text if len(text) <= n else text[: n - 1] + "…"


def flatten(comments, parent=None):
    for c in comments or []:
        yield c, parent
        yield from flatten(c.get("replies"), c)


def collect():
    events = []
    data = get_json(COMMENTS)
    for c, parent in flatten(data.get("comments")):
        if c.get("removed"):
            continue
        kind = "reply" if parent else "comment"
        title = f"New RecompLauncher {kind} from {c.get('user') or 'anonymous'} (Comments section)"
        desc = clip(c.get("body"))
        if parent:
            desc += f"\n\n> in reply to {parent.get('user') or 'anonymous'}: {clip(parent.get('body'), 150)}"
        events.append({
            "key": f"c{c['id']}",
            "mine": c.get("user") == DEV_NAME,
            "embed": {"title": title, "url": PAGE, "description": desc,
                      "timestamp": c.get("created"), "color": 0x5865F2},
        })
    data = get_json(REPORTS)
    colors = {"runs": 0x2ECC71, "issues": 0xF1C40F, "broken": 0xE74C3C}
    for r in data.get("items") or []:
        verdict = r.get("verdict") or "?"
        fields = [{"name": "Verdict", "value": verdict, "inline": True},
                  {"name": "Version", "value": r.get("version") or "?", "inline": True},
                  {"name": "System", "value": (r.get("sys") or "?") + (" (Proton)" if r.get("proton") else ""), "inline": True}]
        if r.get("specs"):
            fields.append({"name": "Specs", "value": clip(r["specs"], 300)})
        if r.get("problems"):
            fields.append({"name": "Problems", "value": clip(", ".join(map(str, r["problems"])), 300)})
        events.append({
            "key": f"r{r['id']}",
            "mine": False,
            "embed": {"title": f"New player report: {verdict} (from {r.get('user') or 'anonymous'}), see the Player reports tab",
                      "url": PAGE, "description": clip(r.get("note")) or "(no note)",
                      "fields": fields, "timestamp": r.get("when"),
                      "color": colors.get(verdict, 0x95A5A6)},
        })
        for rep in r.get("replies") or []:
            if isinstance(rep, dict) and rep.get("id") is not None:
                who = rep.get("name") or rep.get("user") or "anonymous"
                events.append({
                    "key": f"rr{rep['id']}",
                    "mine": bool(rep.get("dev")) or who == DEV_NAME,
                    "embed": {"title": f"Reply from {who} on a player report (Player reports tab)",
                              "url": PAGE,
                              "description": clip(rep.get("text") or rep.get("body"))
                              + f"\n\n> on {r.get('user') or 'an anonymous'} report: {clip(r.get('note'), 150)}",
                              "timestamp": rep.get("when"), "color": 0x5865F2},
                })
    return events


def post(webhook, embeds):
    body = json.dumps({"username": "fuseport", "embeds": embeds}).encode()
    for attempt in range(5):
        req = urllib.request.Request(webhook, data=body, method="POST",
                                     headers={"Content-Type": "application/json", "User-Agent": UA})
        try:
            urllib.request.urlopen(req, timeout=30).close()
            return
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(float(e.headers.get("Retry-After", "2")) + 0.5)
                continue
            raise
    raise RuntimeError("Discord kept rate-limiting")


def main():
    webhook = os.environ.get("DISCORD_WEBHOOK", "").strip()
    if not webhook:
        print("DISCORD_WEBHOOK is not set; nothing to do.")
        return 0
    if os.environ.get("NOTIFY_TEST") == "true":
        post(webhook, [{"title": "fuseport alerts are connected",
                        "description": "New RecompLauncher comments and player reports will show up here.",
                        "url": PAGE, "color": 0x2ECC71}])
    try:
        with open(STATE) as f:
            seen = set(json.load(f))
        first_run = False
    except (OSError, ValueError):
        seen, first_run = set(), True

    events = collect()
    new = [e for e in events if e["key"] not in seen]
    to_post = [] if first_run else [e["embed"] for e in reversed(new) if not e["mine"]]
    for i in range(0, len(to_post), 10):  # Discord allows 10 embeds per message
        post(webhook, to_post[i:i + 10])
    seen.update(e["key"] for e in new)

    os.makedirs(os.path.dirname(STATE) or ".", exist_ok=True)
    with open(STATE, "w") as f:
        json.dump(sorted(seen), f)
    print(f"{len(events)} items, {len(new)} new, {len(to_post)} posted"
          + (" (first run: marked all as seen)" if first_run else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
