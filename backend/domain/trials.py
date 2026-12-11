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
    row=find(conn,key,lock=True)
    if row["state"]!="recording" or row["owner"]!=actor:
        raise DomainError(409,"Only the trial owner can submit a recording groove")
    scans=conn.execute(
        "SELECT endpoint FROM flow_scans WHERE trial_id=%s AND revision=%s",(key,row["revision"]),
    ).fetchall()
    if len(scans)!=2:
        raise DomainError(409,"Scan both ends of this groove and revision")
    job=enqueue(conn,"assess-glaze-flow",{"trial_id":key})
    conn.execute("UPDATE trim_trials SET state='queued' WHERE id=%s",(key,))
    return job
