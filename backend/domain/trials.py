from core.errors import DomainError
from core.jobs import enqueue
from domain.tiles import channel


def find(conn,key,*,lock=False):
    query="SELECT * FROM trim_trials WHERE id=%s"+(" FOR UPDATE" if lock else "")
    row=conn.execute(query,(key,)).fetchone()
    if row is None:
        raise DomainError(404,"Tile trim trial not found")
    return row


def create(conn,code,number,actor):
    channel(conn,code,number)
    return conn.execute(
        "INSERT INTO trim_trials(tile_code,channel,owner) VALUES (%s,%s,%s) RETURNING *",(code,number,actor),
    ).fetchone()


def queue(conn,key,actor):
    from domain import scans

    row=find(conn,key,lock=True)
    if row["owner"]!=actor:
        raise DomainError(409,"Only the trial owner can submit a recording groove")
    # 同一修订已判过：回放既有结论，不再入队、不新增结论。
    scored=conn.execute(
        "SELECT * FROM flow_predictions WHERE trial_id=%s AND revision=%s",
        (key,row["revision"]),
    ).fetchone()
    if scored is not None:
        return {"trial_id":key,"revision":row["revision"],"state":row["state"],
                "shape":scored["shape"],"replayed":True}
    if row["state"]=="queued":
        # 重复送评：同一修订只入队一次，回放已挂作业，不新增结论。
        job=conn.execute(
            "SELECT id, kind, status FROM jobs WHERE kind='assess-glaze-flow' "
            "AND payload->>'trial_id'=%s AND payload->>'revision'=%s ORDER BY id DESC LIMIT 1",
            (str(key),str(row["revision"])),
        ).fetchone()
        if job is not None:
            return {"id":job["id"],"kind":job["kind"],"status":job["status"],"replayed":True}
    if row["state"]!="recording":
        raise DomainError(409,"Only the trial owner can submit a recording groove")
    data=scans.for_revision(conn,key,row["revision"])
    if {"near","far"} - set(data):
        raise DomainError(409,"Scan both ends of this groove and revision")
    # 修完一端只录这一端的新齿高，另一端沿用上一修订的读数复测；
    # 新修订必须先见到本次磨过的那一端，避免没磨就重判出同一张签。
    ground=row["last_ground_end"]
    if row["revision"]>1 and ground and ground not in scans.fresh_endpoints(conn,key,row["revision"]):
        raise DomainError(409,"Record the freshly ground end before rechecking")
    job=enqueue(conn,"assess-glaze-flow",{"trial_id":key,"revision":row["revision"]})
    conn.execute("UPDATE trim_trials SET state='queued' WHERE id=%s",(key,))
    return job
