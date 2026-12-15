import cli


def test_dashboard_empty(client):
    response = client.get("/")
    assert response.status_code == 200
    assert b"Organisation score" in response.data
    assert b"No devices yet" in response.data


def test_load_demo_and_dashboard(client):
    response = client.post("/demo")
    assert response.status_code == 302
    page = client.get("/").data
    assert b"69/100" in page
    assert b"DEMO-AGD-LT-06" in page


def test_devices_page_and_add(client):
    client.post("/demo")
    assert b"DEMO-AGD-SRV-01" in client.get("/devices").data
    response = client.post("/devices", data={
        "hostname": "LT-NEW", "device_type": "laptop", "os": "Windows",
        "department": "IT", "disk_encryption": "on", "patch_age_days": "4",
        "admin_users": "1"})
    assert response.status_code == 302
    assert b"LT-NEW" in client.get("/devices").data


def test_add_duplicate_shows_error(client):
    client.post("/demo")
    response = client.post("/devices", data={"hostname": "DEMO-AGD-LT-01"})
    assert response.status_code == 200
    assert b"already exists" in response.data


def test_device_detail_and_checks(client):
    client.post("/demo")
    page = client.get("/devices/1").data
    assert b"Posture checks" in page
    assert b"Disk encryption" in page


def test_device_detail_404(client):
    assert client.get("/devices/9999").status_code == 404


def test_device_update_and_delete(client):
    client.post("/devices", data={"hostname": "LT-DEL"})
    response = client.post("/devices/1", data={
        "hostname": "LT-DEL", "device_type": "laptop", "os": "Linux",
        "status": "active", "disk_encryption": "on", "firewall": "on",
        "antivirus": "on", "screen_lock": "on", "backup": "on", "edr": "on",
        "patch_age_days": "1", "admin_users": "1"})
    assert response.status_code == 302
    assert b"100/100" in client.get("/devices/1").data
    client.post("/devices/1", data={"action": "delete"})
    assert client.get("/devices/1").status_code == 404


def test_generate_tasks_from_device(client):
    client.post("/devices", data={"hostname": "LT-BAD", "patch_age_days": "300",
                                  "admin_users": "6"})
    client.post("/devices/1", data={"action": "generate_tasks"})
    assert b"LT-BAD" in client.get("/tasks").data


def test_tasks_page_add_complete(client):
    client.post("/tasks", data={"title": "Manual task", "priority": "high",
                                "due_date": "2020-01-01"})
    page = client.get("/tasks").data
    assert b"Manual task" in page
    assert b"OVERDUE" in page
    client.post("/tasks/1/complete")
    assert b"OVERDUE" not in client.get("/tasks").data
    client.post("/tasks/1/reopen")
    assert b"OVERDUE" in client.get("/tasks").data
    client.post("/tasks/1/delete")
    assert b"Manual task" not in client.get("/tasks").data


def test_task_bad_action_404(client):
    assert client.post("/tasks/1/explode").status_code == 404


def test_reports_pages(client):
    client.post("/demo")
    assert b"Endpoint Security Posture Report" in client.get("/reports").data
    md = client.get("/reports/markdown")
    assert md.status_code == 200
    assert b"69/100" in md.data
    assert "attachment" in md.headers["Content-Disposition"]
    csv_resp = client.get("/reports/devices.csv")
    assert csv_resp.mimetype == "text/csv"
    assert b"DEMO-AGD-LT-01" in csv_resp.data
    assert b"overdue" in client.get("/reports/tasks.csv").data


def test_history_page(client):
    client.post("/demo")
    page = client.get("/history").data
    assert b"demo_loaded" in page


def test_signature_and_css_served(client):
    assert client.get("/static/signature.svg").status_code == 200
    assert client.get("/static/style.css").status_code == 200


def test_cli_demo_and_list(tmp_path, capsys):
    db = str(tmp_path / "cli.db")
    assert cli.main(["--db", db, "demo"]) == 0
    out = capsys.readouterr().out
    assert "14 devices" in out
    assert "69/100" in out
    assert cli.main(["--db", db, "list"]) == 0
    assert "DEMO-AGD-LT-06" in capsys.readouterr().out


def test_cli_add_device_and_report(tmp_path, capsys):
    db = str(tmp_path / "cli2.db")
    assert cli.main(["--db", db, "add-device", "LT-CLI", "--disk-encryption",
                     "--firewall", "--antivirus", "--screen-lock", "--backup",
                     "--edr", "--patch-age-days", "2", "--admin-users", "1"]) == 0
    assert "score=100" in capsys.readouterr().out
    assert cli.main(["--db", db, "report"]) == 0
    assert "LT-CLI" in capsys.readouterr().out
    assert cli.main(["--db", db, "report", "--format", "csv"]) == 0
    assert "hostname,type,os" in capsys.readouterr().out


def test_cli_add_duplicate_fails(tmp_path, capsys):
    db = str(tmp_path / "cli3.db")
    assert cli.main(["--db", db, "add-device", "LT-DUP"]) == 0
    assert cli.main(["--db", db, "add-device", "LT-DUP"]) == 1
    assert "already exists" in capsys.readouterr().err


def test_cli_stats_and_tasks(tmp_path, capsys):
    db = str(tmp_path / "cli4.db")
    cli.main(["--db", db, "seed"])
    capsys.readouterr()
    assert cli.main(["--db", db, "stats"]) == 0
    assert "Overdue: 3" in capsys.readouterr().out
    assert cli.main(["--db", db, "tasks"]) == 0
    assert "OVERDUE" in capsys.readouterr().out
