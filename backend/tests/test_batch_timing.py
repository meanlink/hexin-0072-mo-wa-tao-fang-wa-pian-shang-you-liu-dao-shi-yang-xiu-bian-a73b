import time

import pytest

from tests.helpers import (
    assess_and_work, falling, get, post, rising, start_trial,
)


@pytest.mark.asyncio
async def test_twelve_piece_batch_concludes_under_1200ms(client, conn, auth, clean):
    trials = []
    for index in range(12):
        trial = await start_trial(client, auth)
        trials.append(trial)
        if index % 3 == 0:
            near = [5.0 + index * 0.01, 5.12 + index * 0.01, 5.24 + index * 0.01,
                    4.89 + index * 0.01, 5.36 + index * 0.01, 5.48 + index * 0.01]
            far = falling(near[-1] + 1.6, seed=100 + index, jitter=0.005)
        elif index % 3 == 1:
            near = rising(base=5.0 + index * 0.01, seed=200 + index)
            far = [6.0 + index * 0.01, 5.85 + index * 0.01, 6.0 + index * 0.01,
                   5.55 + index * 0.01, 5.7 + index * 0.01, 5.45 + index * 0.01]
        else:
            near = rising(base=5.0 + index * 0.01, seed=300 + index)
            far = falling(near[-1] + 0.10, seed=400 + index, jitter=0.005)
        for endpoint, points in (("near", near), ("far", far)):
            resp = await post(client, f"/groove-trials/{trial}/profiles", auth, "operator",
                              {"endpoint": endpoint, "points_mm": points})
            assert resp.status_code == 201, resp.text

    started = time.perf_counter()
    for trial in trials:
        resp = await post(client, f"/groove-trials/{trial}/assess", auth, "operator")
        assert resp.status_code == 202, resp.text
    from tests.helpers import run_jobs

    ok, failed = run_jobs(conn)
    assert ok == 12 and failed == []
    resp = await get(client, "/groove-batches?tile_code=TILE-J2&channel=1", auth, "viewer")
    elapsed_ms = (time.perf_counter() - started) * 1000

    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["count"] == 12
    assert elapsed_ms < 1200, f"batch took {elapsed_ms:.0f} ms"
    for item in body["trials"]:
        if item["state"] == "needs_trim":
            assert item["work_tag"] is not None
            assert item["work_tag"]["side"] in {"near", "far"}
            assert item["work_tag"]["tooth_indices"]
        else:
            assert item["state"] == "checked"
            assert item["work_tag"] is None


@pytest.mark.asyncio
async def test_last_ground_end_queryable_via_original_sample(client, conn, auth, clean):
    trial = await start_trial(client, auth)
    near = [5.0, 5.1, 5.2, 5.05, 5.3, 5.4]
    far = [6.0, 5.8, 5.95, 5.7, 5.85, 5.6]
    for endpoint, points in (("near", near), ("far", far)):
        await post(client, f"/groove-trials/{trial}/profiles", auth, "operator",
                   {"endpoint": endpoint, "points_mm": points})
    await assess_and_work(client, conn, auth, trial)
    report = (await get(client, f"/groove-trials/{trial}", auth, "viewer")).json()
    tag = report["work_tag"]
    assert tag["side"] == "far"
    r = await post(client, f"/groove-trials/{trial}/trim", auth, "operator",
                   {"tile_code": "TILE-J2", "trim_tag": tag["tag"]})
    assert r.status_code == 201
    report = (await get(client, f"/groove-trials/{trial}", auth, "viewer")).json()
    assert report["last_ground_end"] == "far"
    assert report["notes"][0]["ground_end"] == "far"
    assert report["notes"][0]["ground_teeth"] == [1, 3]
    # 工签历史保留：这一回实际磨的是远端
    assert report["work_tags"][0]["side"] == "far"
    assert report["work_tags"][0]["state"] == "completed"
