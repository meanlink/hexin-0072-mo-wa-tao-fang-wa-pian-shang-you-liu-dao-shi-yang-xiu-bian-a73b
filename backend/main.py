from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from starlette.concurrency import run_in_threadpool

from core import audit, auth_routes, errors, jobs, runtime_routes
from core.bootstrap import migrate
from core.config import PROJECT_ID, SEED_DEMO
from core.request_context import RequestContextMiddleware
from domain.routes import router
from scripts.seed_demo import demo


def warm_model():
    """启动时把参考流形拟合好，让首批十二片送评不必再付冷启动拟合的时间。"""
    from core.db import transaction
    from domain import manifold

    with transaction() as conn:
        reference = conn.execute("SELECT * FROM flow_examples ORDER BY code LIMIT 240").fetchall()
    if len(reference) >= 18:
        manifold.model_for(reference)


@asynccontextmanager
async def lifespan(_app):
    migrate()
    if SEED_DEMO:
        try:
            demo()
        except Exception:
            logging.getLogger(__name__).exception("Demo data could not be installed")
    try:
        await run_in_threadpool(warm_model)
    except Exception:
        logging.getLogger(__name__).exception("Could not prewarm the flow model")
    yield


app = FastAPI(
    title="墨瓦 · 陶仿瓦片上釉流道试样修边", version="1.0.0", lifespan=lifespan,
    docs_url=None, redoc_url=None,
)
app.add_middleware(audit.AuditMiddleware)
app.add_middleware(RequestContextMiddleware)
errors.install(app)
for api in (runtime_routes.router, auth_routes.router, jobs.router, audit.router, router):
    app.include_router(api)
