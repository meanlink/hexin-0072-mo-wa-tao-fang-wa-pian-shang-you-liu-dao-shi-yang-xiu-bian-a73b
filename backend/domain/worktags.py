"""工签：待修边试样每次修订一张，写明本次磨哪一端、该端哪些齿位有倒坎。

一次装夹只磨一端。工签由判分落库时开出，师傅按签装夹；完工后置 ``completed``，
旧签重交是幂等的——不再新增修边次数，当前修订的新签照旧可用。
"""

from core.errors import DomainError
from domain import ledges as ledge_rules


def tag_name(trial_id: int, revision: int) -> str:
    return f"WT-{int(trial_id):06d}-R{int(revision)}"


def _desc_from_ledges(side: str, items) -> dict:
    return ledge_rules.describe(side, list(items or []))


def issue(conn, trial, *, side: str, near_desc: dict, far_desc: dict, revision: int | None = None):
    """为某修订开一张工签；同一修订重复开签幂等，返回已有签。"""
    revision = int(revision if revision is not None else trial["revision"])
    existing = conn.execute(
        "SELECT * FROM trim_work_tags WHERE trial_id=%s AND revision=%s",
        (trial["id"], revision),
    ).fetchone()
    if existing is not None:
        return existing

    own = near_desc if side == "near" else far_desc
    other = far_desc if side == "near" else near_desc
    tag = tag_name(trial["id"], revision)
    row = conn.execute(
        "INSERT INTO trim_work_tags(trial_id,revision,tag,side,teeth,tooth_indices,ledges,"
        "other_side_ledges,ledges_by_end) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) "
        "ON CONFLICT (trial_id,revision) DO NOTHING RETURNING *",
        (
            trial["id"], revision, tag, side,
            _json(own.get("teeth", [])), _json(own.get("tooth_indices", [])),
            _json(own.get("ledges", [])), _json(other.get("ledges", [])),
            _json({"near": near_desc, "far": far_desc}),
        ),
    ).fetchone()
    if row is None:
        row = conn.execute(
            "SELECT * FROM trim_work_tags WHERE trial_id=%s AND revision=%s",
            (trial["id"], revision),
        ).fetchone()
    return row


def _json(value):
    from psycopg.types.json import Jsonb

    return Jsonb(value)


def find(conn, trial_id: int, tag: str):
    return conn.execute(
        "SELECT * FROM trim_work_tags WHERE trial_id=%s AND tag=%s",
        (trial_id, tag),
    ).fetchone()


def current(conn, trial_id: int, revision: int | None = None):
    if revision is None:
        trial = conn.execute(
            "SELECT revision FROM trim_trials WHERE id=%s", (trial_id,),
        ).fetchone()
        if trial is None:
            return None
        revision = trial["revision"]
    return conn.execute(
        "SELECT * FROM trim_work_tags WHERE trial_id=%s AND revision=%s",
        (trial_id, revision),
    ).fetchone()


def latest(conn, trial_id: int):
    return conn.execute(
        "SELECT * FROM trim_work_tags WHERE trial_id=%s ORDER BY revision DESC LIMIT 1",
        (trial_id,),
    ).fetchone()


def issue_for_trial(conn, trial, near, far, *, prediction=None):
    """按当前曲线为待修边试样定端开签；无倒坎时按接缝高低兜底定端。"""
    summary = ledge_rules.summarize(near, far)
    near_desc, far_desc = summary["near"], summary["far"]
    side = ledge_rules.choose_side(near_desc, far_desc)
    if side is None:
        side = ledge_rules.fallback_side(near, far)
    return issue(conn, trial, side=side, near_desc=near_desc, far_desc=far_desc)


def side_for(conn, trial_row):
    """取当前修订应磨的一端：优先现成工签，其次判分快照，最后兜底近端。"""
    tag = current(conn, trial_row["id"])
    if tag is not None:
        return tag["side"]
    prediction = conn.execute(
        "SELECT grind_end FROM flow_predictions WHERE trial_id=%s AND revision=%s",
        (trial_row["id"], trial_row["revision"]),
    ).fetchone()
    if prediction is not None and prediction["grind_end"]:
        return prediction["grind_end"]
    return "near"


def complete(conn, tag_row, note_id: int):
    return conn.execute(
        "UPDATE trim_work_tags SET state='completed', note_id=%s, completed_at=now() "
        "WHERE id=%s RETURNING *",
        (note_id, tag_row["id"]),
    ).fetchone()


def missing_tag(conn, trial_id: int, tag: str):
    raise DomainError(404, f"Work tag {tag} was not issued for this groove sample")
