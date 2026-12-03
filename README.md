# agama-summary.ai

A Claude Code skill for writing monthly summaries of
[Agama](https://github.com/agama-project/agama) development with AI (Hack Week project).

## Layout

```
SKILL.md                         Skill definition and workflow
scripts/collect_activity.py      Fetches (via GitHub's read-only Remote MCP server) merged PRs, issues and releases for a month
scripts/classify_prs.jq          Tags each PR with its release stream
references/branches.md           Branches, release streams and current versions
references/summary-guidelines.md Style and audience guidelines
templates/monthly-summary.md     Output template
secrets/                         GitHub token goes here (contents ignored by git)
examples/                        Example summaries
summaries/                       Generated summaries (ignored by git)
```

## Installation

```bash
ln -s "$PWD" ~/.claude/skills/
```

Requirements: `python3`, `jq`, and a GitHub token (see below). The `gh` CLI is not used.

## GitHub token

The skill reads GitHub data through GitHub's Remote MCP server
(`https://api.githubcopilot.com/mcp/`) in read-only mode. It needs a read-only
Fine-Grained Personal Access Token (PAT).

### Create the token

1. Open <https://github.com/settings/personal-access-tokens> and choose
   **Generate new token** (Fine-grained token).
2. Give it a name and an expiration date.
3. Under **Repository access**, select the repositories to summarize (for example
   `agama-project/agama`), or **Public repositories** if that is enough.
4. Under **Permissions → Repository permissions**, grant **read-only** access to
   *Contents*, *Issues*, *Pull requests* and *Metadata*. Grant nothing with write access.
5. Click **Generate token** and copy it. GitHub shows it only once.

### Place the token

Save the token, and nothing else, in this file inside the skill directory:

```
secrets/github-ro-token.txt
```

For example:

```bash
install -m 600 /dev/null secrets/github-ro-token.txt
cat > secrets/github-ro-token.txt   # paste the token, press Enter, then Ctrl+D
```

The path and file name are fixed; the skill does not look anywhere else. Surrounding
whitespace and newlines are ignored. Git ignores everything in `secrets/` except its
`.gitignore`, so the token is never committed. The skill never prints it.

### Expired or invalid token

If the token is missing, empty, expired, or rejected (HTTP 401), the skill stops and says
the PAT appears expired or invalid. Renew or create a token at the same URL, overwrite
`secrets/github-ro-token.txt`, and run the skill again.

## Usage

In Claude Code, ask for something like *"Create the Agama summary for November 2026"*.
