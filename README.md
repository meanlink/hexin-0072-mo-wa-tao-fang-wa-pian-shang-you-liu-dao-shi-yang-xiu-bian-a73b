# 墨瓦 · 陶仿瓦片上釉流道试样修边

福湾陶作课在缩比瓦面上练读两头的模拟釉道曲线。旧记录只留同色结果，不容易分辨流道相接还是接缝断阶，也曾将同色异片的修边样签混用。墨瓦保留瓦片编号、沟号、分端观测、修边记录和复描结果。项目仅使用合成曲线。

```sh
cp .env.example .env
docker compose up -d --build --wait
curl -fsS http://127.0.0.1:18501/health
docker compose exec -T backend python -m scripts.seed_demo
```

网关 18501、API 19501、数据库 18001。查看 `/openapi.json`。账号为 admin、operator、viewer，密码为账号加 `-hexin-demo`。通过 `POST /auth/login` 取得 JWT。操作员登记流道和修边，管理员独立归验，旁观者查询。

1. 08:10 打开 `/tile-catalog/TILE-J2`，一号槽允许 0.45 mm 的端点差。
2. POST `/tile-catalog/TILE-J2/trials` 开 `channel=1`，向 `/groove-trials/{id}/profiles` 登记近、远扫描各六点。
3. 用 `/assess` 送评。sample 展示近端 5.0 mm、远端 6.7 mm，断阶待修。
4. 09:00 在 `/trim` 填本片 `TILE-J2` 与修边样签 `TRIM-2`。`TILE-K7` 对照片的签报无法记入。
5. 复现同槽修订两端。5.0 mm 与 5.14 mm 的组合加入合格型。
6. 管理员独立通过 `/archive` 归样并保留历次结果。

## 倒坎与修边工签

每端六个齿位依次登记。近端应一路升、远端应一路降；相邻两齿**逆着方向走超过 0.10 mm**
即挂釉，判为倒坎。端差、形状都合格但某端有倒坎的片仍留在 `needs_trim`；顺坡片照常
`checked` 归样。

- 送评落库时把两端倒坎快照（`near_ledges` / `far_ledges`、齿位 `tooth_indices`、深度）
  写入 `flow_predictions`，并开出**工签**（`trim_work_tags`，一个待修边修订一张）。
- 工签写明本次磨哪一端（`side`）和该端有倒坎的齿位（`tooth_indices`，0 基；`tooth_numbers` 为 1 基）。
  一次装夹只磨一端；两端都有倒坎时先磨倒坎更多的一端（近端一道深坎、远端两道浅坎的片
  因此先磨远端），数量相同则先磨最深的一端。
- 师傅照签在 `/trim` 登记（可回填自己的签号），记录 `ground_end` 与该端齿位，修订 +1、回到 `recording`。
  磨完只录**磨过那一端**的新齿高，另一端沿用上一修订读数复测；未录磨过端就 `/assess` 会被挡下。
- 复测若只剩另一端有坎，当前修订的工签自动指向那一端。旧签晚到的完工记录、重试重交，
  都按幂等回放，不新增修边次数；新签照旧能用。
- 查样 `GET /groove-trials/{id}` 返回处置、两端倒坎、当前/历史工签、`last_ground_end`
  （按原试样即可查上一回实际磨的是哪一端）。整批查样 `GET /groove-batches?tile_code=TILE-J2&channel=1`
  （别名 `/trim-batches`、`/tile-catalog/{code}/trials`）一次取齐这一批的处置和工签；
  十二片各录齐两端后从首片送评到取齐在 1200 ms 内完成（本地实测约 0.3–0.7 s）。

对两段端点差、均值差、斜率和波动构成六维表示，使用 Isomap 两维流形和在嵌入空间的 k 近邻分类。48 条合成参考，模型判定和实际端高差同时成立、且两端都没有倒坎才可归样。服务为 Nginx、FastAPI、worker、PostgreSQL、Redis，领域状态和约束见 SQL 与 `backend/domain`。可在 db、redis 就绪后单独运行 `uvicorn main:app` 和 `python -m core.queue_worker`。环境见 `.env.example`。MIT License。

测试（无需系统级 PostgreSQL/Redis，嵌入式 PG + fakeredis）：

```sh
pip install -r backend/requirements-dev.txt
cd backend && python -m pytest
```
