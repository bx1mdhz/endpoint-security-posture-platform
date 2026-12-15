"""DEMO seed data: a fictional small business in Agadir. Not real devices."""
from datetime import date, timedelta

import db as dbmod
import devices as devmod
import tasks as taskmod

# hostname, type, os, dept, owner, enc, fw, av, patch_days, lock, admins, backup, edr
DEMO_DEVICES = [
    ("DEMO-AGD-LT-01", "laptop", "Windows", "Management", "Yasmine", 1, 1, 1, 5, 1, 1, 1, 1),
    ("DEMO-AGD-LT-02", "laptop", "Windows", "Accounting", "Omar", 1, 1, 1, 12, 1, 1, 1, 0),
    ("DEMO-AGD-LT-03", "laptop", "macOS", "Design", "Salma", 1, 1, 1, 9, 1, 1, 1, 1),
    ("DEMO-AGD-LT-04", "laptop", "Windows", "Sales", "Karim", 0, 1, 1, 45, 0, 2, 0, 0),
    ("DEMO-AGD-LT-05", "laptop", "Windows", "Sales", "Nadia", 1, 0, 1, 20, 1, 1, 1, 0),
    ("DEMO-AGD-DT-01", "desktop", "Windows", "Accounting", "Hassan", 0, 1, 0, 80, 0, 3, 0, 0),
    ("DEMO-AGD-DT-02", "desktop", "Linux", "IT", "Mehdi", 1, 1, 1, 3, 1, 1, 1, 1),
    ("DEMO-AGD-DT-03", "desktop", "Windows", "Reception", "Fatima", 0, 1, 1, 35, 1, 2, 0, 0),
    ("DEMO-AGD-SRV-01", "server", "Linux", "IT", "Mehdi", 1, 1, 1, 7, 1, 1, 1, 1),
    ("DEMO-AGD-SRV-02", "server", "Windows", "IT", "Mehdi", 1, 1, 1, 55, 1, 2, 1, 1),
    ("DEMO-AGD-WS-01", "workstation", "Windows", "Design", "Salma", 1, 1, 1, 15, 1, 1, 1, 1),
    ("DEMO-AGD-LT-06", "laptop", "Windows", "Support", "Youssef", 0, 0, 0, 120, 0, 4, 0, 0),
    ("DEMO-AGD-LT-07", "laptop", "ChromeOS", "Support", "Aicha", 1, 1, 1, 6, 1, 1, 0, 0),
    ("DEMO-AGD-DT-04", "desktop", "Windows", "Warehouse", "Rachid", 0, 1, 1, 65, 0, 2, 0, 0),
]


def load_demo(conn, today=None):
    """Replace all data with the DEMO set. Returns summary dict."""
    today = today or date.today().isoformat()
    dbmod.clear_all(conn)
    for (host, dtype, os_name, dept, owner, enc, fw, av, patch,
         lock, admins, backup, edr) in DEMO_DEVICES:
        devmod.add_device(
            conn, host, device_type=dtype, os_name=os_name, department=dept,
            owner=owner, location="Agadir (DEMO)", status="active",
            disk_encryption=enc, firewall=fw, antivirus=av, patch_age_days=patch,
            screen_lock=lock, admin_users=admins, backup=backup, edr=edr,
            last_seen=today, notes="DEMO device — fictional, safe to delete.")
    devices = devmod.list_devices(conn)
    created = taskmod.generate_all_tasks(conn, devices, today=today)
    # Make a few tasks overdue so the dashboard shows the overdue state.
    overdue_due = (date.fromisoformat(today) - timedelta(days=5)).isoformat()
    for task in taskmod.list_tasks(conn, status="open")[:3]:
        conn.execute("UPDATE tasks SET due_date=? WHERE id=?", (overdue_due, task["id"]))
    conn.commit()
    dbmod.audit(conn, "demo_loaded", f"{len(devices)} DEMO devices, {len(created)} tasks")
    conn.commit()
    return {"devices": len(devices), "tasks": len(created)}
