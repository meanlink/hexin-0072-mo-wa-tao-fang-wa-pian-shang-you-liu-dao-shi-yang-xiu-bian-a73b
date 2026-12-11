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
    observations=conn.execute(
        "SELECT endpoint, points_mm FROM flow_scans WHERE trial_id=%s AND revision=%s",(key,revision),
    ).fetchall()
    return {row["endpoint"]:row["points_mm"] for row in observations}
