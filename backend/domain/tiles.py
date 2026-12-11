from core.errors import DomainError


def channel(conn,code,number):
    row=conn.execute("SELECT * FROM glaze_channels WHERE tile_code=%s AND channel=%s",(code,number)).fetchone()
    if row is None:
        raise DomainError(404,"Model tile channel not found")
    return row


def detail(conn,code):
    header=conn.execute("SELECT * FROM teaching_tiles WHERE code=%s",(code,)).fetchone()
    if header is None:
        raise DomainError(404,"Model tile not found")
    channels=conn.execute("SELECT * FROM glaze_channels WHERE tile_code=%s ORDER BY channel",(code,)).fetchall()
    return {"tile":header,"channels":channels}
