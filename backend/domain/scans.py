from core.errors import DomainError
from domain.trials import find


def record(conn,key,item,actor):
    row=find(conn,key,lock=True)
    if row["state"]!="recording" or row["owner"]!=actor:
        raise DomainError(409,"Scans must belong to the owner and current recording revision")
    return conn.execute(
        "INSERT INTO flow_scans(trial_id,revision,endpoint,points_mm) VALUES (%s,%s,%s,%s) RETURNING *",
        (key,row["revision"],item.endpoint,item.points_mm),
    ).fetchone()


def for_revision(conn,key,revision):
    """取本次复测两端的有效曲线。

    每次装夹只磨一端，磨完只录这一端的新齿高；另一端留到复测，沿用上一修订的
    读数。因此逐端取“当前修订或更早修订里最新的一条”，当前修订新录的优先。
    """
    rows=conn.execute(
        "SELECT DISTINCT ON (endpoint) endpoint, points_mm, revision FROM flow_scans "
        "WHERE trial_id=%s AND revision<=%s ORDER BY endpoint, revision DESC, ctid DESC",
        (key,revision),
    ).fetchall()
    return {row["endpoint"]:row["points_mm"] for row in rows}


def fresh_endpoints(conn,key,revision):
    """本次修订里真正重新录过的一端（用于核对“磨完再录新齿高”）。"""
    rows=conn.execute(
        "SELECT DISTINCT endpoint FROM flow_scans WHERE trial_id=%s AND revision=%s",
        (key,revision),
    ).fetchall()
    return {row["endpoint"] for row in rows}
