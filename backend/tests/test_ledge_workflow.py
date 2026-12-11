from tests.helpers import (
    RIDGE2_FAR, RIDGE2_NEAR, assess_and_work, falling, get, post, rising,
    start_trial,
)


def _tag(report):
    return report.get("work_tag")


async def test_clean_rising_falling_is_checked(client, conn, auth, clean):
    trial = await start_trial(client, auth)
    near = rising(seed=11)
    far = falling(near[-1] + 0.10, seed=12, jitter=0.005)
    r = await post(client, f"/groove-trials/{trial}/profiles", auth, "operator",
                   {"endpoint": "near", "points_mm": near})
    assert r.status_code == 201
    r = await post(client, f"/groove-trials/{trial}/profiles", auth, "operator",
                   {"endpoint": "far", "points_mm": far})
    assert r.status_code == 201
    ok, failed = await assess_and_work(client, conn, auth, trial)
    assert ok == 1 and failed == []
    report = (await get(client, f"/groove-trials/{trial}", auth, "viewer")).json()
    assert report["state"] == "checked"
    assert report["work_tag"] is None


async def test_deep_near_two_shallow_far_gets_far_tag(client, conn, auth, clean):
    trial = await start_trial(client, auth)
    await post(client, f"/groove-trials/{trial}/profiles", auth, "operator",
               {"endpoint": "near", "points_mm": RIDGE2_NEAR})
    await post(client, f"/groove-trials/{trial}/profiles", auth, "operator",
               {"endpoint": "far", "points_mm": RIDGE2_FAR})
    await assess_and_work(client, conn, auth, trial)
    report = (await get(client, f"/groove-trials/{trial}", auth, "viewer")).json()
    assert report["state"] == "needs_trim"
    assert report["ledges"]["near"]["tooth_indices"] == [2]
    assert report["ledges"]["near"]["max_depth_mm"] == 0.35
    assert report["ledges"]["far"]["tooth_indices"] == [1, 3]
    tag = _tag(report)
    assert tag["side"] == "far" and tag["tooth_indices"] == [1, 3]
    assert tag["count"] == 2
    assert tag["other_side_ledges"] == report["ledges"]["near"]["ledges"]


async def test_counter_step_threshold_strictly_over_010(client, conn, auth, clean):
    trial = await start_trial(client, auth)
    # exactly 0.10 reversed is allowed; 0.11 is a ledge
    near = [5.0, 5.12, 5.24, 5.14, 5.26, 5.38]  # step 24->14 = -0.10 (not > 0.10)
    far = falling(near[-1] + 0.10, seed=4, jitter=0.0)
    await post(client, f"/groove-trials/{trial}/profiles", auth, "operator",
               {"endpoint": "near", "points_mm": near})
    await post(client, f"/groove-trials/{trial}/profiles", auth, "operator",
               {"endpoint": "far", "points_mm": far})
    await assess_and_work(client, conn, auth, trial)
    report = (await get(client, f"/groove-trials/{trial}", auth, "viewer")).json()
    assert report["ledges"]["near"]["ledges"] == []
    assert report["state"] == "checked"


async def test_trim_records_ground_end_and_old_tag_is_idempotent(client, conn, auth, clean):
    trial = await start_trial(client, auth)
    near = [5.0, 5.1, 5.2, 5.05, 5.3, 5.4]
    far = [6.0, 5.8, 5.95, 5.7, 5.85, 5.6]
    await post(client, f"/groove-trials/{trial}/profiles", auth, "operator",
               {"endpoint": "near", "points_mm": near})
    await post(client, f"/groove-trials/{trial}/profiles", auth, "operator",
               {"endpoint": "far", "points_mm": far})
    await assess_and_work(client, conn, auth, trial)
    first = _tag((await get(client, f"/groove-trials/{trial}", auth, "viewer")).json())
    assert first["side"] == "far"

    r = await post(client, f"/groove-trials/{trial}/trim", auth, "operator",
                   {"tile_code": "TILE-J2", "trim_tag": first["tag"]})
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["revision"] == 2 and body["ground_end"] == "far"
    assert body["ground_teeth"] == [1, 3]

    # 旧签重试：不新增修边次数，也不新开修订
    r = await post(client, f"/groove-trials/{trial}/trim", auth, "operator",
                   {"tile_code": "TILE-J2", "trim_tag": first["tag"]})
    assert r.status_code == 201 and r.json()["replayed"] is True
    assert conn.execute("SELECT count(*) AS n FROM trimming_notes WHERE trial_id=%s", (trial,)).fetchone()["n"] == 1
    row = conn.execute("SELECT revision, last_ground_end FROM trim_trials WHERE id=%s", (trial,)).fetchone()
    assert row["revision"] == 2 and row["last_ground_end"] == "far"

    # 只录磨过的远端，近端沿用上一修订读数复测；剩下的是近端深坎
    far_fixed = falling(near[-1] + 0.10, seed=9, jitter=0.005)
    await post(client, f"/groove-trials/{trial}/profiles", auth, "operator",
               {"endpoint": "far", "points_mm": far_fixed})
    await assess_and_work(client, conn, auth, trial)
    report = (await get(client, f"/groove-trials/{trial}", auth, "viewer")).json()
    assert report["state"] == "needs_trim"
    second = _tag(report)
    assert second["revision"] == 2 and second["side"] == "near"
    assert second["tooth_indices"] == [2]
    assert report["last_ground_end"] == "far"

    # 新签照旧能用
    r = await post(client, f"/groove-trials/{trial}/trim", auth, "operator",
                   {"tile_code": "TILE-J2", "trim_tag": second["tag"]})
    assert r.status_code == 201 and r.json()["revision"] == 3
    assert r.json()["ground_end"] == "near"


async def test_recheck_requires_recording_ground_end(client, conn, auth, clean):
    trial = await start_trial(client, auth)
    await post(client, f"/groove-trials/{trial}/profiles", auth, "operator",
               {"endpoint": "near", "points_mm": [5.0, 5.1, 5.2, 5.05, 5.3, 5.4]})
    await post(client, f"/groove-trials/{trial}/profiles", auth, "operator",
               {"endpoint": "far", "points_mm": [6.0, 5.8, 5.95, 5.7, 5.85, 5.6]})
    await assess_and_work(client, conn, auth, trial)
    tag = _tag((await get(client, f"/groove-trials/{trial}", auth, "viewer")).json())
    await post(client, f"/groove-trials/{trial}/trim", auth, "operator",
               {"tile_code": "TILE-J2", "trim_tag": tag["tag"]})
    # 磨完不录新齿高就复测，被挡下
    r = await post(client, f"/groove-trials/{trial}/assess", auth, "operator")
    assert r.status_code == 409 and "ground" in r.json()["detail"].lower()


async def test_curves_do_not_change_while_needs_trim(client, conn, auth, clean):
    trial = await start_trial(client, auth)
    await post(client, f"/groove-trials/{trial}/profiles", auth, "operator",
               {"endpoint": "near", "points_mm": [5.0, 5.1, 5.2, 5.05, 5.3, 5.4]})
    await post(client, f"/groove-trials/{trial}/profiles", auth, "operator",
               {"endpoint": "far", "points_mm": [6.0, 5.8, 5.95, 5.7, 5.85, 5.6]})
    await assess_and_work(client, conn, auth, trial)
    r = await post(client, f"/groove-trials/{trial}/profiles", auth, "operator",
                   {"endpoint": "near", "points_mm": [5.0, 5.1, 5.2, 5.3, 5.4, 5.5]})
    assert r.status_code == 409


async def test_wrong_tile_tag_and_roles(client, conn, auth, clean):
    trial = await start_trial(client, auth)
    await post(client, f"/groove-trials/{trial}/profiles", auth, "operator",
               {"endpoint": "near", "points_mm": [5.0, 5.1, 5.2, 5.05, 5.3, 5.4]})
    await post(client, f"/groove-trials/{trial}/profiles", auth, "operator",
               {"endpoint": "far", "points_mm": [6.0, 5.8, 5.95, 5.7, 5.85, 5.6]})
    await assess_and_work(client, conn, auth, trial)
    tag = _tag((await get(client, f"/groove-trials/{trial}", auth, "viewer")).json())
    r = await post(client, f"/groove-trials/{trial}/trim", auth, "operator",
                   {"tile_code": "TILE-K7", "trim_tag": "TRIM-9"})
    assert r.status_code == 409
    r = await post(client, f"/groove-trials/{trial}/trim", auth, "viewer",
                   {"tile_code": "TILE-J2", "trim_tag": tag["tag"]})
    assert r.status_code == 403
    r = await post(client, f"/groove-trials/{trial}/archive", auth, "operator")
    assert r.status_code == 403


async def test_reassess_same_revision_replays_without_new_work(client, conn, auth, clean):
    trial = await start_trial(client, auth)
    await post(client, f"/groove-trials/{trial}/profiles", auth, "operator",
               {"endpoint": "near", "points_mm": [5.0, 5.1, 5.2, 5.05, 5.3, 5.4]})
    await post(client, f"/groove-trials/{trial}/profiles", auth, "operator",
               {"endpoint": "far", "points_mm": [6.0, 5.8, 5.95, 5.7, 5.85, 5.6]})
    await assess_and_work(client, conn, auth, trial)
    before = conn.execute("SELECT count(*) AS n FROM flow_predictions WHERE trial_id=%s", (trial,)).fetchone()["n"]
    tags_before = conn.execute("SELECT count(*) AS n FROM trim_work_tags WHERE trial_id=%s", (trial,)).fetchone()["n"]
    # 已判分的修订再送评：回放，不新增结论/工签
    r = await post(client, f"/groove-trials/{trial}/assess", auth, "operator")
    assert r.status_code == 202 and r.json().get("replayed") is True
    assert conn.execute("SELECT count(*) AS n FROM flow_predictions WHERE trial_id=%s", (trial,)).fetchone()["n"] == before
    assert conn.execute("SELECT count(*) AS n FROM trim_work_tags WHERE trial_id=%s", (trial,)).fetchone()["n"] == tags_before
