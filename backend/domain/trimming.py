from core.errors import DomainError
from domain import tiles, trials, worktags

MAX_REVISION = 5  # revision 1..5：初次 + 最多 4 次修边后仍可复测


def _note_payload(note, *, replayed=False, trial=None, tag=None):
    payload = dict(note)
    payload["replayed"] = replayed
    payload["ground_end"] = note["ground_end"]
    payload["ground_side"] = note["ground_end"]
    payload["ground_teeth"] = note["ground_teeth"]
    payload["teeth"] = note["ground_teeth"]
    payload["work_tag"] = note["work_tag"]
    if trial is not None:
        payload["revision"] = trial["revision"]
        payload["state"] = trial["state"]
        payload["trial_state"] = trial["state"]
    if tag is not None:
        payload["tag_state"] = tag["state"]
        payload["side"] = tag["side"]
    return payload


def note(conn, key, item, actor):
    trial = trials.find(conn, key, lock=True)
    if item.tile_code != trial["tile_code"]:
        raise DomainError(409, "Trim sample id must match the original mock tile")

    # 旧签重交：这张签的完工记录已经落过账，幂等回放，不新增修边次数。
    recorded = conn.execute(
        "SELECT * FROM trimming_notes WHERE trim_tag=%s", (item.trim_tag,),
    ).fetchone()
    if recorded is not None:
        if recorded["trial_id"] != key:
            raise DomainError(409, "Trim sample tag already belongs to another groove sample")
        return _note_payload(recorded, replayed=True, trial=trial)

    # 系统工签可能已随换标登记完工，但备注里留下的是换标后的签号：
    # 按工签的完工指向回放，同样不新增修边次数。
    prior_tag = worktags.find(conn, key, item.trim_tag)
    if prior_tag is not None and prior_tag["state"] == "completed" and prior_tag["note_id"]:
        prior = conn.execute(
            "SELECT * FROM trimming_notes WHERE id=%s", (prior_tag["note_id"],),
        ).fetchone()
        if prior is not None:
            return _note_payload(prior, replayed=True, trial=trial, tag=prior_tag)

    # 只有待修边的片才开下一次修订；一次装夹只磨一端。
    if trial["state"] != "needs_trim" or trial["owner"] != actor:
        raise DomainError(409, "Only an open owner trim request can start another groove revision")
    if trial["revision"] >= MAX_REVISION:
        raise DomainError(409, "Trim attempt limit reached for this groove sample")

    tag = worktags.find(conn, key, item.trim_tag)
    if tag is not None:
        if tag["revision"] != trial["revision"]:
            # 旧修订的签不能再推一次修订；幂等回放它已经落过的完工记录。
            prior = conn.execute(
                "SELECT * FROM trimming_notes WHERE trial_id=%s AND work_tag=%s",
                (key, tag["tag"]),
            ).fetchone()
            if prior is not None:
                return _note_payload(prior, replayed=True, trial=trial, tag=tag)
            raise DomainError(409, "This work tag belongs to an earlier revision")
        side = tag["side"]
        teeth = list(tag["tooth_indices"])
    else:
        # 兼容按原试样直接登记的签：端与齿位取当前待修边的工签快照。
        side = worktags.side_for(conn, trial)
        current = worktags.current(conn, key, trial["revision"])
        if current is not None:
            teeth = list(current["tooth_indices"])
        else:
            prediction = conn.execute(
                "SELECT * FROM flow_predictions WHERE trial_id=%s AND revision=%s",
                (key, trial["revision"]),
            ).fetchone()
            desc = (prediction[f"{side}_ledges"] if prediction is not None else None) or {}
            teeth = list(desc.get("tooth_indices", [])) if isinstance(desc, dict) else []

    limit = tiles.channel(conn, trial["tile_code"], trial["channel"])["target_gap_mm"]
    record = conn.execute(
        "INSERT INTO trimming_notes(trial_id,original_revision,trim_tag,residual_limit,"
        "ground_end,ground_teeth,work_tag) VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING *",
        (key, trial["revision"], item.trim_tag, limit, side,
         worktags._json(teeth), item.trim_tag),
    ).fetchone()
    # 本次修订的工签（无论签号是不是系统签）就此完工；换标登记时同样要收签。
    current = worktags.current(conn, key, trial["revision"])
    if current is not None:
        tag = worktags.complete(conn, current, record["id"])
    updated = conn.execute(
        "UPDATE trim_trials SET revision=revision+1, state='recording', last_ground_end=%s "
        "WHERE id=%s RETURNING *",
        (side, key),
    ).fetchone()
    conn.execute(
        "UPDATE flow_predictions SET grind_end=%s WHERE trial_id=%s AND revision=%s",
        (side, key, trial["revision"]),
    )
    return _note_payload(record, trial=updated, tag=tag)


def archive(conn, key, actor):
    trial = trials.find(conn, key, lock=True)
    if trial["state"] == "archived":
        raise DomainError(409, "Groove sample is already archived")
    if trial["state"] != "checked" or trial["owner"] == actor:
        raise DomainError(409, "Independent archivist may stamp only a checked groove sample")
    return conn.execute(
        "UPDATE trim_trials SET state='archived',archived_by=%s WHERE id=%s RETURNING *", (actor, key),
    ).fetchone()
