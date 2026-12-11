from core.errors import DomainError
from domain import ledges as ledge_rules
from domain import manifold, scans, tiles, trials, worktags


def _stored_result(conn, entry, row):
    """重试/重复作业重放已落库判分：不新增结论、不改状态、不新开签。"""
    target = _target_gap(conn, entry)
    tag = worktags.current(conn, entry["id"], row["revision"])
    return {
        "trial_id": entry["id"],
        "revision": row["revision"],
        "class": row["shape"],
        "shape": row["shape"],
        "measured_gap": row["measured_gap"],
        "near_ledges": row["near_ledges"],
        "far_ledges": row["far_ledges"],
        "ledge_count": row["ledge_count"],
        "grind_end": row["grind_end"],
        "grind_side": row["grind_end"],
        "work_tag": _tag_payload(tag),
        "target_gap_mm": target,
        "points": [float(row["embedding_x"]), float(row["embedding_y"])],
        "state": entry["state"],
        "training_rows": _training_rows(conn),
        "replayed": True,
    }


def _target_gap(conn, entry):
    channel = tiles.channel(conn, entry["tile_code"], entry["channel"])
    return float(channel["target_gap_mm"])


def _training_rows(conn):
    return conn.execute(
        "SELECT count(*) AS n FROM flow_examples", (),
    ).fetchone()["n"]


def _tag_payload(tag):
    if tag is None:
        return None
    return {
        "tag": tag["tag"],
        "side": tag["side"],
        "grind_end": tag["side"],
        "teeth": tag["teeth"],
        "tooth_indices": tag["tooth_indices"],
        "tooth_numbers": [index + 1 for index in tag["tooth_indices"]],
        "ledges": tag["ledges"],
        "other_side_ledges": tag["other_side_ledges"],
        "ledges_by_end": tag["ledges_by_end"],
        "revision": tag["revision"],
        "state": tag["state"],
    }


def assess(conn, key):
    entry = trials.find(conn, key, lock=True)

    # 幂等：同一修订已有判分（重试/重复作业）时直接回放原结论，绝不新增结论。
    existing = conn.execute(
        "SELECT * FROM flow_predictions WHERE trial_id=%s AND revision=%s",
        (key, entry["revision"]),
    ).fetchone()
    if existing is not None:
        return _stored_result(conn, entry, existing)

    if entry["state"] != "queued":
        raise DomainError(409, "Trial no longer awaits curvature scoring")
    reference = conn.execute("SELECT * FROM flow_examples ORDER BY code LIMIT 240").fetchall()
    if len(reference) < 18 or len({r["outcome"] for r in reference}) < 2:
        raise DomainError(409, "Both types of channel flow examples are required")

    data = scans.for_revision(conn, key, entry["revision"])
    near, far = data["near"], data["far"]
    shape, coords = manifold.project(reference, near, far)
    gap = abs(near[-1] - far[0])
    channel = tiles.channel(conn, entry["tile_code"], entry["channel"])
    target = float(channel["target_gap_mm"])

    summary = ledge_rules.summarize(near, far)
    near_desc, far_desc = summary["near"], summary["far"]
    has_ledges = summary["has_ledges"]
    gap_ok = gap <= target
    passed = shape == "joined" and gap_ok and not has_ledges
    status = "checked" if passed else "needs_trim"

    grind_end = None
    if status == "needs_trim":
        grind_end = ledge_rules.choose_side(near_desc, far_desc)
        if grind_end is None:
            grind_end = ledge_rules.fallback_side(near, far)

    conn.execute("UPDATE trim_trials SET state=%s WHERE id=%s", (status, key))
    conn.execute(
        "INSERT INTO flow_predictions(trial_id,revision,shape,measured_gap,embedding_x,embedding_y,"
        "near_ledges,far_ledges,ledge_count,grind_end) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
        (
            key, entry["revision"], shape, gap, coords[0], coords[1],
            worktags._json(near_desc), worktags._json(far_desc),
            summary["ledge_count"], grind_end,
        ),
    )

    tag = None
    if status == "needs_trim":
        tag = worktags.issue(
            conn, entry, side=grind_end, near_desc=near_desc, far_desc=far_desc,
        )

    return {
        "trial_id": key,
        "revision": entry["revision"],
        "class": shape,
        "shape": shape,
        "measured_gap": gap,
        "near_ledges": near_desc,
        "far_ledges": far_desc,
        "ledge_count": summary["ledge_count"],
        "grind_end": grind_end,
        "grind_side": grind_end,
        "work_tag": _tag_payload(tag),
        "target_gap_mm": target,
        "points": coords,
        "state": status,
        "training_rows": len(reference),
    }
