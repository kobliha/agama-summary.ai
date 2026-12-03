# Branches and Release Streams

Agama develops on one branch and maintains released products on others. Every merged
PR belongs to one **release stream**, based on the branch it was merged **into**
(its base branch). `scripts/collect_activity.sh` sets this as `.branch.stream` on
each PR using [scripts/classify_prs.jq](../scripts/classify_prs.jq). Keep that file
and this document in sync.

## Current versions

Update this table when a product version is released or a new one starts.

| Branch                         | Product                    | Stream      |
|--------------------------------|----------------------------|-------------|
| `master`                       | SLES 16.2 (in development) | development |
| branches with `16.1`           | SLES 16.1                  | maintenance |
| `SLE-16`, branches with `16.0` | SLES 16.0                  | maintenance |

## Rules

1. **`master` → development.** `master` holds finished development for the next
   release. The table above says which product version that is. When it is released,
   it gets a maintenance branch and `master` moves on to the next version.
2. **A branch that names a released version → maintenance.** Any branch whose name
   contains a product version, such as `16.0` (including `SLE-16`) or `16.1`, maintains that SLES version.
   The same applies to future versions (`16.2`, `16.3`, `17.x`, ...). Only versions
   with a major of 16 or higher count, so `rust-1.80` is not a product branch.
3. **Exception: Common Criteria on 16.0 → "Support for Common Criteria in SLES 16.0".** A PR merged into a
   `16.0` branch that mentions Common Criteria (CC) is new development delivered to
   SLES 16.0 through a Quarterly Update, not maintenance. The script flags these
   with `.branch.cc_match`. It looks for "Common Criteria" in any case, or "CC" as an
   upper-case word, in the title, body, labels, and source branch. Check each flagged
   PR: a stray "CC" in the body may not mean Common Criteria.
4. **Any other branch → feature.** Other branches are for developing one feature.
   They are merged into `master`, or into a maintenance branch when the feature is
   for a released product. A PR merged into a feature branch is not shipped yet.

## How to use streams in the summary

- Report each stream in its own section; see
  [templates/monthly-summary.md](../templates/monthly-summary.md). Use the product
  names from the table, e.g. "SLES 16.1 maintenance".
- **Same change on several branches.** Fixes are often merged into a maintenance
  branch and `master`, or into several maintenance branches. Mention the change once,
  in the stream where it matters most to users, and list all its PRs and products:
  "Fixed X (SLES 16.0, 16.1 and 16.2: #1, #2, #3)".
- **Feature-branch PRs.** Don't list them on their own. If the feature branch was
  merged into `master` or a maintenance branch this month, describe the feature once
  and link its PRs. If not, mention the feature at most as work in progress.
- If a branch doesn't fit these rules, say so in the summary or ask the user. Don't
  guess the stream.
