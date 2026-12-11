from domain import worktags
from domain.trials import find

# 处置别名：让查样能直接用中文语义或英文状态核对。
DISPOSITIONS = {
    "recording": "recording",
    "queued": "queued",
    "needs_trim": "needs_trim",
    "checked": "checked",
    "archived": "archived",
}


def _tag_payload(tag):
    if tag is None:
        return None
    return {
        "id": tag["id"],
        "tag": tag["tag"],
        "trial_id": tag["trial_id"],
        "revision": tag["revision"],
        "side": tag["side"],
        "end": tag["side"],
        "endpoint": tag["side"],
        "grind_end": tag["side"],
        "ground_end": tag["side"],
        "teeth": tag["tooth_indices"],
        "tooth_indices": tag["tooth_indices"],
        "positions": tag["tooth_indices"],
        "tooth_positions": tag["tooth_indices"],
        "tooth_numbers": [index + 1 for index in tag["tooth_indices"]],
        "count": len(tag["tooth_indices"]),
        "ledge_count": len(tag["tooth_indices"]),
        "ledges": tag["ledges"],
        "other_side": "far" if tag["side"] == "near" else "near",
        "other_side_ledges": tag["other_side_ledges"],
        "ledges_by_end": tag["ledges_by_end"],
        "state": tag["state"],
        "status": tag["state"],
        "issued": tag["state"] == "issued",
        "completed": tag["state"] == "completed",
        "note_id": tag["note_id"],
        "created_at": tag["created_at"],
        "completed_at": tag["completed_at"],
    }


def _note_payload(note):
    payload = dict(note)
    payload["ground_side"] = note["ground_end"]
    payload["side"] = note["ground_end"]
    payload["teeth"] = note["ground_teeth"]
    payload["ground_tooth_indices"] = note["ground_teeth"]
    payload["ground_tooth_numbers"] = [index + 1 for index in note["ground_teeth"]]
    return payload


def trace(conn, key):
    trial = find(conn, key)
    scans = conn.execute("SELECT * FROM flow_scans WHERE trial_id=%s ORDER BY revision,endpoint", (key,)).fetchall()
    reports = conn.execute("SELECT * FROM flow_predictions WHERE trial_id=%s ORDER BY revision", (key,)).fetchall()
    tags = conn.execute("SELECT * FROM trimming_notes WHERE trial_id=%s ORDER BY original_revision", (key,)).fetchall()
    work_tags = conn.execute(
        "SELECT * FROM trim_work_tags WHERE trial_id=%s ORDER BY revision", (key,),
    ).fetchall()
    current_tag = next((tag for tag in work_tags if tag["revision"] == trial["revision"]), None)
    latest_report = reports[-1] if reports else None

    ledges = {"near": [], "far": []}
    if latest_report is not None:
        ledges = {
            "near": latest_report["near_ledges"],
            "far": latest_report["far_ledges"],
            "by_end": {"near": latest_report["near_ledges"], "far": latest_report["far_ledges"]},
            "count": latest_report["ledge_count"],
        }

    return {
        "trial": trial,
        "scans": scans,
        "reports": reports,
        "notes": [_note_payload(note) for note in tags],
        "work_tag": _tag_payload(current_tag),
        "work_tags": [_tag_payload(tag) for tag in work_tags],
        "latest_work_tag": _tag_payload(work_tags[-1]) if work_tags else None,
        "latest_report": latest_report,
        "ledges": ledges,
        "state": trial["state"],
        "disposition": DISPOSITIONS.get(trial["state"], trial["state"]),
        "needs_trim": trial["state"] == "needs_trim",
        "last_ground_end": trial["last_ground_end"],
        "last_grounded_end": trial["last_ground_end"],
    }


def work_tag(conn, key, revision=None):
    trial = find(conn, key)
    tag = worktags.current(conn, key, revision)
    payload = _tag_payload(tag)
    if payload is None:
        return {"trial": trial, "work_tag": None, "work_tags": [], "state": trial["state"]}
    return payload


def work_tag_history(conn, key):
    trial = find(conn, key)
    tags = conn.execute(
        "SELECT * FROM trim_work_tags WHERE trial_id=%s ORDER BY revision", (key,),
    ).fetchall()
    current = next((tag for tag in tags if tag["revision"] == trial["revision"]), None)
    return {
        "trial": trial,
        "work_tag": _tag_payload(current),
        "work_tags": [_tag_payload(tag) for tag in tags],
        "state": trial["state"],
    }


def batch(conn, tile_code=None, channel=None, limit=200):
    """一批试样一起取齐：处置、最新判分与当前工签，供整批查样一次看全。"""
    clauses = []
    params = []
    if tile_code is not None:
        clauses.append("tile_code=%s")
        params.append(tile_code)
    if channel is not None:
        clauses.append("channel=%s")
        params.append(channel)
    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    params.append(int(limit))
    trials = conn.execute(
        f"SELECT * FROM trim_trials{where} ORDER BY id LIMIT %s", tuple(params),
    ).fetchall()
    items = []
    for trial in trials:
        prediction = conn.execute(
            "SELECT * FROM flow_predictions WHERE trial_id=%s ORDER BY revision DESC LIMIT 1",
            (trial["id"],),
        ).fetchone()
        tag = worktags.current(conn, trial["id"])
        items.append(
            {
                "trial": trial,
                "trial_id": trial["id"],
                "state": trial["state"],
                "disposition": DISPOSITIONS.get(trial["state"], trial["state"]),
                "needs_trim": trial["state"] == "needs_trim",
                "last_ground_end": trial["last_ground_end"],
                "latest_report": prediction,
                "work_tag": _tag_payload(tag),
            }
        )
    return {
        "tile_code": tile_code,
        "channel": channel,
        "count": len(items),
        "dispositions": {item["trial_id"]: item["disposition"] for item in items},
        "work_tags": {item["trial_id"]: item["work_tag"] for item in items},
        "trials": items,
    }
