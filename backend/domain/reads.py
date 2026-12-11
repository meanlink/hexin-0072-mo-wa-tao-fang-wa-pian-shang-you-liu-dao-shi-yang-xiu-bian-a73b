from domain.trials import find


def trace(conn,key):
    scans=conn.execute("SELECT * FROM flow_scans WHERE trial_id=%s ORDER BY revision,endpoint",(key,)).fetchall()
    reports=conn.execute("SELECT * FROM flow_predictions WHERE trial_id=%s ORDER BY revision",(key,)).fetchall()
    tags=conn.execute("SELECT * FROM trimming_notes WHERE trial_id=%s ORDER BY original_revision",(key,)).fetchall()
    return {"trial":find(conn,key),"scans":scans,"reports":reports,"notes":tags}
