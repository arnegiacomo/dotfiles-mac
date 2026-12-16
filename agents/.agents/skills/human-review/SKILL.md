---
name: human-review
description: Review of uncommitted changes in VS Code - open every touched repo in one window with intent notes as comments, act on the user's in-file markers (R:, Q:, N:) and rewrites, and strip every marker on approval. Use when the user asks to review changes, or says "reviewed" or "approved" during a review. Start it only on the user's request.
---

# Human review

The user reviews your uncommitted changes in one VS Code window by editing the files: they add **markers** (one-line comments with a tag) and rewrite code they dislike. You annotate first, act on their markers each round, and `review.py` removes every marker. All commands below are `review.py <command> <repo>...`, with the script next to this file and every repo passed each time.

## Markers

A marker is a comment in the file's own syntax whose first token is a tag and a colon: `// R: rename this`, `# question: why?`, `<!-- N: typo -->`. One line each, on its own line or after code. Tags are case insensitive.

| Tag | Written by | Meaning |
| --- | --- | --- |
| `I:` / `Intent:` | you | Intent note |
| `R:` / `Review:` | user | Change this |
| `Q:` / `Question:` | user | Answer in chat; the code stays as it is |
| `N:` / `Nitpick:` | user | Change this, or skip it with a one-line reason |

The script reads only uncommitted lines. Files with no comment syntax (JSON, lock files) carry no markers: you and the user discuss those in chat.

## 1. Scope

Follow "Scope" in [INTENT.md](INTENT.md).

Done when every repo is named to the user and has changes (`git status --short`).

## 2. Annotate

Write intent notes into the changed files as `I:` markers, each on its own line above the code it explains. [INTENT.md](INTENT.md) defines what a note says and where notes go.

Done when `markers --kind intent` lists a note for every non-trivial hunk.

## 3. Open and hand over

`open` records a snapshot of each repo and opens them all in one new VS Code window. Then tell the user:

- The repos are open in one window, changes under Source Control, and files are editable in the diff view.
- The marker table above, and that rewriting code directly is welcome.
- Better Comments colours the markers if they install it when VS Code offers.
- Save all files, then say "reviewed" for another round or "approved" to finish.

## 4. Reviewed

1. Before editing anything, run `markers --kind human` and `changes`. `changes` is the diff since the snapshot, so right now it holds only the user's work; after your first edit it holds yours too.
2. Act on each marker by its tag. A marker in a file the script calls not strippable is yours to remove by hand once acted on.
3. Every non-marker line in `changes` is the user's rewrite and is final. Adapt what depends on it (callers, tests, imports). When a rewrite breaks something, say so in chat and leave the rewrite in place.
4. `strip --kind human`.
5. Annotate your new changes (step 2) and correct intent notes that no longer match the code.
6. `snapshot`, so the next round's `changes` starts from here.
7. Report per marker: changed, answered, or skipped with the reason.

Done when `strip` exited 0 and every marker from step 1 is in the report. The window stays open for the next round.

## 5. Approved

1. `markers --kind human`. Any output means open feedback: list it to the user and stop here, stripping nothing.
2. `strip --kind all`.
3. Report per repo that it is clean. Changes stay uncommitted and the window stays open.

Done when `strip` exited 0.
