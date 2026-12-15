"""Remediation tasks with due dates and overdue detection."""
from datetime import date, timedelta

import db as dbmod
import posture

PRIORITIES = ["low", "medium", "high", "critical"]
STATUSES = ["open", "done"]


def _validate_date(value):
    if not value:
        return ""
    date.fromisoformat(value)  # raises ValueError on bad format
    return value


def add_task(conn, title, device_id=None, check_key="", priority="medium",
             assignee="", due_date=""):
    title = (title or "").strip()
    if not title:
        raise ValueError("task title is required")
    if priority not in PRIORITIES:
        raise ValueError(f"priority must be one of {PRIORITIES}")
    due_date = _validate_date(due_date)
    cur = conn.execute(
        "INSERT INTO tasks(device_id,title,check_key,priority,status,assignee,"
        "due_date,created_at) VALUES (?,?,?,?, 'open', ?,?,?)",
        (device_id, title, check_key, priority, assignee.strip(), due_date,
         dbmod.now_iso()))
    dbmod.audit(conn, "task_added", title)
    conn.commit()
    return cur.lastrowid


def list_tasks(conn, status=None, device_id=None):
    sql = ("SELECT t.*, d.hostname FROM tasks t "
           "LEFT JOIN devices d ON d.id=t.device_id WHERE 1=1")
    params = []
    if status:
        sql += " AND t.status=?"; params.append(status)
    if device_id:
        sql += " AND t.device_id=?"; params.append(device_id)
    sql += " ORDER BY CASE t.status WHEN 'open' THEN 0 ELSE 1 END, t.due_date, t.id"
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


def get_task(conn, task_id):
    row = conn.execute(
        "SELECT t.*, d.hostname FROM tasks t LEFT JOIN devices d ON d.id=t.device_id "
        "WHERE t.id=?", (task_id,)).fetchone()
    return dict(row) if row else None


def is_overdue(task, today):
    return (task["status"] == "open" and bool(task.get("due_date"))
            and task["due_date"] < today)


def overdue_tasks(conn, today):
    return [t for t in list_tasks(conn, status="open") if is_overdue(t, today)]


def complete_task(conn, task_id):
    task = get_task(conn, task_id)
    if task is None:
        return False
    conn.execute("UPDATE tasks SET status='done', completed_at=? WHERE id=?",
                 (dbmod.now_iso(), task_id))
    dbmod.audit(conn, "task_completed", task["title"])
    conn.commit()
    return True


def reopen_task(conn, task_id):
    task = get_task(conn, task_id)
    if task is None:
        return False
    conn.execute("UPDATE tasks SET status='open', completed_at='' WHERE id=?", (task_id,))
    dbmod.audit(conn, "task_reopened", task["title"])
    conn.commit()
    return True


def delete_task(conn, task_id):
    cur = conn.execute("DELETE FROM tasks WHERE id=?", (task_id,))
    conn.commit()
    return cur.rowcount > 0


def priority_for(check_key, status):
    if check_key in ("disk_encryption", "antivirus") and status == "fail":
        return "critical"
    if status == "fail":
        return "high"
    return "medium"


def generate_tasks_for_device(conn, device, today=None, due_in_days=14):
    """Create open tasks for failing/warning checks, skipping duplicates."""
    today = today or date.today().isoformat()
    due = (date.fromisoformat(today) + timedelta(days=due_in_days)).isoformat()
    existing = {(t["device_id"], t["check_key"])
                for t in list_tasks(conn, status="open")}
    created = []
    for finding in posture.failing_checks(device):
        if (device["id"], finding["key"]) in existing:
            continue
        title = f"{device['hostname']}: {finding['remediation']}"
        tid = add_task(conn, title, device_id=device["id"],
                       check_key=finding["key"],
                       priority=priority_for(finding["key"], finding["status"]),
                       assignee=device.get("owner", ""), due_date=due)
        created.append(tid)
    return created


def generate_all_tasks(conn, devices, today=None):
    created = []
    for device in devices:
        if device["status"] == "active":
            created += generate_tasks_for_device(conn, device, today=today)
    return created
