import pytest

import posture

PERFECT = dict(disk_encryption=1, firewall=1, antivirus=1, patch_age_days=2,
               screen_lock=1, admin_users=1, backup=1, edr=1)
EMPTY = dict(disk_encryption=0, firewall=0, antivirus=0, patch_age_days=365,
             screen_lock=0, admin_users=9, backup=0, edr=0)


def test_weights_sum_to_100():
    assert sum(v[1] for v in posture.CHECKS.values()) == 100


def test_eight_checks():
    assert len(posture.CHECKS) == 8


def test_perfect_device_scores_100():
    result = posture.evaluate(PERFECT)
    assert result["score"] == 100
    assert result["compliance"] == "compliant"
    assert result["grade"] == "A"
    assert all(f["status"] == "pass" for f in result["findings"])


def test_empty_device_scores_0():
    result = posture.evaluate(EMPTY)
    assert result["score"] == 0
    assert result["compliance"] == "non-compliant"
    assert result["grade"] == "F"


def test_missing_keys_score_0():
    assert posture.evaluate({})["score"] == 0


@pytest.mark.parametrize("key,points", [
    ("disk_encryption", 18), ("firewall", 14), ("antivirus", 16),
    ("screen_lock", 10), ("backup", 10), ("edr", 10)])
def test_each_bool_check_weight(key, points):
    device = dict(EMPTY, **{key: 1})
    assert posture.evaluate(device)["score"] == points


@pytest.mark.parametrize("days,points", [
    (0, 14), (14, 14), (15, 10), (30, 10), (31, 6), (60, 6),
    (61, 2), (90, 2), (91, 0), (None, 0)])
def test_patch_age_grading(days, points):
    device = dict(EMPTY, patch_age_days=days)
    finding = [f for f in posture.evaluate(device)["findings"]
               if f["key"] == "patch_age"][0]
    assert finding["points"] == points


@pytest.mark.parametrize("admins,points", [(0, 8), (1, 8), (2, 4), (3, 2), (4, 0), (None, 0)])
def test_admin_users_grading(admins, points):
    device = dict(EMPTY, admin_users=admins)
    finding = [f for f in posture.evaluate(device)["findings"]
               if f["key"] == "admin_users"][0]
    assert finding["points"] == points


@pytest.mark.parametrize("score,status", [
    (100, "compliant"), (85, "compliant"), (84, "at-risk"),
    (60, "at-risk"), (59, "non-compliant"), (0, "non-compliant")])
def test_compliance_thresholds(score, status):
    assert posture.compliance(score) == status


@pytest.mark.parametrize("score,letter", [
    (95, "A"), (90, "A"), (89, "B"), (80, "B"), (75, "C"),
    (65, "D"), (60, "D"), (59, "F")])
def test_grades(score, letter):
    assert posture.grade(score) == letter


def test_org_score_average():
    assert posture.org_score([100, 50]) == 75
    assert posture.org_score([100, 100, 0]) == 67


def test_org_score_empty():
    assert posture.org_score([]) == 0


def test_warn_status_for_partial_points():
    device = dict(PERFECT, patch_age_days=20)
    finding = [f for f in posture.evaluate(device)["findings"]
               if f["key"] == "patch_age"][0]
    assert finding["status"] == "warn"


def test_failing_checks_lists_non_pass():
    keys = {f["key"] for f in posture.failing_checks(EMPTY)}
    assert keys == set(posture.CHECKS)
    assert posture.failing_checks(PERFECT) == []


def test_findings_have_remediation_hints():
    for finding in posture.evaluate(EMPTY)["findings"]:
        assert finding["remediation"]
        assert finding["max_points"] > 0
