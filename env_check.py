"""Quality checker for agent-training coding task environments.

Built for LH2 AI Labs' Founding MTS (RL Environment) application: validates
task environments the way their JD describes - reproducible setup, clear
specs, tests that verify solutions, solvability, and flaky-task detection.
Standard library only.
"""

import json
import subprocess
import sys

REQUIRED_TASK_FIELDS = ("task_id", "instruction", "setup_commands", "test_command", "solution_command")


def load_env(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def validate_task(task):
    """Schema and clarity problems with one task spec; empty means clean."""
    if not isinstance(task, dict):
        return ["task must be an object"]
    problems = []
    for field in REQUIRED_TASK_FIELDS:
        if field not in task:
            problems.append("missing %s" % field)
    if "instruction" in task:
        inst = task["instruction"]
        if not isinstance(inst, str):
            problems.append("instruction must be a string")
        elif inst and len(inst.split()) < 10:
            problems.append("instruction too vague (%d words)" % len(inst.split()))
    if "setup_commands" in task:
        setup = task["setup_commands"]
        if not isinstance(setup, list):
            problems.append("setup_commands must be a list")
        elif not all(isinstance(cmd, str) for cmd in setup):
            problems.append("setup_commands must contain only strings")
    for field in ("test_command", "solution_command"):
        if field in task and not isinstance(task[field], str):
            problems.append("%s must be a string" % field)
    return problems


def run_command(cmd, cwd=None, timeout=60):
    """Run one shell command, returning (exit_code, output). Never raises."""
    try:
        proc = subprocess.run(cmd, shell=True, cwd=cwd, capture_output=True,
                              text=True, timeout=timeout)
        return proc.returncode, (proc.stdout or "") + (proc.stderr or "")
    except subprocess.TimeoutExpired:
        return 124, "timeout after %ds" % timeout


def check_solvability(task, cwd=None):
    """A task is solvable if its own solution command passes its test command."""
    sol_code, _ = run_command(task["solution_command"], cwd)
    if sol_code != 0:
        return {"solvable": False, "reason": "solution command itself fails (exit %d)" % sol_code}
    test_code, out = run_command(task["test_command"], cwd)
    return {"solvable": test_code == 0,
            "reason": "tests pass after solution" if test_code == 0 else "solution does not pass tests"}


def check_flakiness(task, cwd=None, runs=2):
    """Run the test command repeatedly after solving; any divergence = flaky."""
    run_command(task["solution_command"], cwd)
    results = set()
    for _ in range(runs):
        code, _ = run_command(task["test_command"], cwd)
        results.add(code)
    return {"flaky": len(results) > 1, "exit_codes": sorted(results)}


def check_verifier_strictness(task, cwd=None):
    """Tests must FAIL on the untouched environment, else they verify nothing."""
    code, _ = run_command(task["test_command"], cwd)
    return {"strict": code != 0, "pristine_exit": code}


def audit_environment(env, cwd=None, check_flaky=True):
    """Full audit of every task in an environment spec."""
    report = {"tasks": {}, "summary": {"total": 0, "clean": 0}}
    for task in env.get("tasks", []):
        tid = task.get("task_id", "?") if isinstance(task, dict) else "?"
        entry = {"schema_problems": validate_task(task)}
        if tid in report["tasks"]:
            entry["schema_problems"].append("duplicate task_id %r" % tid)
            tid = "%s (duplicate %d)" % (tid, report["summary"]["total"])
        if not entry["schema_problems"]:
            for cmd in task.get("setup_commands", []):
                code, out = run_command(cmd, cwd)
                if code != 0:
                    entry["schema_problems"].append("setup command fails: %r (exit %d)" % (cmd, code))
                    break
        if not entry["schema_problems"]:
            entry["strictness"] = check_verifier_strictness(task, cwd)
            entry["solvability"] = check_solvability(task, cwd)
            if check_flaky:
                entry["flakiness"] = check_flakiness(task, cwd)
            entry["clean"] = (entry["strictness"]["strict"]
                              and entry["solvability"]["solvable"]
                              and not entry.get("flakiness", {}).get("flaky", False))
        else:
            entry["clean"] = False
        report["tasks"][tid] = entry
        report["summary"]["total"] += 1
        report["summary"]["clean"] += 1 if entry["clean"] else 0
    report["summary"]["all_clean"] = report["summary"]["clean"] == report["summary"]["total"]
    return report
