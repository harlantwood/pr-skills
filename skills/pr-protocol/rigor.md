# Rigor

Contents: Evidence · Debug · Tests · Change shape · Design · Lessons

These are the engineering rules for every seat that builds, reviews or designs. A role skill cites a section at
the step it governs. Read that section when you reach the step, for example `aos read 'pr:rigor.md#Debug'`.
A repo's own policy (`aos read --aliases`) wins over this file.

Adapted from the principle skills of pstack by Lauren Tan (`cursor/plugins`, `pstack/skills/principle-*`).
Copyright (c) 2026 Lauren Tan. MIT License.

## Evidence

When: you claim a result. Done, passing, safe, fixed, faster, cheaper.

1. Check the real thing. Run the feature, read the actual value, read the diff. A proxy is not evidence: a file
   time, a self-report, a cached output, "it compiles", a subagent's summary.
2. When a check fails, suspect the check first: the wrong tree, the wrong head, a stale build, a test that did
   not run.
3. Give each claim its evidence level, the highest you reached:
   - `said`: you stated it. It is worth nothing alone.
   - `cited`: you name the `file:line`, or the library's source at its pinned version.
   - `walked`: you traced the bad case step by step, and it does not reach.
   - `ran`: a test or script calls the real code and fails if the claim is false. Quote its result line.
   - `reproduced`: you saw it in the running program.
4. A change that looks risky is usually safe because of one fact. Name that fact. Take it to `ran` when that is
   cheap. Otherwise say the level it reached.
5. A number (time, tokens, cost, size, a speedup):
   - Before you measure, write the decision the number feeds and the noise floor.
   - Name what limits the number, from a measurement, not from a reading of the code.
   - Rule out that it measured something else: errors, skipped or cached work, code that did not run, noise.
   - Keep the run count and the spread with the number. A spread larger than the effect is no result.

## Debug

When: a test fails, a bug is reported, or a fix round answers a finding.

1. Reproduce first. Then ask "why" until the answer is a wrong decision in the code. When the state is not
   clear, add a log line or an assertion and read the real state.
2. Fix the first place the system went wrong, not the place the symptom showed. Ask if the state that caused the
   symptom is legitimate:
   - Legitimate: handle it where the code broke.
   - Never legitimate: a guard there hides the bug. Find the code that made the state, and fix that code.
   Guards, retries, swallowed errors, clamped values and dropped state are the usual ways to hide a bug.
3. Find every site with the same fault. Sites in the PR's scope get the fix. The others are issue candidates.
4. Each line of a fix traces to evidence. A change that "might help" is a hypothesis, and it does not ship. When
   evidence refutes a hypothesis, revert the code it motivated.
5. **Attack the premise.** Two fixes that share one premise failed the same check: stop fixing. Write the premise
   in one sentence. Find an observation that comes out differently if the premise is false, and make it. Write
   the next fix only after that.
6. When the cause took a deep dig, name the cheap signal that would have shown it at first look (a log line, an
   assertion, a script's output line). Out of scope: it is an issue candidate.

## Tests

When: you write, change, keep or review a test.

1. A bug with a cheap test path: write the test first. Run it before the fix and see it fail for the reason you
   expect. Quote that failure line in the PR body. Commit the test before the fix and push both together, so
   history shows the failure and every pushed head passes.
2. No cheap test path: use the closest check you can run (a script, a repro command), and say why. No new test is
   better than a bad test: one that tests mocks, depends on timing, or pins the implementation.
3. A test asserts what users of the code can see: return values, errors, state they read back, effects on other
   systems. It does not assert private helpers, call order or intermediate data.
4. Judge each test with two imagined edits:
   - Break the behavior (a wrong value, an effect skipped or done twice). The test must fail. When it passes, the
     usual causes are a loose assertion, an expected value the code under test computed, or an assertion on data
     the test made itself.
   - Change only the internals, and keep every visible result. The test must pass. When it fails, it is pinned
     to the implementation.
5. Derive the expected value from the requirement, not from the code. Pair "this never happens" with a case where
   it would. Assert the error type that callers branch on, not the message text.
6. Never change a test to match a wrong implementation. Never weaken an assertion unless the required behavior
   changed, and say how.

## Change shape

When: you plan or size a diff.

1. Make the smallest change that solves the problem. Fewer lines beat elegant boilerplate. Add no guard, parser,
   option or layer that the spec does not ask for.
2. Subtract before you add. Remove dead code and stale references first, then build on the simpler base.
3. A new requirement in an existing design: ask what you would build if the requirement had been there from the
   start. Carry the change through every reference: types, docs, examples, tests.
4. Work in units that each end in a check. Run the check before the next unit, also when a script made the edit.
5. Bulk work (an edit across many files, a migration, a check over many cases): write the script that does or
   proves it, and make it safe to run again. A reviewer reruns the script. Commit it when the work outlives the PR.

## Design

When: you choose a data shape, an interface, or how state changes.

1. Name the data shape first: the core types and how each is read and written. Then write logic.
2. Put the domain in a structure, not in scattered conditions: a state machine for booleans that change together,
   a table or registry for branches spread across files, a typed model for loose parameters. Do not force it on
   code that is clear and local. The sign that you skipped it: a feature adds one more branch to an if-chain, or a
   second flag must stay in step with a first.
3. Validate and parse outside data (CLI arguments, config, environment, network, files another program writes)
   once, where it enters. Inside, trust the types. Do not validate again.
4. Make illegal states impossible to write where the language allows.
5. Make each operation that changes state idempotent. It reads the current state, compares it with the goal, and
   applies only the difference. A next run must see that anything a run left (a lock, a temp file, a claim) is
   stale. Write to a temp path, then rename. The test: run it twice, and stop it at each step.
6. Before you add a lock, ask if the writers need one shared object. Give each writer its own file, key or branch,
   and merge where the state is read. Serialize only when one writer is a real invariant. An instruction is not
   concurrency control.
7. A new internal API with no outside users: move every caller and delete the old API in the same change. Keep no
   compatibility layer.
8. A decision with no precedent: compare two or three real options. Build a throwaway prototype when feel or
   speed decides.

## Lessons

When: the same mistake comes back, or you write the same instruction a second time.

Fix the mistake at the highest level that works:

1. Structure: one owner for each piece of state, one way to do each task. Delete the old way an agent would copy.
2. Types: the bad state does not compile.
3. A check or lint whose error names the fix. Prove that it fails on a real past mistake.
4. A test.
5. Doc text, last, and only for a judgment call. Nothing fails when an agent skips it.

A rule that a doc already states and an agent broke again is a repeat: move it up one level. When a check
enforces a rule, delete the doc text that repeats it.
