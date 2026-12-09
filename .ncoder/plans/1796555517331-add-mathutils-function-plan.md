# Plan: Add `add(a, b)` to `boltons/mathutils.py`

## Requirements coverage

| Requirement | Covered by |
|---|---|
| Add `add(a, b)` to `boltons/mathutils.py` | Step 1 |
| Add a test | Step 2 |
| Keep implementation and plan concise | Steps 1–3 |

## Plan

1. In `boltons/mathutils.py`, add a small public `add(a, b)` function near the existing top-level numeric helpers. Return `a + b` directly so Python's existing numeric and operand semantics are preserved; include a brief docstring matching the module style.
2. In `tests/test_mathutils.py`, import `add` and add `test_add` with representative assertions for positive integers, negatives, and floats. Keep it as a normal pytest test with no new dependencies or fixtures.
3. Run the focused test (`pytest -q tests/test_mathutils.py::test_add`), then the full `tests/test_mathutils.py` suite. If both pass, inspect the diff to confirm only the intended function and test changed.

## Risks and scope

- No new dependency, configuration, migration, or public-export registry is needed.
- Python 3.7 compatibility: avoid syntax newer than the repository's `requires-python` setting.
