from core.errors import DomainError
from domain import tiles,trials


def note(conn,key,item,actor):
    trial=trials.find(conn,key,lock=True)
    if trial["state"]!="needs_trim" or trial["owner"]!=actor or trial["revision"]>=5:
        raise DomainError(409,"Only an open owner trim request can start another groove revision")
    if item.tile_code!=trial["tile_code"]:
        raise DomainError(409,"Trim sample id must match the original mock tile")
    limit=tiles.channel(conn,trial["tile_code"],trial["channel"])["target_gap_mm"]
    record=conn.execute(
        "INSERT INTO trimming_notes(trial_id,original_revision,trim_tag,residual_limit) "
        "VALUES (%s,%s,%s,%s) RETURNING *",(key,trial["revision"],item.trim_tag,limit),
    ).fetchone()
    conn.execute("UPDATE trim_trials SET revision=revision+1,state='recording' WHERE id=%s",(key,))
    return record


def archive(conn,key,actor):
    trial=trials.find(conn,key,lock=True)
    if trial["state"]!="checked" or trial["owner"]==actor:
        raise DomainError(409,"Independent archivist may stamp only a checked groove sample")
    return conn.execute(
        "UPDATE trim_trials SET state='archived',archived_by=%s WHERE id=%s RETURNING *",(actor,key),
    ).fetchone()
