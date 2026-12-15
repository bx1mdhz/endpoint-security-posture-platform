"""Markdown and CSV reports."""
import csv
import io

import devices as devmod
import tasks as taskmod


def devices_csv(conn):
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["hostname", "type", "os", "os_version", "department", "owner",
                     "location", "status", "score", "grade", "compliance",
                     "disk_encryption", "firewall", "antivirus", "patch_age_days",
                     "screen_lock", "admin_users", "backup", "edr", "last_seen"])
    for d in devmod.list_devices(conn):
        writer.writerow([d["hostname"], d["device_type"], d["os"], d["os_version"],
                         d["department"], d["owner"], d["location"], d["status"],
                         d["score"], d["grade"], d["compliance"],
                         d["disk_encryption"], d["firewall"], d["antivirus"],
                         d["patch_age_days"], d["screen_lock"], d["admin_users"],
                         d["backup"], d["edr"], d["last_seen"]])
    return out.getvalue()


def tasks_csv(conn, today):
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["id", "hostname", "title", "check", "priority", "status",
                     "assignee", "due_date", "overdue"])
    for t in taskmod.list_tasks(conn):
        writer.writerow([t["id"], t.get("hostname") or "", t["title"], t["check_key"],
                         t["priority"], t["status"], t["assignee"], t["due_date"],
                         "yes" if taskmod.is_overdue(t, today) else "no"])
    return out.getvalue()


def markdown_report(conn, today):
    m = devmod.dashboard_metrics(conn, today)
    devices = devmod.list_devices(conn)
    overdue = taskmod.overdue_tasks(conn, today)
    lines = [
        "# Endpoint Security Posture Report",
        "",
        f"Generated: {today}  ·  Defensive report on your own recorded devices.",
        "",
        "## Organisation summary",
        "",
        f"- **Organisation score:** {m['org_score']}/100 (grade {m['org_grade']})",
        f"- **Devices:** {m['total_devices']} total, {m['active_devices']} active",
        f"- **Compliant:** {m['compliant']}  ·  **At-risk:** {m['at_risk']}  ·  "
        f"**Non-compliant:** {m['non_compliant']}",
        f"- **Unencrypted disks:** {m['unencrypted']}  ·  "
        f"**No antivirus:** {m['no_antivirus']}  ·  "
        f"**Stale patches (>30 days):** {m['stale_patches']}",
        f"- **Open tasks:** {m['open_tasks']}  ·  **Overdue tasks:** {m['overdue_tasks']}",
        "",
        "## Devices by OS",
        "",
    ]
    lines += [f"- {k}: {v}" for k, v in sorted(m["by_os"].items())] or ["- None"]
    lines += ["", "## Devices by department", ""]
    lines += [f"- {k}: {v}" for k, v in sorted(m["by_department"].items())] or ["- None"]
    lines += ["", "## Most common failed checks", ""]
    lines += [f"- {k}: {v} device(s)" for k, v in m["check_failures"].items()] or ["- None"]
    lines += ["", "## Devices (worst first)", "",
              "| Hostname | Type | OS | Department | Score | Compliance |",
              "|---|---|---|---|---|---|"]
    for d in sorted(devices, key=lambda x: x["score"]):
        lines.append(f"| {d['hostname']} | {d['device_type']} | {d['os']} | "
                     f"{d['department'] or '-'} | {d['score']} | {d['compliance']} |")
    lines += ["", "## Overdue remediation tasks", ""]
    if overdue:
        lines += [f"- [{t['priority']}] {t['title']} (due {t['due_date']}, "
                  f"assignee: {t['assignee'] or 'unassigned'})" for t in overdue]
    else:
        lines.append("- None. Good work.")
    lines += ["", "---", "Endpoint Security Posture Platform — by KADIM Mohamed. "
              "Defensive use on devices you own or manage only.", ""]
    return "\n".join(lines)
