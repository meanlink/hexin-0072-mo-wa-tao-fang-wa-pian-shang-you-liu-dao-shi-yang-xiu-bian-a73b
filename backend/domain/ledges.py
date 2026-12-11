"""倒坎（反向齿阶）判读。

每一端六个齿位按顺序登记高度。近端应当一路升、远端应当一路降；
相邻两齿若逆着这个方向走超过 ``THRESHOLD_MM``，釉就会在那一坎积住，判为倒坎。

本模块只做纯几何判读，不碰数据库，便于单独核对：
- ``scan(points, direction)``：给出一条六点曲线上的倒坎明细；
- ``describe``：把一端的倒坎整理成工签可用的齿位描述；
- ``choose_side``：两端都有倒坎时，替师傅定下本次先磨哪一端。
"""

from __future__ import annotations

# 相邻两齿逆着走超过 0.10 mm 即挂釉（“超过”为严格大于）。
THRESHOLD_MM = 0.10

# 近端应一路升，远端应一路降。
NEAR_DIRECTION = 1
FAR_DIRECTION = -1
SIDES = ("near", "far")


def _clean(value: float) -> float:
    """抹平浮点噪声，保留到 1e-9 mm 量级。"""
    return round(float(value), 9)


def scan(points, direction: int) -> list[dict]:
    """找出 ``points`` 上逆着 ``direction`` 走超过阈值的相邻齿阶。

    ``direction=+1`` 表示应升（近端），``direction=-1`` 表示应降（远端）。
    每个倒坎落在第 ``index`` 与第 ``index+1`` 个齿位之间（0 基）。
    """
    ledges: list[dict] = []
    values = [float(point) for point in points]
    for index in range(len(values) - 1):
        step = _clean(values[index + 1] - values[index])
        # 逆着期望方向走的幅度
        depth = _clean(-direction * step)
        if depth > THRESHOLD_MM + 1e-12:
            ledges.append(
                {
                    "index": index,
                    "left_index": index,
                    "right_index": index + 1,
                    "left_tooth": index + 1,
                    "right_tooth": index + 2,
                    "from_tooth": index,
                    "to_tooth": index + 1,
                    "delta_mm": step,
                    "step_mm": step,
                    "depth_mm": depth,
                    "threshold_mm": THRESHOLD_MM,
                    "expected": "rising" if direction == 1 else "falling",
                    "reversed": True,
                }
            )
    return ledges


def near_ledges(near) -> list[dict]:
    return scan(near, NEAR_DIRECTION)


def far_ledges(far) -> list[dict]:
    return scan(far, FAR_DIRECTION)


def teeth_of(ledges: list[dict]) -> list[int]:
    """倒坎齿位（0 基）：倒坎所在相邻齿阶的左侧齿位，一处倒坎一个齿位。"""
    seen: list[int] = []
    for ledge in ledges:
        index = int(ledge["index"])
        if index not in seen:
            seen.append(index)
    return sorted(seen)


def describe(side: str, ledges: list[dict]) -> dict:
    """把一端倒坎整理成工签/查样都能核对的结构。"""
    teeth = teeth_of(ledges)
    depths = [_clean(ledge["depth_mm"]) for ledge in ledges]
    return {
        "side": side,
        "end": side,
        "endpoint": side,
        "count": len(ledges),
        "ledge_count": len(ledges),
        "has_ledges": bool(ledges),
        "teeth": teeth,
        "tooth_indices": teeth,
        "tooth_numbers": [index + 1 for index in teeth],
        "positions": teeth,
        "ledges": ledges,
        "depths_mm": depths,
        "max_depth_mm": max(depths) if depths else 0.0,
        "min_depth_mm": min(depths) if depths else 0.0,
        "threshold_mm": THRESHOLD_MM,
    }


def summarize(near, far) -> dict:
    """两端一起判读，返回按端分组的倒坎描述。"""
    near_desc = describe("near", near_ledges(near))
    far_desc = describe("far", far_ledges(far))
    return {
        "near": near_desc,
        "far": far_desc,
        "by_end": {"near": near_desc, "far": far_desc},
        "ledge_count": near_desc["count"] + far_desc["count"],
        "has_ledges": near_desc["has_ledges"] or far_desc["has_ledges"],
    }


def choose_side(near_desc: dict, far_desc: dict) -> str | None:
    """替师傅定下本次装夹磨哪一端。

    规则（一次装夹只磨一端）：
    1. 只有一端有倒坎，就磨那一端；
    2. 两端都有倒坎时，优先磨倒坎更多的一端——一次装夹能清掉更多处
       （近端一道深坎、远端两道浅坎的片子因此先磨远端）；
    3. 倒坎数相同，先磨最深的那道坎所在端；
    4. 仍相同则默认先磨近端，保证结果确定。
    """
    near_count = int(near_desc.get("count", 0))
    far_count = int(far_desc.get("count", 0))
    if near_count and not far_count:
        return "near"
    if far_count and not near_count:
        return "far"
    if not near_count and not far_count:
        return None
    if near_count != far_count:
        return "near" if near_count > far_count else "far"
    near_depth = float(near_desc.get("max_depth_mm", 0.0))
    far_depth = float(far_desc.get("max_depth_mm", 0.0))
    if abs(near_depth - far_depth) > 1e-9:
        return "near" if near_depth > far_depth else "far"
    return "near"


def fallback_side(near, far) -> str:
    """没有倒坎、却因接缝断阶要修边时，仍给出一个确定的装夹端。

    取接缝处更高的一端先磨，让两端端点更容易接平。
    """
    near_edge = float(near[-1])
    far_edge = float(far[0])
    if near_edge > far_edge + 1e-9:
        return "near"
    if far_edge > near_edge + 1e-9:
        return "far"
    return "near"
