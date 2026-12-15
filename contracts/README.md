---
summary: Cross-repo contracts — path-scoped Claude rules linked into each workspace's .claude/rules
type: index
status: current
updated: 2026-12-15
---
# contracts/

Interfaces that more than one repo depends on (API payloads, config keys, wire formats). Each `<name>.md` is linked by
`install/install.sh` into the workspace's `.claude/rules/gg-<name>.md`. Add a `paths:` list in its front matter so
Claude Code loads it only when matching files are touched.

(no contracts yet)
