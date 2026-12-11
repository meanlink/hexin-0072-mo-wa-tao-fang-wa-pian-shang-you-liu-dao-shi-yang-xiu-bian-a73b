from core.errors import DomainError
from domain import manifold,scans,tiles,trials


def assess(conn,key):
    entry=trials.find(conn,key,lock=True)
    if entry["state"]!="queued":
        raise DomainError(409,"Trial no longer awaits curvature scoring")
    reference=conn.execute("SELECT * FROM flow_examples ORDER BY code LIMIT 240").fetchall()
    if len(reference)<18 or len({r["outcome"] for r in reference})<2:
        raise DomainError(409,"Both types of channel flow examples are required")
    data=scans.for_revision(conn,key,entry["revision"])
    near,far=data["near"],data["far"]
    shape,coords=manifold.fit(reference,near,far)
    gap=abs(near[-1]-far[0])
    channel=tiles.channel(conn,entry["tile_code"],entry["channel"])
    status="checked" if shape=="joined" and gap<=channel["target_gap_mm"] else "needs_trim"
    conn.execute("UPDATE trim_trials SET state=%s WHERE id=%s",(status,key))
    conn.execute(
        "INSERT INTO flow_predictions(trial_id,revision,shape,measured_gap,embedding_x,embedding_y) "
        "VALUES (%s,%s,%s,%s,%s,%s)",(key,entry["revision"],shape,gap,*coords),
    )
    return {"trial_id":key,"revision":entry["revision"],"class":shape,"measured_gap":gap,"points":coords,
            "state":status,"training_rows":len(reference)}
