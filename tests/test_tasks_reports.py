import pytest

import devices as devmod
import reports as rep
import tasks as taskmod
from conftest import TODAY


def test_add_and_list_task(conn):
    task_id = taskmod.add_task(conn, "Enable encryption", priority="high",
                               due_date="2026-12-20")
    tasks = taskmod.list_tasks(conn)
    assert tasks[0]["id"] == task_id
    assert tasks[0]["status"] == "open"


def test_task_title_required(conn):
    with pytest.raises(ValueError):
        taskmod.add_task(conn, "")


def test_task_bad_priority_and_date(conn):
    with pytest.raises(ValueError):
        taskmod.add_task(conn, "X", priority="urgent!!")
    with pytest.raises(ValueError):
        taskmod.add_task(conn, "X", due_date="20-12-2026")


def test_overdue_detection(conn):
    taskmod.add_task(conn, "Late", due_date="2026-12-01")
    taskmod.add_task(conn, "Future", due_date="2026-12-31")
    taskmod.add_task(conn, "No date")
    overdue = taskmod.overdue_tasks(conn, TODAY)
    assert [t["title"] for t in overdue] == ["Late"]


def test_due_today_is_not_overdue(conn):
    taskmod.add_task(conn, "Today", due_date=TODAY)
    assert taskmod.overdue_tasks(conn, TODAY) == []


def test_complete_and_reopen(conn):
    task_id = taskmod.add_task(conn, "Late", due_date="2026-12-01")
    assert taskmod.complete_task(conn, task_id) is True
    assert taskmod.overdue_tasks(conn, TODAY) == []
    assert taskmod.get_task(conn, task_id)["completed_at"]
    assert taskmod.reopen_task(conn, task_id) is True
    assert len(taskmod.overdue_tasks(conn, TODAY)) == 1


def test_complete_missing_task(conn):
    assert taskmod.complete_task(conn, 999) is False
    assert taskmod.delete_task(conn, 999) is False


def test_generate_tasks_for_bad_device(conn):
    device_id = devmod.add_device(conn, "BAD-01", patch_age_days=200, admin_users=5)
    device = devmod.get_device(conn, device_id)
    created = taskmod.generate_tasks_for_device(conn, device, today=TODAY)
    assert len(created) == 8  # every check fails
    priorities = {t["check_key"]: t["priority"] for t in taskmod.list_tasks(conn)}
    assert priorities["disk_encryption"] == "critical"
    assert priorities["antivirus"] == "critical"
    assert priorities["firewall"] == "high"


def test_generate_tasks_no_duplicates(conn):
    device_id = devmod.add_device(conn, "BAD-02")
    device = devmod.get_device(conn, device_id)
    first = taskmod.generate_tasks_for_device(conn, device, today=TODAY)
    second = taskmod.generate_tasks_for_device(conn, device, today=TODAY)
    assert first and second == []


def test_generate_tasks_perfect_device_none(conn):
    device_id = devmod.add_device(
        conn, "GOOD-01", disk_encryption=1, firewall=1, antivirus=1,
        patch_age_days=1, screen_lock=1, admin_users=1, backup=1, edr=1)
    device = devmod.get_device(conn, device_id)
    assert taskmod.generate_tasks_for_device(conn, device, today=TODAY) == []


def test_generated_task_due_date(conn):
    device_id = devmod.add_device(conn, "BAD-03")
    device = devmod.get_device(conn, device_id)
    taskmod.generate_tasks_for_device(conn, device, today=TODAY, due_in_days=7)
    assert taskmod.list_tasks(conn)[0]["due_date"] == "2026-12-22"


def test_deleting_device_removes_tasks(conn):
    device_id = devmod.add_device(conn, "BAD-04")
    taskmod.add_task(conn, "Fix it", device_id=device_id)
    devmod.delete_device(conn, device_id)
    assert taskmod.list_tasks(conn) == []


def test_markdown_report_demo(demo_conn):
    report = rep.markdown_report(demo_conn, TODAY)
    assert "# Endpoint Security Posture Report" in report
    assert "69/100" in report
    assert "DEMO-AGD-LT-06" in report
    assert "Overdue remediation tasks" in report
    assert "KADIM Mohamed" in report


def test_markdown_report_empty(conn):
    report = rep.markdown_report(conn, TODAY)
    assert "0/100" in report
    assert "None. Good work." in report


def test_devices_csv(demo_conn):
    csv_text = rep.devices_csv(demo_conn)
    lines = csv_text.strip().splitlines()
    assert lines[0].startswith("hostname,type,os")
    assert len(lines) == 15  # header + 14 devices
    assert "DEMO-AGD-LT-01" in csv_text


def test_tasks_csv_overdue_flag(demo_conn):
    csv_text = rep.tasks_csv(demo_conn, TODAY)
    lines = csv_text.strip().splitlines()
    assert len(lines) == 42  # header + 41 tasks
    assert csv_text.count(",yes") == 3
