# Endpoint Security Posture Platform

Manage the security posture of a small business's endpoint devices —
laptops, desktops, workstations, and servers — in one place. Record each
device's controls, get a **0–100 posture score** per device and for the whole
organisation, track compliance, and turn failed checks into remediation
tasks with due dates.

> ⚠️ **Legal / defensive use only.** This tool only records and scores data
> *you* enter about devices you own or are authorised to manage. It does not
> scan, probe, or contact any device or network. Do not use it to inventory
> or assess systems you do not own or have written permission to manage.

## Features

- **Devices** — add/edit/delete via web UI or CLI; type, OS, department,
  owner, location, status (active/inactive/retired/repair), last seen, notes.
- **8 posture checks** (weights sum to 100): disk encryption (18), antivirus
  (16), host firewall (14), OS patch freshness (14, graded by age), screen
  lock (10), backup (10), EDR agent (10), local admin accounts (8, graded).
- **Scoring** — per-device score, grade A–F, and compliance status:
  `compliant` (≥85), `at-risk` (60–84), `non-compliant` (<60), plus an
  organisation score (average of active devices).
- **Dashboard** — counts by OS/department/type/status, compliance split,
  unencrypted / no-antivirus / stale-patch counters, worst & best devices,
  most common failed checks, overdue tasks, recent activity.
- **Remediation tasks** — auto-generated from failed checks (critical
  priority for missing encryption/antivirus), assignees, due dates,
  overdue detection, complete/reopen/delete.
- **History** — audit log of every add/update/delete/task/demo action.
- **Reports** — Markdown report plus devices CSV and tasks CSV downloads.
- **Demo data** — 14 clearly-labelled fictional `DEMO-AGD-*` devices for a
  small business in Agadir, with tasks (3 already overdue).
- SQLite database (created at runtime, not shipped), Flask UI on **port 3131**.

## Demo numbers (seeded data)

```
DEMO loaded: 14 devices, 41 remediation tasks.
Organisation score: 69/100 (grade D)
Compliant: 7   At-risk: 2   Non-compliant: 5
By OS: Windows 10, Linux 2, macOS 1, ChromeOS 1
Open tasks: 41   Overdue: 3
Worst device: DEMO-AGD-LT-06 (score 0)   Best: four devices at 100
```

## Run

```bash
pip install -r requirements.txt
python cli.py demo        # load DEMO data + print stats (optional)
python app.py             # web UI at http://127.0.0.1:3131
```

Or use only the CLI:

```bash
python cli.py seed
python cli.py list
python cli.py stats
python cli.py tasks
python cli.py report                 # Markdown
python cli.py report --format csv    # devices CSV
python cli.py add-device LT-042 --os Windows --department Sales --owner Sara \
    --disk-encryption --firewall --antivirus --screen-lock --backup \
    --patch-age-days 6 --admin-users 1
```

The database defaults to `endpoint_posture.db` next to the code; override
with `--db PATH` (CLI) or the `ENDPOINT_POSTURE_DB` environment variable.

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest -q
```

## Project layout

| File | Purpose |
|---|---|
| `app.py` | Flask web UI (port 3131): dashboard, devices, tasks, reports, history |
| `posture.py` | The 8 checks, weights, scoring, compliance, grades |
| `devices.py` | Device CRUD, validation, dashboard metrics |
| `tasks.py` | Remediation tasks, overdue logic, auto-generation |
| `reports.py` | Markdown + CSV reports |
| `demo_data.py` | 14 DEMO devices + seeded tasks |
| `db.py` | SQLite schema, audit log |
| `cli.py` | `seed` / `demo` / `list` / `stats` / `tasks` / `report` / `add-device` |
| `templates/`, `static/` | Pages, stylesheet, signature |

## License

MIT — see [LICENSE](LICENSE). By **KADIM Mohamed**.
