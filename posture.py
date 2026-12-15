"""Endpoint posture scoring: 8 checks, weights summing to 100.

Defensive only: scores data you record about your own devices.
Nothing is scanned, probed, or contacted.
"""

# key -> (label, max points, remediation hint)
CHECKS = {
    "disk_encryption": ("Disk encryption", 18, "Enable BitLocker/FileVault/LUKS full-disk encryption"),
    "firewall": ("Host firewall", 14, "Enable the host firewall with default-deny inbound"),
    "antivirus": ("Antivirus / anti-malware", 16, "Install and update antivirus with real-time protection"),
    "patch_age": ("OS patch freshness", 14, "Apply pending OS security updates"),
    "screen_lock": ("Screen lock", 10, "Enable automatic screen lock (5 minutes or less)"),
    "admin_users": ("Local admin accounts", 8, "Remove unnecessary local administrator accounts"),
    "backup": ("Backup configured", 10, "Configure automatic backup and test a restore"),
    "edr": ("EDR agent", 10, "Install the EDR agent and confirm it reports in"),
}
BOOL_CHECKS = ["disk_encryption", "firewall", "antivirus", "screen_lock", "backup", "edr"]


def _patch_points(days, max_pts):
    if days is None:
        return 0
    days = max(0, int(days))
    if days <= 14:
        return max_pts
    if days <= 30:
        return round(max_pts * 0.75)
    if days <= 60:
        return round(max_pts * 0.4)
    if days <= 90:
        return round(max_pts * 0.15)
    return 0


def _admin_points(count, max_pts):
    if count is None:
        return 0
    count = max(0, int(count))
    if count <= 1:
        return max_pts
    if count == 2:
        return max_pts // 2
    if count == 3:
        return max_pts // 4
    return 0


def evaluate(device):
    """Return dict: score 0-100, compliance, grade, findings list."""
    findings = []
    score = 0
    for key, (label, max_pts, hint) in CHECKS.items():
        if key in BOOL_CHECKS:
            ok = bool(device.get(key))
            pts = max_pts if ok else 0
            detail = "Enabled" if ok else "Missing / disabled"
        elif key == "patch_age":
            days = device.get("patch_age_days")
            pts = _patch_points(days, max_pts)
            detail = "Unknown" if days is None else f"Last patched {int(days)} day(s) ago"
        else:  # admin_users
            count = device.get("admin_users")
            pts = _admin_points(count, max_pts)
            detail = "Unknown" if count is None else f"{int(count)} local admin account(s)"
        score += pts
        status = "pass" if pts == max_pts else ("warn" if pts > 0 else "fail")
        findings.append({
            "key": key, "label": label, "points": pts, "max_points": max_pts,
            "status": status, "detail": detail, "remediation": hint,
        })
    score = max(0, min(100, score))
    return {"score": score, "compliance": compliance(score),
            "grade": grade(score), "findings": findings}


def compliance(score):
    if score >= 85:
        return "compliant"
    if score >= 60:
        return "at-risk"
    return "non-compliant"


def grade(score):
    if score >= 90:
        return "A"
    if score >= 80:
        return "B"
    if score >= 70:
        return "C"
    if score >= 60:
        return "D"
    return "F"


def org_score(scores):
    """Average of device scores, rounded; 0 when no devices."""
    scores = list(scores)
    return round(sum(scores) / len(scores)) if scores else 0


def failing_checks(device):
    return [f for f in evaluate(device)["findings"] if f["status"] != "pass"]
