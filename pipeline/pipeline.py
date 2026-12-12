#!/usr/bin/env python3
"""
ai_ops pipeline — a small coordinator that has AI agents plan, build and review
projects, with approvals from your phone through ntfy.

    Idea  ->  Planner writes plan  ->  YOU approve (phone)
          ->  for each task: Builder edits code -> Reviewer checks (up to N rounds)
          ->  branch pushed to GitHub + Qwen summary  ->  YOU merge the PR

Commands:
    pipeline.py run                 advance every job one step (cron runs this)
    pipeline.py new "idea text"     start a job from the command line
    pipeline.py approve JOB         approve a plan
    pipeline.py revise JOB "notes"  send the plan back with changes
    pipeline.py reject JOB          cancel a job
    pipeline.py status              list jobs
    pipeline.py check               test that each agent CLI answers

From your phone (ntfy, reply topic): "new <idea>", "approve JOB",
"revise JOB <notes>", "reject JOB". The plan notification also has buttons.
"""
import datetime, fcntl, json, os, random, re, string, subprocess, sys, urllib.parse, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
CFG = json.loads((HERE / "pipeline.json").read_text())


def P(key):
    return Path(os.path.expanduser(CFG[key]))


REPO, WORKTREES, STATE = P("repo"), P("worktrees"), P("state")
JOBS = STATE / "jobs"
ROLES = HERE / "roles"

# ----------------------------------------------------------------- helpers


def now():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def log(job, msg):
    line = f"[{now()}] {msg}"
    print(f"{job['id'] if job else '-'} {line}")
    if job:
        with open(JOBS / job["id"] / "log.txt", "a") as f:
            f.write(line + "\n")


def save(job):
    (JOBS / job["id"] / "job.json").write_text(json.dumps(job, indent=2))


def load(job_id):
    f = JOBS / job_id / "job.json"
    return json.loads(f.read_text()) if f.exists() else None


def all_jobs():
    JOBS.mkdir(parents=True, exist_ok=True)
    return [j for j in (load(d.name) for d in sorted(JOBS.iterdir()) if d.is_dir()) if j]


def jfile(job, name):
    return JOBS / job["id"] / name


def git(*args, cwd=None, check=True):
    r = subprocess.run(["git", *args], cwd=cwd or REPO, capture_output=True, text=True)
    if check and r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {r.stderr.strip()}")
    return r.stdout


def notify(title, body, actions=None, priority="default", tags="robot"):
    url = f"{CFG['ntfy']}/{CFG['notify_topic']}"
    headers = {"Title": title, "Priority": priority, "Tags": tags}
    if actions:
        headers["Actions"] = "; ".join(actions)
    try:
        req = urllib.request.Request(url, data=body[:3500].encode("utf-8"), headers=headers)
        urllib.request.urlopen(req, timeout=20)
    except Exception as e:
        print(f"(ntfy failed: {e})")


def reply_button(label, text):
    return f"http, {label}, {CFG['ntfy']}/{CFG['reply_topic']}, method=POST, body={text}, clear=true"


def slug(text, n=30):
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s[:n].strip("-") or "project"


# ----------------------------------------------------------------- agents


def run_agent(role, prompt, cwd, edit=False, ctx=None):
    """Run the agent assigned to `role`. Returns its text output."""
    name = CFG["roles"][role]
    if name == "mock":
        return mock_agent(role, cwd, ctx or {})
    if name == "qwen":
        return qwen(prompt)
    template = CFG["agents"][name]["edit" if edit else "text"]
    cmd = [part.replace("{prompt}", prompt) for part in template]
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                       timeout=CFG["agent_timeout_min"] * 60, stdin=subprocess.DEVNULL)
    if r.returncode != 0:
        raise RuntimeError(f"{name} exited {r.returncode}: {(r.stderr or r.stdout)[-800:]}")
    return r.stdout.strip()


def qwen(prompt):
    body = json.dumps({"model": CFG["qwen_model"], "prompt": prompt, "stream": False,
                       "options": {"temperature": 0.2}}).encode()
    req = urllib.request.Request(f"{CFG['ollama']}/api/generate", data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=900) as r:
        return json.load(r)["response"].strip()


def mock_agent(role, cwd, ctx):
    """Fake agent for testing the pipeline without using real AI."""
    if role == "planner":
        return ("# Mock project\n\n## Goal\nTest the pipeline.\n\n## Tasks\n"
                "### Task 1: Create hello file\nWrite hello.txt.\n\n"
                "### Task 2: Create second file\nWrite second.txt.\n")
    if role == "builder":
        d = Path(cwd) / ctx["project_dir"]
        d.mkdir(parents=True, exist_ok=True)
        (d / f"task{ctx['task']}.txt").write_text(f"task {ctx['task']} round {ctx['round']}\n")
        return f"Wrote task{ctx['task']}.txt"
    if role == "reviewer":  # fail task 2 once to exercise the retry loop
        if ctx["task"] == 2 and ctx["round"] == 1:
            return "VERDICT: FAIL\n- Mock reviewer wants another round."
        return "VERDICT: PASS\nLooks fine."
    if role == "summarizer":
        return "Mock summary: built two files."
    return ""


def role_text(name):
    return (ROLES / f"{name}.md").read_text()


# ----------------------------------------------------------------- plan parsing


def parse_tasks(plan):
    parts = re.split(r"^###\s*Task\s*(\d+)\s*[:.\-]\s*(.*)$", plan, flags=re.M)
    tasks = []
    for i in range(1, len(parts) - 1, 3):
        tasks.append({"n": len(tasks) + 1, "title": parts[i + 1].strip(), "details": parts[i + 2].strip()})
    return tasks[: CFG["max_tasks"]]


def plan_title(plan):
    m = re.search(r"^#\s+(.+)$", plan, flags=re.M)
    return m.group(1).strip() if m else "Untitled project"


# ----------------------------------------------------------------- job steps


def create_job(idea, source="cli"):
    jid = datetime.datetime.now().strftime("%m%d") + "-" + "".join(random.choices(string.ascii_lowercase + string.digits, k=3))
    (JOBS / jid).mkdir(parents=True, exist_ok=True)
    job = {"id": jid, "idea": idea.strip(), "status": "planning", "created": now(),
           "plan_round": 0, "feedback": "", "tasks": [], "task": 0, "round": 0, "source": source}
    jfile(job, "idea.md").write_text(idea.strip() + "\n")
    save(job)
    log(job, f"created from {source}: {idea.strip()[:80]}")
    notify(f"Job {jid} received", f"Planning: {idea.strip()[:300]}", tags="inbox_tray")
    return job


def step_plan(job):
    job["plan_round"] += 1
    if job["plan_round"] > CFG["max_rounds"]:
        return fail(job, "Plan was revised too many times.")
    prompt = (role_text("planner") + f"\n\n# The idea\n{job['idea']}\n"
              + (f"\n# Your previous plan\n{jfile(job, 'plan.md').read_text()}\n"
                 f"\n# Alex's requested changes\n{job['feedback']}\n" if job["feedback"] else ""))
    log(job, f"planner ({CFG['roles']['planner']}) writing plan, round {job['plan_round']}")
    plan = run_agent("planner", prompt, cwd=REPO)
    tasks = parse_tasks(plan)
    if not tasks:
        jfile(job, "plan.md").write_text(plan)
        return fail(job, "Planner output had no '### Task N:' sections.")
    jfile(job, "plan.md").write_text(plan)
    job.update(tasks=tasks, title=plan_title(plan), status="awaiting_plan_approval", feedback="")
    save(job)
    task_list = "\n".join(f"{t['n']}. {t['title']}" for t in tasks)
    notify(f"Plan ready: {job['title']} [{job['id']}]",
           f"{task_list}\n\nTo change it, send: revise {job['id']} <your notes>\n"
           f"Full plan on skynetjr: {jfile(job, 'plan.md')}\n\n---\n{plan[:2500]}",
           actions=[reply_button("Approve", f"approve {job['id']}"),
                    reply_button("Reject", f"reject {job['id']}")],
           priority="high", tags="clipboard")
    log(job, f"plan ready with {len(tasks)} tasks, waiting for approval")


def start_build(job):
    branch = f"job/{job['id']}-{slug(job['title'], 20)}"
    wt = WORKTREES / job["id"]
    WORKTREES.mkdir(parents=True, exist_ok=True)
    base = CFG.get("base_branch", "main")
    git("fetch", "origin", base, check=False)
    start = f"origin/{base}" if git("rev-parse", "--verify", f"origin/{base}", check=False).strip() else base
    git("worktree", "add", str(wt), "-b", branch, start)
    job.update(status="building", branch=branch, worktree=str(wt), task=1, round=0,
               project_dir=f"projects/{job['id']}-{slug(job['title'])}")
    save(job)
    log(job, f"approved; building on branch {branch}")


def undo_outside(wt, files):
    """Throw away changes the builder made outside its project folder."""
    git("reset", "-q", "HEAD", "--", *files, cwd=wt)
    for f in files:
        tracked = subprocess.run(["git", "cat-file", "-e", f"HEAD:{f}"], cwd=wt, capture_output=True).returncode == 0
        if tracked:
            git("checkout", "-q", "HEAD", "--", f, cwd=wt)
        elif (Path(wt) / f).exists():
            (Path(wt) / f).unlink()


def changed_files(wt):
    out = git("diff", "--cached", "--name-only", "HEAD", cwd=wt)
    return [f for f in out.splitlines() if f.strip()]


def step_build(job):
    wt = job["worktree"]
    t = job["tasks"][job["task"] - 1]
    job["round"] += 1
    if job["round"] > CFG["max_rounds"]:
        return fail(job, f"Task {t['n']} ({t['title']}) failed review {CFG['max_rounds']} times.")
    save(job)
    review_file = jfile(job, f"task{t['n']}-review.md")
    last_review = review_file.read_text() if review_file.exists() and job["round"] > 1 else ""
    ctx = {"task": t["n"], "round": job["round"], "project_dir": job["project_dir"]}

    prompt = (role_text("builder")
              + f"\n\n# Project folder\nWork ONLY inside `{job['project_dir']}/` (create it if needed).\n"
              + f"\n# Full plan\n{jfile(job, 'plan.md').read_text()}\n"
              + f"\n# Your task now: Task {t['n']}: {t['title']}\n{t['details']}\n"
              + (f"\n# Reviewer feedback from the last round — fix these\n{last_review}\n" if last_review else ""))
    log(job, f"builder ({CFG['roles']['builder']}) on task {t['n']} round {job['round']}")
    notes = run_agent("builder", prompt, cwd=wt, edit=True, ctx=ctx)
    jfile(job, f"task{t['n']}-build-r{job['round']}.md").write_text(notes)

    git("add", "-A", cwd=wt)
    files = changed_files(wt)
    outside = [f for f in files if not f.startswith(job["project_dir"] + "/")]
    if not files:
        review = "VERDICT: FAIL\n- No files were changed. Make the changes described in the task."
    elif outside:
        undo_outside(wt, outside)
        review =("VERDICT: FAIL\n- You changed files outside the project folder: "
                  + ", ".join(outside) + f". Only edit files inside {job['project_dir']}/.")
    else:
        diff = git("diff", "--cached", "HEAD", cwd=wt)[:40000]
        rprompt = (role_text("reviewer")
                   + f"\n\n# Full plan\n{jfile(job, 'plan.md').read_text()}\n"
                   + f"\n# Task under review: Task {t['n']}: {t['title']}\n{t['details']}\n"
                   + f"\n# Builder's notes\n{notes[:4000]}\n"
                   + f"\n# The changes (git diff)\n```diff\n{diff}\n```\n")
        log(job, f"reviewer ({CFG['roles']['reviewer']}) checking task {t['n']}")
        review = run_agent("reviewer", rprompt, cwd=wt, ctx=ctx)
    review_file.write_text(review)

    if re.search(r"VERDICT:\s*PASS", review, flags=re.I):
        git("commit", "-q", "-m", f"[{job['id']}] Task {t['n']}: {t['title']}", cwd=wt)
        log(job, f"task {t['n']} PASSED in round {job['round']}")
        if job["task"] >= len(job["tasks"]):
            return finish(job)
        job.update(task=job["task"] + 1, round=0)
    else:
        log(job, f"task {t['n']} needs another round")
    save(job)


def finish(job):
    wt = job["worktree"]
    r = subprocess.run(["git", "push", "-u", "origin", job["branch"]], cwd=wt, capture_output=True, text=True)
    pushed = r.returncode == 0
    history = jfile(job, "log.txt").read_text()[-6000:]
    try:
        summary = run_agent("summarizer",
                            "Summarize this build log for Alex in 3-5 short lines: what was built, "
                            "how many review rounds it took, anything to check by hand. Use only the log.\n\n"
                            f"PROJECT: {job['title']}\n\nLOG:\n{history}", cwd=wt)
    except Exception as e:
        summary = f"(summary unavailable: {e})"
    jfile(job, "summary.md").write_text(summary)
    job["status"] = "ready_for_review"
    save(job)
    where = (f"Branch {job['branch']} is on GitHub. Open a pull request to review and merge."
             if pushed else f"Push failed ({r.stderr.strip()[:200]}). Branch {job['branch']} is in {wt}.")
    notify(f"Done: {job['title']} [{job['id']}]", f"{summary}\n\n{where}", priority="high", tags="tada")
    log(job, "finished; " + ("pushed" if pushed else "push failed"))


def fail(job, why):
    job["status"] = "failed"
    job["error"] = why
    save(job)
    log(job, f"FAILED: {why}")
    notify(f"Job {job['id']} stopped", why, priority="high", tags="x")


# ----------------------------------------------------------------- commands from phone


def handle_command(text, source="phone"):
    text = text.strip()
    m = re.match(r"^(new|approve|revise|reject)\b\s*(\S*)\s*(.*)$", text, flags=re.I | re.S)
    if not m:
        return
    cmd, arg, rest = m.group(1).lower(), m.group(2), m.group(3)
    if cmd == "new":
        create_job((arg + " " + rest).strip(), source)
        return
    job = load(arg)
    if not job:
        notify("Unknown job", f"No job called '{arg}'.", tags="question")
        return
    if cmd == "approve" and job["status"] == "awaiting_plan_approval":
        job["status"] = "approved"
        save(job)
        log(job, f"plan approved via {source}")
    elif cmd == "revise" and job["status"] == "awaiting_plan_approval":
        job.update(status="planning", feedback=rest.strip() or "Please improve the plan.")
        save(job)
        log(job, f"revision requested via {source}: {rest.strip()[:100]}")
    elif cmd == "reject":
        job["status"] = "rejected"
        save(job)
        log(job, f"rejected via {source}")
        notify(f"Job {job['id']} cancelled", job.get("title", job["idea"][:80]), tags="wastebasket")


def poll_phone():
    state_f = STATE / "ntfy_since.txt"
    since = state_f.read_text().strip() if state_f.exists() else ""
    url = f"{CFG['ntfy']}/{CFG['reply_topic']}/json?poll=1&since={urllib.parse.quote(since or 'all')}"
    try:
        with urllib.request.urlopen(url, timeout=20) as r:
            msgs = [json.loads(l) for l in r.read().decode().splitlines() if l.strip()]
    except Exception as e:
        print(f"(could not read phone replies: {e})")
        return
    msgs = [m for m in msgs if m.get("event") == "message"]
    if msgs:
        state_f.write_text(msgs[-1]["id"])
    if not since:  # first run: don't replay old messages
        if not msgs:  # empty topic: start from now
            state_f.write_text(str(int(datetime.datetime.now().timestamp())))
        return
    for m in msgs:
        handle_command(m.get("message", ""))


def check_inbox():
    inbox = STATE / "inbox"
    inbox.mkdir(parents=True, exist_ok=True)
    for f in sorted(inbox.glob("*.md")) + sorted(inbox.glob("*.txt")):
        create_job(f.read_text(), source=f"inbox/{f.name}")
        f.rename(f.with_suffix(f.suffix + ".taken"))


# ----------------------------------------------------------------- main loop


def run():
    lock = open(STATE / ".lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("Another run is in progress.")
        return
    poll_phone()
    check_inbox()
    for job in all_jobs():
        try:
            while True:
                job = load(job["id"])
                s = job["status"]
                if s == "planning":
                    step_plan(job)
                elif s == "approved":
                    start_build(job)
                elif s == "building":
                    step_build(job)
                else:
                    break
                poll_phone()  # pick up replies between long steps
        except Exception as e:
            fail(job, f"Error: {e}")


def status():
    for j in all_jobs():
        extra = f"task {j['task']}/{len(j['tasks'])} round {j['round']}" if j["status"] == "building" else ""
        print(f"{j['id']}  {j['status']:<24} {j.get('title', j['idea'][:40]):<40} {extra}")


def check():
    for role, name in CFG["roles"].items():
        try:
            out = run_agent(role, "Reply with exactly: OK", cwd=REPO,
                            ctx={"task": 1, "round": 1, "project_dir": "projects/check"}) if name != "mock" else "mock"
            print(f"{role:<11} {name:<7} -> {out[:60]!r}")
        except Exception as e:
            print(f"{role:<11} {name:<7} -> ERROR {e}")


if __name__ == "__main__":
    STATE.mkdir(parents=True, exist_ok=True)
    JOBS.mkdir(parents=True, exist_ok=True)
    a = sys.argv[1:] or ["run"]
    if a[0] == "run":
        run()
    elif a[0] == "new" and len(a) > 1:
        create_job(" ".join(a[1:]))
    elif a[0] in ("approve", "reject") and len(a) > 1:
        handle_command(f"{a[0]} {a[1]}", source="cli")
    elif a[0] == "revise" and len(a) > 2:
        handle_command(f"revise {a[1]} {' '.join(a[2:])}", source="cli")
    elif a[0] == "status":
        status()
    elif a[0] == "check":
        check()
    else:
        print(__doc__)
