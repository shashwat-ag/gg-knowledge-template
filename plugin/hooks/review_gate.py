#!/usr/bin/env python3
"""Stop hook: before a checkpoint claim reaches the user, require an opposition review.

Reads the Stop hook JSON on stdin. If `last_assistant_message` contains a checkpoint claim (root cause / CONFIRMED /
absence claim / proposed production change / push or PR verdict) and no review marker `[reviewed:` , it blocks the stop with
a reason that tells Claude to run the opposition-reviewer first. Per-session cap (default 8 blocks) and never blocks
twice for the same message. `GG_REVIEW=off` disables it for a session.
"""
import hashlib, json, os, re, sys

CAP = int(os.environ.get("GG_REVIEW_CAP", "8"))
PATTERNS = [
    ("root-cause", r"\broot cause\b(?! (?:is )?(?:unknown|not (?:yet )?(?:found|known|confirmed)))"),
    ("confirmed", r"\bCONFIRMED\b"),
    ("absence", r"\b(?:the (?:code|service|app|api|system) )?(?:does not|doesn't|never|nowhere)\b.{0,60}\b(?:call|use|read|write|handle|send|set|exist)"),
    ("prod-change", r"\b(?:restart|stop|recreate|redeploy|docker compose up|systemctl (?:restart|stop)|reboot|kubectl (?:apply|delete|rollout)|terraform apply)\b.{0,80}\b(?:on|in|for) (?:the )?(?:prod|production|staging|server|cluster|host|\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})\b"),
    ("push", r"\b(?:git push|docker push|gh pr create|gh pr review|approve the PR|LGTM)\b"),
]


def main():
    if os.environ.get("GG_REVIEW", "on") == "off":
        return 0
    d = json.load(sys.stdin)
    msg = d.get("last_assistant_message") or ""
    if len(msg) < int(os.environ.get("GG_REVIEW_MIN_CHARS", "400")) or "[reviewed:" in msg or d.get("stop_hook_active"):
        return 0
    hits = [name for name, pat in PATTERNS if re.search(pat, msg, re.I if name != "confirmed" else 0)]
    if not hits:
        return 0
    sid = d.get("session_id", "nosession")
    state = os.path.join(os.environ.get("TMPDIR", "/tmp"), f"gg-review-{sid}.json")
    st = json.load(open(state)) if os.path.exists(state) else {"blocks": 0, "seen": []}
    h = hashlib.sha1(msg.encode()).hexdigest()[:12]
    if st["blocks"] >= CAP or h in st["seen"]:
        return 0
    st["blocks"] += 1; st["seen"].append(h)
    json.dump(st, open(state, "w"))
    print(json.dumps({"decision": "block", "reason":
        f"Checkpoint claim detected ({', '.join(hits)}). Before this reaches the user, run the opposition-reviewer agent "
        "with the user's request verbatim and a claim card (claim, label, evidence pointers, tests + why they "
        "discriminate, alternatives ruled out, what would falsify it). Answer each objection with a check you ran, "
        "evidence, or a downgrade; then reply with a line `[reviewed: N objections, M resolved]`."}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
