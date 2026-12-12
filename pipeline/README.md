# ai_ops pipeline

AI agents that plan, build and review projects for you on skynetjr, with
approvals from your phone.

```
idea (phone or inbox) -> Planner writes plan -> YOU approve (ntfy button)
  -> for each task: Builder edits code -> Reviewer checks -> retry up to 3x
  -> branch pushed to GitHub + Qwen summary -> YOU open a PR and merge
```

| Role       | Default | Job |
|------------|---------|-----|
| planner    | claude  | Writes `plan.md` with 2-8 small tasks |
| builder    | gemini  | Edits files in `projects/<job>/` for one task |
| reviewer   | claude  | Reads the diff, answers `VERDICT: PASS` or `FAIL` + fixes |
| summarizer | qwen    | Writes the "done" summary, free and local |

Change who does what in `pipeline.json` → `roles`. The reviewer should be a
different model from the builder.

## Guardrails built in

- Agents only ever work on a `job/...` branch in a separate worktree. Nothing
  touches `main`; you merge with a pull request.
- Builder changes outside `projects/<job>/` are thrown away and count as a failed round.
- Max 3 review rounds per task and 3 plan revisions (`max_rounds`), max 8
  tasks (`max_tasks`), 30-minute timeout per agent call.
- Only one run at a time (lock file).

## Folders

- `~/ai_ops/pipeline/` — this code (in git)
- `~/pipeline-data/jobs/<job>/` — plan, build notes, reviews, log, summary (not in git)
- `~/pipeline-data/inbox/` — drop an `idea.md` here to start a job
- `~/pipeline-data/worktrees/<job>/` — where the agents work

## Phone commands

Subscribe in the ntfy app to `skynet-pipeline` on server `http://skynet:8090`
(notifications) and to `skynet-pipeline-reply` (where you send commands).
Send to `skynet-pipeline-reply`:

- `new <your idea>`: start a job
- `approve <job>`: approve a plan (or tap the button on the notification)
- `revise <job> <notes>`: send the plan back with changes
- `reject <job>`: cancel

## Command line

```
python3 pipeline/pipeline.py status
python3 pipeline/pipeline.py new "idea"
python3 pipeline/pipeline.py approve 1212-abc
python3 pipeline/pipeline.py check     # test each agent answers
python3 pipeline/pipeline.py run       # advance all jobs (cron does this)
```

Logs: `~/pipeline-data/run.log` and each job's `log.txt`.
