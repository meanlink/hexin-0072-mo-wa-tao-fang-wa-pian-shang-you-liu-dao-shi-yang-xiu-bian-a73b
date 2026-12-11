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

对两段端点差、均值差、斜率和波动构成六维表示，使用 Isomap 两维流形和在嵌入空间的 k 近邻分类。48 条合成参考，模型判定和实际端高差同时成立可归样。服务为 Nginx、FastAPI、worker、PostgreSQL、Redis，领域状态和约束见 SQL 与 `backend/domain`。可在 db、redis 就绪后单独运行 `uvicorn main:app` 和 `python -m core.queue_worker`。环境见 `.env.example`。MIT License。
