import pytest

import db as dbmod
import devices as devmod
from conftest import TODAY

GOOD = dict(device_type="laptop", os_name="Windows", department="IT", owner="Sara",
            disk_encryption=1, firewall=1, antivirus=1, patch_age_days=3,
            screen_lock=1, admin_users=1, backup=1, edr=1)


def test_add_and_get_device(conn):
    device_id = devmod.add_device(conn, "LT-01", **GOOD)
    device = devmod.get_device(conn, device_id)
    assert device["hostname"] == "LT-01"
    assert device["score"] == 100
    assert device["compliance"] == "compliant"


def test_hostname_required(conn):
    with pytest.raises(ValueError):
        devmod.add_device(conn, "  ")


def test_duplicate_hostname_rejected(conn):
    devmod.add_device(conn, "LT-01")
    with pytest.raises(ValueError, match="already exists"):
        devmod.add_device(conn, "LT-01")


@pytest.mark.parametrize("kw", [
    dict(device_type="phone"), dict(os_name="Solaris"), dict(status="lost"),
    dict(patch_age_days=-1), dict(admin_users="many")])
def test_invalid_values_rejected(conn, kw):
    with pytest.raises(ValueError):
        devmod.add_device(conn, "LT-02", **kw)


def test_bool_string_forms(conn):
    device_id = devmod.add_device(conn, "LT-03", disk_encryption="on",
                                  firewall="yes", antivirus=0)
    device = devmod.get_device(conn, device_id)
    assert device["disk_encryption"] == 1
    assert device["firewall"] == 1
    assert device["antivirus"] == 0


def test_update_device(conn):
    device_id = devmod.add_device(conn, "LT-04")
    devmod.update_device(conn, device_id, "LT-04", **GOOD)
    assert devmod.get_device(conn, device_id)["score"] == 100


def test_update_missing_device(conn):
    with pytest.raises(ValueError):
        devmod.update_device(conn, 999, "LT-X")


def test_delete_device(conn):
    device_id = devmod.add_device(conn, "LT-05")
    assert devmod.delete_device(conn, device_id) is True
    assert devmod.get_device(conn, device_id) is None
    assert devmod.delete_device(conn, device_id) is False


def test_get_by_hostname(conn):
    devmod.add_device(conn, "SRV-01", device_type="server", os_name="Linux")
    assert devmod.get_by_hostname(conn, "SRV-01")["device_type"] == "server"
    assert devmod.get_by_hostname(conn, "nope") is None


def test_list_filters(conn):
    devmod.add_device(conn, "A-01", department="IT", os_name="Linux", owner="Sara")
    devmod.add_device(conn, "B-01", department="Sales", status="retired")
    assert len(devmod.list_devices(conn)) == 2
    assert len(devmod.list_devices(conn, department="IT")) == 1
    assert len(devmod.list_devices(conn, os_name="Linux")) == 1
    assert len(devmod.list_devices(conn, status="retired")) == 1
    assert len(devmod.list_devices(conn, search="sara")) == 1
    assert len(devmod.list_devices(conn, search="B-0")) == 1


def test_audit_log_records_actions(conn):
    device_id = devmod.add_device(conn, "LT-06")
    devmod.delete_device(conn, device_id)
    actions = [a["action"] for a in dbmod.recent_audit(conn)]
    assert "device_added" in actions
    assert "device_deleted" in actions


def test_dashboard_metrics_empty(conn):
    m = devmod.dashboard_metrics(conn, TODAY)
    assert m["total_devices"] == 0
    assert m["org_score"] == 0
    assert m["worst_devices"] == []


def test_dashboard_metrics_demo(demo_conn):
    m = devmod.dashboard_metrics(demo_conn, TODAY)
    assert m["total_devices"] == 14
    assert m["active_devices"] == 14
    assert m["org_score"] == 69
    assert m["compliant"] == 7
    assert m["at_risk"] == 2
    assert m["non_compliant"] == 5
    assert m["by_os"] == {"Windows": 10, "Linux": 2, "macOS": 1, "ChromeOS": 1}
    assert m["by_department"]["IT"] == 3
    assert m["worst_devices"][0]["hostname"] == "DEMO-AGD-LT-06"
    assert m["worst_devices"][0]["score"] == 0
    assert m["best_devices"][0]["score"] == 100
    assert m["overdue_tasks"] == 3
    assert m["open_tasks"] == 41
    assert m["unencrypted"] == 5
    assert m["no_antivirus"] == 2


def test_demo_devices_all_labelled(demo_conn):
    for device in devmod.list_devices(demo_conn):
        assert device["hostname"].startswith("DEMO-")
        assert "DEMO" in device["notes"]


def test_demo_reload_is_idempotent(demo_conn):
    import demo_data
    summary = demo_data.load_demo(demo_conn, TODAY)
    assert summary == {"devices": 14, "tasks": 41}
    assert len(devmod.list_devices(demo_conn)) == 14
