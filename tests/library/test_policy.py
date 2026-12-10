import json

import pytest

from library.policy import DEFAULT_POLICY, Policy, load_policy


def test_defaults_match_original_rules():
    assert DEFAULT_POLICY.loan_days == 14
    assert DEFAULT_POLICY.fine_per_day == 5
    assert DEFAULT_POLICY.fine_cap == 200
    assert DEFAULT_POLICY.default_max_loans == 3


def test_missing_file_gives_defaults(tmp_path):
    assert load_policy(str(tmp_path / "none.json")) == DEFAULT_POLICY
    assert load_policy(None) == DEFAULT_POLICY


def test_load_overrides(tmp_path):
    path = tmp_path / "p.json"
    path.write_text(json.dumps({"loan_days": 21, "fine_cap": 100}))
    policy = load_policy(str(path))
    assert policy.loan_days == 21 and policy.fine_cap == 100 and policy.fine_per_day == 5


@pytest.mark.parametrize("data", [{"loan_day": 3}, {"loan_days": 0}, {"fine_per_day": -1}, {"loan_days": "7"}, {"block_on_unpaid_fine": 1}])
def test_bad_policy_rejected(tmp_path, data):
    path = tmp_path / "p.json"
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        load_policy(str(path))


def test_invalid_json(tmp_path):
    path = tmp_path / "p.json"
    path.write_text("{")
    with pytest.raises(ValueError):
        load_policy(str(path))


def test_policy_is_immutable():
    with pytest.raises(Exception):
        Policy().loan_days = 3
