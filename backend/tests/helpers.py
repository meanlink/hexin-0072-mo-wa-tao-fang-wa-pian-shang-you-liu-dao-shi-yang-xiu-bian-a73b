import random


def rising(base=5.0, slope=0.12, jitter=0.01, seed=0):
    """近端应一路升。"""
    rnd = random.Random(seed)
    return [round(base + slope * j + rnd.uniform(-jitter, jitter), 4) for j in range(6)]


def falling(edge, slope=0.12, jitter=0.01, seed=0):
    """远端应一路降。"""
    rnd = random.Random(seed)
    return [round(edge - slope * j + rnd.uniform(-jitter, jitter), 4) for j in range(6)]


# 故事场景：近端一道深坎（0.35），远端两道浅坎（各 0.15），磨远端一次清两处。
RIDGE2_NEAR = [5.0, 5.12, 5.24, 4.89, 5.36, 5.48]
RIDGE2_FAR = [6.0, 5.85, 6.0, 5.55, 5.7, 5.45]


def auth_headers(tokens, username):
    return {"Authorization": f"Bearer {tokens[username]}"}


async def post(client, path, tokens, username, json=None):
    return await client.post(path, headers=auth_headers(tokens, username), json=json)


async def get(client, path, tokens, username):
    return await client.get(path, headers=auth_headers(tokens, username))


def run_jobs(conn):
    """同步执行所有排队作业，返回 (成功数, 失败作业明细)。"""
    from psycopg.types.json import Jsonb
    from core.errors import DomainError
    from domain.tasks import run

    succeeded, failures = 0, []
    while True:
        job = conn.execute(
            "SELECT id, kind, payload FROM jobs WHERE status='queued' ORDER BY id LIMIT 1 FOR UPDATE SKIP LOCKED"
        ).fetchone()
        if job is None:
            break
        try:
            with conn.transaction():
                result = Jsonb(run(conn, job["kind"], job["payload"]))
                conn.execute(
                    "UPDATE jobs SET status='succeeded', result=%s, completed_at=now() WHERE id=%s",
                    (result, job["id"]),
                )
            succeeded += 1
        except DomainError as exc:
            conn.execute(
                "UPDATE jobs SET status='failed', error=%s, completed_at=now() WHERE id=%s",
                (exc.detail, job["id"]),
            )
            failures.append((job["id"], exc.detail))
    return succeeded, failures


async def start_trial(client, tokens, tile="TILE-J2", channel=1, username="operator"):
    resp = await post(client, f"/tile-catalog/{tile}/trials", tokens, username, {"channel": channel})
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


async def traces(client, tokens, trial_id, near, far, username="operator"):
    for endpoint, points in (("near", near), ("far", far)):
        resp = await post(client, f"/groove-trials/{trial_id}/profiles", tokens, username,
                          {"endpoint": endpoint, "points_mm": points})
        assert resp.status_code == 201, resp.text


async def assess_and_work(client, conn, tokens, trial_id, username="operator"):
    resp = await post(client, f"/groove-trials/{trial_id}/assess", tokens, username)
    assert resp.status_code == 202, resp.text
    return run_jobs(conn)
