# agama-summary.ai

A Claude Code skill for writing monthly summaries of
[Agama](https://github.com/agama-project/agama) development with AI (Hack Week project).

## Layout

```
SKILL.md                         Skill definition and workflow
scripts/collect_activity.sh      Fetches merged PRs, issues and releases for a month
scripts/classify_prs.jq          Tags each PR with its release stream
references/branches.md           Branches, release streams and current versions
references/summary-guidelines.md Style and audience guidelines
templates/monthly-summary.md     Output template
examples/                        Example summaries
summaries/                       Generated summaries (ignored by git)
```

## Installation

```bash
ln -s "$PWD" ~/.claude/skills/agama-summary
```

Requirements: [`gh`](https://cli.github.com/) (authenticated) and `jq`.

## Usage

In Claude Code, ask for something like *"Create the Agama summary for November 2026"*.
