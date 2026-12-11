"""Validate and apply a generated patch in the isolated GitHub Actions job."""

import argparse
import ast
import json
import re
import subprocess
from pathlib import Path

ALLOWED_PATHS = {"src/uplift/model.py", "src/uplift/losses.py"}
BLOCKED_ADDITIONS = re.compile(
    r"\b(import\s+(os|sys|subprocess|socket|requests|httpx|urllib|pickle|pathlib)|"
    r"from\s+(os|sys|subprocess|socket|requests|httpx|urllib|pickle|pathlib)\b|"
    r"eval\s*\(|exec\s*\(|__import__\s*\(|os\.system\s*\(|open\s*\()"
)


def _patch_paths(patch: str) -> set[str]:
    paths: set[str] = set()
    diff_headers = re.findall(r"^diff --git a/(\S+) b/(\S+)$", patch, flags=re.MULTILINE)
    if not diff_headers or not patch.lstrip().startswith("diff --git "):
        raise ValueError("Patch must use standard git diff headers")
    for left, right in diff_headers:
        if left != right:
            raise ValueError("Renames and new files are not allowed")
        paths.add(left)
    for line in patch.splitlines():
        if line.startswith(("--- ", "+++ ")):
            path = line[4:].split("\t", 1)[0]
            if path == "/dev/null":
                raise ValueError("Adding or deleting files is not allowed")
            normalized = path[2:] if path.startswith(("a/", "b/")) else ""
            if normalized not in ALLOWED_PATHS:
                raise ValueError(f"Patch header path is outside the allowlist: {path}")
    return paths


def _added_source(patch: str) -> str:
    return "\n".join(
        line[1:]
        for line in patch.splitlines()
        if line.startswith("+") and not line.startswith("+++")
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact-dir", default=".uplift-artifacts")
    args = parser.parse_args()

    root = Path(args.artifact_dir)
    record_path = root / "candidate.json"
    if not record_path.exists():
        print("No research artifact found; skipping")
        return 0

    record = json.loads(record_path.read_text(encoding="utf-8"))
    proposal = record.get("proposal")
    if not isinstance(proposal, dict) or not proposal.get("patch"):
        print(f"No code proposal: {record.get('status', 'unknown')}")
        return 0

    patch = str(proposal["patch"])
    paths = _patch_paths(patch)
    if not paths or not paths.issubset(ALLOWED_PATHS):
        raise ValueError(f"Patch includes paths outside the allowlist: {sorted(paths - ALLOWED_PATHS)}")
    if BLOCKED_ADDITIONS.search(_added_source(patch)):
        raise ValueError("Patch contains a blocked import or dynamic/system operation")

    patch_path = root / "candidate.patch"
    patch_path.write_text(patch, encoding="utf-8")
    subprocess.run(["git", "apply", "--check", "--whitespace=error", str(patch_path)], check=True)
    subprocess.run(["git", "apply", "--whitespace=error", str(patch_path)], check=True)

    for relative_path in paths:
        ast.parse(Path(relative_path).read_text(encoding="utf-8"), filename=relative_path)

    body = [
        "## Paper",
        f"[{proposal.get('title', 'Untitled')}]({proposal.get('url', '')})",
        "",
        "## Innovation claimed by the paper",
        proposal.get("innovation", ""),
        "",
        "## Method mechanism",
        proposal.get("mechanism", ""),
        "",
        "## Evidence from the paper text",
        f"> {proposal.get('evidence_quote', '')}",
        "",
        f"Analysis source: `{proposal.get('analysis_basis', 'unknown')}`",
        "",
        "## Fit to this project",
        proposal.get("fit_reason", ""),
        "",
        "## Assumptions and limitations",
        "### Assumptions",
        "\n".join(f"- {item}" for item in proposal.get("assumptions", [])),
        "### Limitations",
        "\n".join(f"- {item}" for item in proposal.get("limitations", [])),
        f"Analysis confidence: {proposal.get('confidence', 'unknown')}",
        "",
        "## Proposed change",
        proposal.get("candidate_change", ""),
        proposal.get("rationale", ""),
        "",
        "## Validation status",
        "Generated as a candidate patch; only path and Python syntax checks have run. No training or uplift benchmark has been run. Human review is required before merge.",
    ]
    (root / "pr-body.md").write_text("\n".join(body) + "\n", encoding="utf-8")
    print("Candidate patch applied and passed path/syntax checks")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
