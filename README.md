# Codex skill: priority-encoder-evidence-audit

A standalone, repo-discoverable Codex skill to compare explicit valid/index observations to stateless LSB/MSB priority-encoder expectations. Designed for synthetic verification fixtures or supplied observations; it does not simulate RTL or perform hardware validation.

## Use in this repository

From the repository root, invoke `$priority-encoder-evidence-audit` in Codex. The skill is under `.agents/skills`, the documented repo skill directory. See [official skill guidance](https://learn.chatgpt.com/docs/build-skills).

## Install into another local repository (POSIX shell)

Review the skill and scripts first. From this repository root, substitute an existing target repository directory:

```sh
SRC="$PWD/.agents/skills/priority-encoder-evidence-audit"
TARGET="/absolute/path/to/target/repository"
DEST="$TARGET/.agents/skills/priority-encoder-evidence-audit"
test -d "$TARGET" && mkdir -p "$TARGET/.agents/skills" &&
  test ! -e "$DEST" && test ! -L "$DEST" &&
  cp -R "$SRC" "$DEST"
```

The guard refuses an existing destination, including a dangling symlink. Run Codex in the target repository for discovery. The folder is self-contained; no runtime installation is needed for the helper besides Python 3.

## Offline demonstration

```sh
S=.agents/skills/priority-encoder-evidence-audit
python3 "$S/scripts/audit.py" "$S/examples/mixed.json"
python3 -m unittest discover -s "$S/tests" -v
```

The example intentionally returns FAIL (exit 1), with 2 PASS, 1 FAIL and 1 REVIEW. See the skill's contract for a complete schema. All examples and tests use synthetic evidence. No live Codex runtime test, formal proof, or silicon verification is claimed.
