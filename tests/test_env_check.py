import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import env_check as ec

FIXTURE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fixtures", "sample_env.json")


def base_env():
    return ec.load_env(FIXTURE)


def base_task():
    return base_env()["tasks"][0]


class TestValidateTask(unittest.TestCase):
    def test_fixture_task_clean(self):
        self.assertEqual(ec.validate_task(base_task()), [])

    def test_missing_fields(self):
        problems = ec.validate_task({"task_id": "x"})
        self.assertEqual(len(problems), 4)

    def test_vague_instruction_flagged(self):
        task = dict(base_task())
        task["instruction"] = "fix the bug"
        self.assertTrue(any("vague" in p for p in ec.validate_task(task)))

    def test_setup_must_be_list(self):
        task = dict(base_task())
        task["setup_commands"] = "echo hi"
        self.assertTrue(any("list" in p for p in ec.validate_task(task)))


class TestRunCommand(unittest.TestCase):
    def test_success(self):
        code, _ = ec.run_command("true")
        self.assertEqual(code, 0)

    def test_failure_no_raise(self):
        code, _ = ec.run_command("exit 3")
        self.assertEqual(code, 3)


class TestChecks(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        task = base_task()
        for cmd in task["setup_commands"]:
            ec.run_command(cmd, self.tmp)
        self.task = task

    def test_verifier_strict_on_broken_env(self):
        r = ec.check_verifier_strictness(self.task, self.tmp)
        self.assertTrue(r["strict"])

    def test_solvable(self):
        r = ec.check_solvability(self.task, self.tmp)
        self.assertTrue(r["solvable"])

    def test_not_flaky(self):
        r = ec.check_flakiness(self.task, self.tmp)
        self.assertFalse(r["flaky"])

    def test_weak_verifier_detected(self):
        task = dict(self.task)
        task["test_command"] = "true"
        self.assertFalse(ec.check_verifier_strictness(task, self.tmp)["strict"])

    def test_unsolvable_detected(self):
        task = dict(self.task)
        task["solution_command"] = "true"
        self.assertFalse(ec.check_solvability(task, self.tmp)["solvable"])

    def test_flaky_detected(self):
        task = dict(self.task)
        task["solution_command"] = "true"
        task["test_command"] = "python3 -c \"import random; exit(random.randint(0,1))\""
        results = {ec.check_flakiness(task, self.tmp, runs=6)["flaky"] for _ in range(3)}
        self.assertIn(True, results)


class TestAuditEnvironment(unittest.TestCase):
    def test_fixture_env_all_clean(self):
        tmp = tempfile.mkdtemp()
        report = ec.audit_environment(base_env(), tmp)
        self.assertTrue(report["summary"]["all_clean"])
        self.assertEqual(report["summary"]["total"], 1)

    def test_bad_task_marks_env_dirty(self):
        env = base_env()
        env["tasks"].append({"task_id": "broken", "instruction": "short"})
        report = ec.audit_environment(env, tempfile.mkdtemp())
        self.assertFalse(report["summary"]["all_clean"])
        self.assertEqual(report["summary"]["clean"], 1)

    def test_setup_failure_reported(self):
        env = base_env()
        env["tasks"][0]["setup_commands"] = ["exit 1"]
        report = ec.audit_environment(env, tempfile.mkdtemp())
        self.assertFalse(report["tasks"]["fix-fizzbuzz"]["clean"])

    def test_summary_counts(self):
        env = base_env()
        env["tasks"].append(dict(base_task(), task_id="second"))
        report = ec.audit_environment(env, tempfile.mkdtemp())
        self.assertEqual(report["summary"]["total"], 2)
        self.assertEqual(report["summary"]["clean"], 2)


if __name__ == "__main__":
    unittest.main()
