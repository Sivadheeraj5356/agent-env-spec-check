# agent-env-spec-check

Quality checker for agent-training coding task environments, built as a
working demo for LH2 AI Labs' Founding Member of Technical Staff (RL
Environment) opening.

Agent-training environments fail in specific ways: tasks that are already
"solved" before the agent starts, solutions that don't pass the tests, tests
that pass or fail at random, setup scripts that don't reproduce. Given an
environment spec (tasks with instructions, setup commands, a solution
command, and a test command), this package checks each one:

1. **Spec validation** (`validate_task`) - required fields, instruction
   clarity, setup shape.
2. **Verifier strictness** (`check_verifier_strictness`) - tests must fail
   on the untouched environment, or they verify nothing.
3. **Solvability** (`check_solvability`) - the reference solution must pass
   the tests; if it can't, no agent can either.
4. **Flakiness** (`check_flakiness`) - tests are run repeatedly; divergent
   exit codes mark the task flaky.
5. **Environment audit** (`audit_environment`) - runs all of the above per
   task and rolls up a clean/dirty summary for the whole environment.

## Run

```bash
python -m unittest discover -s tests -v   # 17 tests
python3 -c "import env_check, json; print(json.dumps(env_check.audit_environment(env_check.load_env('fixtures/sample_env.json')), indent=2))"
```

Fixture: `fixtures/sample_env.json` - a small synthetic fizzbuzz-repair
task that exercises the full audit path. No dependencies beyond the
Python 3 standard library. Built by Siva Dheeraj
(github.com/Sivadheeraj5356) as company-specific proof of work; fixture
data is synthetic.
