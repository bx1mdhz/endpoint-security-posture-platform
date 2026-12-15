"""Device CRUD, validation, and dashboard metrics."""
from collections import Counter

import db as dbmod
import posture

DEVICE_TYPES = ["laptop", "desktop", "server", "workstation", "other"]
OSES = ["Windows", "macOS", "Linux", "ChromeOS", "Other"]
STATUSES = ["active", "inactive", "retired", "repair"]
BOOL_FIELDS = posture.BOOL_CHECKS
INT_FIELDS = ["patch_age_days", "admin_users"]
TEXT_FIELDS = ["os_version", "department", "owner", "location", "last_seen", "notes"]


def _clean_int(value, field):
    if value in (None, ""):
        return None
    try:
        ivalue = int(value)
    except (TypeError, ValueError):
        raise ValueError(f"{field} must be a whole number")
    if ivalue < 0:
        raise ValueError(f"{field} cannot be negative")
    return ivalue


def validate(hostname, device_type="laptop", os_name="Windows", status="active", **kw):
    hostname = (hostname or "").strip()
    if not hostname:
        raise ValueError("hostname is required")
    if len(hostname) > 120:
        raise ValueError("hostname is too long")
    if device_type not in DEVICE_TYPES:
        raise ValueError(f"device_type must be one of {DEVICE_TYPES}")
    if os_name not in OSES:
        raise ValueError(f"os must be one of {OSES}")
    if status not in STATUSES:
        raise ValueError(f"status must be one of {STATUSES}")
    data = {"hostname": hostname, "device_type": device_type,
            "os": os_name, "status": status}
    for f in TEXT_FIELDS:
        data[f] = str(kw.get(f) or "").strip()
    for f in BOOL_FIELDS:
        data[f] = 1 if kw.get(f) in (1, True, "1", "on", "yes", "true") else 0
    for f in INT_FIELDS:
        data[f] = _clean_int(kw.get(f), f)
    return data


def add_device(conn, hostname, **kw):
    data = validate(hostname, **kw)
    ts = dbmod.now_iso()
    cols = list(data) + ["created_at", "updated_at"]
    try:
        cur = conn.execute(
            f"INSERT INTO devices({','.join(cols)}) VALUES ({','.join('?'*len(cols))})",
            [data[c] for c in data] + [ts, ts])
    except Exception as exc:
        if "UNIQUE" in str(exc):
            raise ValueError(f"hostname already exists: {data['hostname']}")
        raise
    dbmod.audit(conn, "device_added", data["hostname"])
    conn.commit()
    return cur.lastrowid


def update_device(conn, device_id, hostname, **kw):
    if get_device(conn, device_id) is None:
        raise ValueError("device not found")
    data = validate(hostname, **kw)
    sets = ",".join(f"{c}=?" for c in data) + ",updated_at=?"
    try:
        conn.execute(f"UPDATE devices SET {sets} WHERE id=?",
                     list(data.values()) + [dbmod.now_iso(), device_id])
    except Exception as exc:
        if "UNIQUE" in str(exc):
            raise ValueError(f"hostname already exists: {data['hostname']}")
        raise
    dbmod.audit(conn, "device_updated", data["hostname"])
    conn.commit()
    return device_id


def delete_device(conn, device_id):
    dev = get_device(conn, device_id)
    if dev is None:
        return False
    conn.execute("DELETE FROM tasks WHERE device_id=?", (device_id,))
    conn.execute("DELETE FROM devices WHERE id=?", (device_id,))
    dbmod.audit(conn, "device_deleted", dev["hostname"])
    conn.commit()
    return True


def _enrich(row):
    d = dict(row)
    result = posture.evaluate(d)
    d.update(score=result["score"], compliance=result["compliance"],
             grade=result["grade"], findings=result["findings"])
    return d


def get_device(conn, device_id):
    row = conn.execute("SELECT * FROM devices WHERE id=?", (device_id,)).fetchone()
    return _enrich(row) if row else None


def get_by_hostname(conn, hostname):
    row = conn.execute("SELECT * FROM devices WHERE hostname=?", (hostname,)).fetchone()
    return _enrich(row) if row else None


def list_devices(conn, status=None, department=None, os_name=None, search=None):
    sql, params = "SELECT * FROM devices WHERE 1=1", []
    if status:
        sql += " AND status=?"; params.append(status)
    if department:
        sql += " AND department=?"; params.append(department)
    if os_name:
        sql += " AND os=?"; params.append(os_name)
    if search:
        sql += " AND (hostname LIKE ? OR owner LIKE ?)"
        params += [f"%{search}%", f"%{search}%"]
    sql += " ORDER BY hostname"
    return [_enrich(r) for r in conn.execute(sql, params).fetchall()]


def dashboard_metrics(conn, today):
    """today: ISO date string, for overdue counting."""
    import tasks as taskmod
    devices = list_devices(conn)
    active = [d for d in devices if d["status"] == "active"]
    scored = active or devices
    compliance_counts = Counter(d["compliance"] for d in scored)
    check_failures = Counter()
    for d in scored:
        for f in d["findings"]:
            if f["status"] == "fail":
                check_failures[f["label"]] += 1
    all_tasks = taskmod.list_tasks(conn)
    return {
        "total_devices": len(devices),
        "active_devices": len(active),
        "org_score": posture.org_score(d["score"] for d in scored),
        "org_grade": posture.grade(posture.org_score(d["score"] for d in scored)),
        "compliant": compliance_counts.get("compliant", 0),
        "at_risk": compliance_counts.get("at-risk", 0),
        "non_compliant": compliance_counts.get("non-compliant", 0),
        "by_os": dict(Counter(d["os"] for d in devices)),
        "by_department": dict(Counter(d["department"] or "Unassigned" for d in devices)),
        "by_type": dict(Counter(d["device_type"] for d in devices)),
        "by_status": dict(Counter(d["status"] for d in devices)),
        "worst_devices": sorted(scored, key=lambda d: d["score"])[:5],
        "best_devices": sorted(scored, key=lambda d: -d["score"])[:5],
        "check_failures": dict(check_failures.most_common()),
        "open_tasks": sum(1 for t in all_tasks if t["status"] == "open"),
        "overdue_tasks": len(taskmod.overdue_tasks(conn, today)),
        "unencrypted": sum(1 for d in scored if not d["disk_encryption"]),
        "no_antivirus": sum(1 for d in scored if not d["antivirus"]),
        "stale_patches": sum(1 for d in scored
                              if d["patch_age_days"] is None or d["patch_age_days"] > 30),
    }
