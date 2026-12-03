# Add a "branch" object to every merged PR, saying which release stream it belongs to.
# Rules are documented in references/branches.md; keep both in sync.
#
# Input:  array of PRs from collect_activity.py (with baseRefName, headRefName)
# Output: the same array, each PR with
#   .branch = {base, head, stream, product_version, cc_match}
#   stream: "development"      merged to master (next release)
#           "maintenance"      merged to a branch naming a released version, e.g. 16.0
#           "Support for Common Criteria in SLES 16.0" maintenance branch, but the PR mentions Common Criteria
#           "feature"          merged to any other branch (intermediate feature work)

# Product version named in a branch, e.g. "SLE-16.0" -> "16.0", "SLE-16" -> "16.0".
# Only majors >= 16 count, so tool versions such as "rust-1.80" are not mistaken for products.
def product_version:
  ([scan("(?<![0-9.])[0-9]+\\.[0-9]+(?![0-9])")
    | select((split(".")[0] | tonumber) >= 16)]
   | first)
  // ([capture("(?:^|[^a-z0-9])sle(?:s)?-(?<major>[0-9]+)(?![0-9.])"; "i")
      | select((.major | tonumber) >= 16)
      | "\(.major).0"]
     | first);

# The PR mentions Common Criteria ("Common Criteria" in any case, or "CC" as an
# upper-case word) in its title, labels, body, or source branch.
def cc_match:
  ([.title, (.body // ""), .headRefName, (.labels[]?.name)] | join("\n")) as $text
  | ($text | test("common[ _-]?criteria"; "i"))
    or ($text | test("(?<![A-Za-z0-9])CC(?![A-Za-z0-9])"))
    or (.headRefName | test("(^|[^A-Za-z0-9])cc([^A-Za-z0-9]|$)"; "i"));

map(
  (.baseRefName | product_version) as $v
  | cc_match as $cc
  | .branch = {
      base: .baseRefName,
      head: .headRefName,
      product_version: $v,
      cc_match: $cc,
      stream: (
        if .baseRefName == "master" then "development"
        elif $v == "16.0" and $cc then "Support for Common Criteria in SLES 16.0"
        elif $v != null then "maintenance"
        else "feature"
        end)
    }
)
