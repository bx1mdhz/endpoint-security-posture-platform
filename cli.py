#!/usr/bin/env python3
"""CLI: seed/demo, list, add-device, tasks, report, stats."""
import argparse
import sys
from datetime import date

import db as dbmod
import demo_data
import devices as devmod
import reports as rep
import tasks as taskmod


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Endpoint Security Posture Platform (defensive, own devices only)")
    parser.add_argument("--db", default=None, help="SQLite database path")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("seed", help="load DEMO data (14 fictional Agadir devices)")
    sub.add_parser("demo", help="alias for seed, then print stats")
    sub.add_parser("list", help="list devices with scores")
    sub.add_parser("stats", help="dashboard metrics")
    sub.add_parser("tasks", help="list remediation tasks")
    report = sub.add_parser("report", help="print a report")
    report.add_argument("--format", choices=["markdown", "csv", "tasks-csv"],
                        default="markdown")
    add = sub.add_parser("add-device", help="add a device")
    add.add_argument("hostname")
    add.add_argument("--type", dest="device_type", default="laptop",
                     choices=devmod.DEVICE_TYPES)
    add.add_argument("--os", dest="os_name", default="Windows", choices=devmod.OSES)
    add.add_argument("--department", default="")
    add.add_argument("--owner", default="")
    add.add_argument("--patch-age-days", type=int, default=None)
    add.add_argument("--admin-users", type=int, default=None)
    for flag in ("disk-encryption", "firewall", "antivirus", "screen-lock",
                 "backup", "edr"):
        add.add_argument(f"--{flag}", action="store_true")
    args = parser.parse_args(argv)
    today = date.today().isoformat()
    with dbmod.get_db(args.db) as conn:
        if args.command in ("seed", "demo"):
            summary = demo_data.load_demo(conn, today)
            print(f"DEMO loaded: {summary['devices']} devices, "
                  f"{summary['tasks']} remediation tasks.")
            if args.command == "demo":
                _print_stats(conn, today)
        elif args.command == "list":
            for d in devmod.list_devices(conn):
                print(f"{d['hostname']:<18} {d['os']:<9} {d['department']:<12} "
                      f"score={d['score']:>3} {d['compliance']}")
        elif args.command == "stats":
            _print_stats(conn, today)
        elif args.command == "tasks":
            for t in taskmod.list_tasks(conn):
                mark = " OVERDUE" if taskmod.is_overdue(t, today) else ""
                print(f"[{t['status']}] ({t['priority']}) {t['title']} "
                      f"due={t['due_date'] or '-'}{mark}")
        elif args.command == "report":
            if args.format == "csv":
                print(rep.devices_csv(conn), end="")
            elif args.format == "tasks-csv":
                print(rep.tasks_csv(conn, today), end="")
            else:
                print(rep.markdown_report(conn, today))
        elif args.command == "add-device":
            try:
                device_id = devmod.add_device(
                    conn, args.hostname, device_type=args.device_type,
                    os_name=args.os_name, department=args.department,
                    owner=args.owner, patch_age_days=args.patch_age_days,
                    admin_users=args.admin_users,
                    disk_encryption=args.disk_encryption, firewall=args.firewall,
                    antivirus=args.antivirus, screen_lock=args.screen_lock,
                    backup=args.backup, edr=args.edr)
            except ValueError as exc:
                print(f"Error: {exc}", file=sys.stderr)
                return 1
            device = devmod.get_device(conn, device_id)
            print(f"Added {device['hostname']} (id={device_id}, "
                  f"score={device['score']}, {device['compliance']})")
    return 0


def _print_stats(conn, today):
    m = devmod.dashboard_metrics(conn, today)
    print(f"Organisation score: {m['org_score']}/100 (grade {m['org_grade']})")
    print(f"Devices: {m['total_devices']} total, {m['active_devices']} active")
    print(f"Compliant: {m['compliant']}  At-risk: {m['at_risk']}  "
          f"Non-compliant: {m['non_compliant']}")
    print(f"By OS: {m['by_os']}")
    print(f"By department: {m['by_department']}")
    print(f"Open tasks: {m['open_tasks']}  Overdue: {m['overdue_tasks']}")
    if m["worst_devices"]:
        worst = m["worst_devices"][0]
        print(f"Worst device: {worst['hostname']} (score {worst['score']})")


if __name__ == "__main__":
    sys.exit(main())
