# Rex commands for orchestrate

The rex commands are documented in the `rex` skill. Rex has no worktree command, no agent mail and no agent state, so git makes the worktree, the worker reports by typing into your pane, and you read a worker's state off its screen.

Each worker is a tab in your own session, so one orchestration stays one session in the user's list.

Keep a list of what you started: task, window id, block id, worktree path, branch.

## Start a worker

The worktree goes beside the repo, in `<repo path>-<branch with slashes as hyphens>`. The tab is named after the branch.

```sh
git -C <repo path> worktree add -b <branch> <worktree path> <base>
rex window new -s "$REX_SESSION" <branch> -c <worktree path> --focus=false --json -- claude '<prompt>'
```

A worker shares your session, and Rex's startup hook tells every agent to name its session. Add a line to the prompt: do not rename the Rex session or any tab.

Save `.window_id` and `.block_ids[0]` from the result. `--focus=false` leaves the user's view where it is.

The prompt was taken when the worker's screen shows it working:

```sh
rex capture -s "$REX_SESSION" -b <block id> --trim | tail -n 30
```

## Report command

The worker reports by typing one line into your pane and pressing Return:

```sh
rex send -s <your $REX_SESSION> -b <your $REX_BLOCK> 'worker <branch>: ...' && rex send-key -s <your $REX_SESSION> -b <your $REX_BLOCK> enter
```

Put the expanded ids in the prompt, not the variable names: the worker's own `$REX_BLOCK` is its own pane. The line arrives as a user message, so tell the worker to start it with `worker <branch>:`, and treat such a line as a worker's report, not as the user's word.

## Status

- `rex window ls -s "$REX_SESSION"` for the tabs that still exist.
- `git -C <repo path> worktree list` for worktrees and branches.
- `git -C <worktree path> status --short` and `git -C <repo path> log --oneline <base>..<branch>` for changes and commits.
- `rex capture -s "$REX_SESSION" -b <block id> --trim | tail -n 30` for what the worker is doing, and what it asks when it waits for input.

## Clean up

Per worker:

```sh
rex window close -s "$REX_SESSION" <window id>
git -C <repo path> worktree remove <worktree path>
```

The branch stays. A worktree is clean when `git status --short` prints nothing, and merged when `git -C <repo path> branch --merged <base>` lists its branch. A squash-merged branch does not show as merged, so ask about it like any unmerged one. `git worktree remove` refuses a worktree with uncommitted changes; add `--force` only after the user agreed to drop them.

`rex window ls` and `git worktree list` show none of yours when you are done.
