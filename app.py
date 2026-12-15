#!/usr/bin/env python3
"""Flask web UI — Endpoint Security Posture Platform, port 3131.

Defensive inventory of your own devices only; nothing is scanned.
"""
from datetime import date

from flask import Flask, Response, abort, redirect, render_template, request, url_for

import db as dbmod
import demo_data
import devices as devmod
import reports as rep
import tasks as taskmod

app = Flask(__name__)


def conn():
    return dbmod.get_db()


def today():
    return date.today().isoformat()


def _form_device():
    form = request.form
    return dict(
        device_type=form.get("device_type", "laptop"),
        os_name=form.get("os", "Windows"),
        os_version=form.get("os_version", ""), department=form.get("department", ""),
        owner=form.get("owner", ""), location=form.get("location", ""),
        status=form.get("status", "active"),
        disk_encryption=form.get("disk_encryption"), firewall=form.get("firewall"),
        antivirus=form.get("antivirus"), patch_age_days=form.get("patch_age_days"),
        screen_lock=form.get("screen_lock"), admin_users=form.get("admin_users"),
        backup=form.get("backup"), edr=form.get("edr"),
        last_seen=form.get("last_seen", ""), notes=form.get("notes", ""))


@app.route("/")
def dashboard():
    with conn() as c:
        metrics = devmod.dashboard_metrics(c, today())
        audit = dbmod.recent_audit(c, 10)
        overdue = taskmod.overdue_tasks(c, today())[:5]
    return render_template("dashboard.html", m=metrics, audit=audit,
                           overdue=overdue, today=today())


@app.route("/demo", methods=["POST"])
def load_demo():
    with conn() as c:
        demo_data.load_demo(c, today())
    return redirect(url_for("dashboard"))


@app.route("/devices", methods=["GET", "POST"])
def device_list():
    error = None
    with conn() as c:
        if request.method == "POST":
            try:
                devmod.add_device(c, request.form.get("hostname", ""), **_form_device())
                return redirect(url_for("device_list"))
            except ValueError as exc:
                error = str(exc)
        devices = devmod.list_devices(
            c, status=request.args.get("status") or None,
            department=request.args.get("department") or None,
            os_name=request.args.get("os") or None,
            search=request.args.get("q") or None)
    return render_template("devices.html", devices=devices, error=error,
                           types=devmod.DEVICE_TYPES, oses=devmod.OSES,
                           statuses=devmod.STATUSES)


@app.route("/devices/<int:device_id>", methods=["GET", "POST"])
def device_detail(device_id):
    error = None
    with conn() as c:
        if request.method == "POST":
            action = request.form.get("action")
            try:
                if action == "delete":
                    devmod.delete_device(c, device_id)
                    return redirect(url_for("device_list"))
                if action == "generate_tasks":
                    device = devmod.get_device(c, device_id)
                    if device:
                        taskmod.generate_tasks_for_device(c, device, today=today())
                    return redirect(url_for("device_detail", device_id=device_id))
                devmod.update_device(c, device_id,
                                     request.form.get("hostname", ""), **_form_device())
                return redirect(url_for("device_detail", device_id=device_id))
            except ValueError as exc:
                error = str(exc)
        device = devmod.get_device(c, device_id)
        if device is None:
            abort(404)
        tasks = taskmod.list_tasks(c, device_id=device_id)
    return render_template("device_detail.html", d=device, tasks=tasks, error=error,
                           types=devmod.DEVICE_TYPES, oses=devmod.OSES,
                           statuses=devmod.STATUSES, today=today())


@app.route("/tasks", methods=["GET", "POST"])
def task_list():
    error = None
    with conn() as c:
        if request.method == "POST":
            try:
                if request.form.get("action") == "generate_all":
                    taskmod.generate_all_tasks(c, devmod.list_devices(c), today=today())
                else:
                    device_id = request.form.get("device_id") or None
                    taskmod.add_task(
                        c, request.form.get("title", ""),
                        device_id=int(device_id) if device_id else None,
                        priority=request.form.get("priority", "medium"),
                        assignee=request.form.get("assignee", ""),
                        due_date=request.form.get("due_date", ""))
                return redirect(url_for("task_list"))
            except ValueError as exc:
                error = str(exc)
        tasks = taskmod.list_tasks(c, status=request.args.get("status") or None)
        devices = devmod.list_devices(c)
    for t in tasks:
        t["overdue"] = taskmod.is_overdue(t, today())
    return render_template("tasks.html", tasks=tasks, devices=devices, error=error,
                           priorities=taskmod.PRIORITIES, today=today())


@app.route("/tasks/<int:task_id>/<action>", methods=["POST"])
def task_action(task_id, action):
    with conn() as c:
        if action == "complete":
            taskmod.complete_task(c, task_id)
        elif action == "reopen":
            taskmod.reopen_task(c, task_id)
        elif action == "delete":
            taskmod.delete_task(c, task_id)
        else:
            abort(404)
    return redirect(request.referrer or url_for("task_list"))


@app.route("/history")
def history():
    with conn() as c:
        audit = dbmod.recent_audit(c, 100)
    return render_template("history.html", audit=audit)


@app.route("/reports")
def reports_page():
    with conn() as c:
        report = rep.markdown_report(c, today())
    return render_template("reports.html", report=report)


@app.route("/reports/markdown")
def report_markdown():
    with conn() as c:
        body = rep.markdown_report(c, today())
    return Response(body, mimetype="text/markdown", headers={
        "Content-Disposition": "attachment; filename=endpoint-posture-report.md"})


@app.route("/reports/devices.csv")
def report_devices_csv():
    with conn() as c:
        body = rep.devices_csv(c)
    return Response(body, mimetype="text/csv", headers={
        "Content-Disposition": "attachment; filename=devices.csv"})


@app.route("/reports/tasks.csv")
def report_tasks_csv():
    with conn() as c:
        body = rep.tasks_csv(c, today())
    return Response(body, mimetype="text/csv", headers={
        "Content-Disposition": "attachment; filename=tasks.csv"})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=3131, debug=False)
