# tuios commands for orchestrate

The tuios commands are documented in `tuios --skill` and `tuios --skill fleet`. tuios makes the worktree, the session and the agent in one command, and carries reports as agent mail.

## Start a worker

```sh
tuios worktree new <branch> --repo <repo path> --base <base> --agent claude --detach --prompt '<prompt>'
```

The command returns once the agent took the prompt. `tuios worktree ls` shows a session per started task.

## Report command

The worker reports with:

```sh
tuios send-agent-message -s <your $TUIOS_SESSION> -w <your $TUIOS_PANE_ID> '...'
```

Worker mail wakes you.

## Status

- `tuios worktree ls` for branches and changes.
- `tuios list-agents` for agent state.
- `tuios read-agent-messages --unread` for reports.
- A worker on `needs_input`: `tuios peek-prompt` shows what it asks.

## Clean up

`tuios worktree rm <session>` removes a worktree and its session. `tuios worktree ls` reports which are merged and which hold changes, and shows none of yours when you are done.
