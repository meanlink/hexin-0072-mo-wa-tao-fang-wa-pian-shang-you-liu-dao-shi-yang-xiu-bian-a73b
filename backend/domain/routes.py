from fastapi import APIRouter,Depends,Query

from core.access import allow
from core.db import transaction
from domain import reads,scans,tiles,trials,trimming
from domain.contracts import ChannelEntry,Code,Profile,TrimTag

router=APIRouter()


@router.get("/tile-catalog/{code}")
def lookup(code:Code,_=Depends(allow())):
    with transaction() as conn:
        return tiles.detail(conn,code)


@router.get("/groove-batches")
@router.get("/groove-batch")
@router.get("/trim-batches")
def batch_report(
    tile_code:Code|None=Query(None,alias="tile_code"),
    channel:int|None=Query(None,ge=1,le=8),
    _=Depends(allow()),
):
    """整批查样：一次取齐这一批十二片的处置和当前工签。"""
    with transaction() as conn:
        return reads.batch(conn,tile_code,channel)


@router.get("/tile-catalog/{code}/batch")
@router.get("/tile-catalog/{code}/trials")
def tile_batch(
    code:Code,
    channel:int|None=Query(None,ge=1,le=8),
    _=Depends(allow()),
):
    with transaction() as conn:
        return reads.batch(conn,code,channel)


@router.post("/tile-catalog/{code}/trials",status_code=201)
def start(code:Code,body:ChannelEntry,user=Depends(allow("operator","admin"))):
    with transaction() as conn:
        return trials.create(conn,code,body.channel,user["id"])


@router.get("/groove-trials/{key}")
def report(key:int,_=Depends(allow())):
    with transaction() as conn:
        return reads.trace(conn,key)


@router.get("/groove-trials/{key}/work-tag")
@router.get("/groove-trials/{key}/work-tags")
def work_tag(key:int,_=Depends(allow())):
    with transaction() as conn:
        return reads.work_tag_history(conn,key)


@router.get("/groove-trials/{key}/work-tag/current")
def current_work_tag(key:int,_=Depends(allow())):
    with transaction() as conn:
        return reads.work_tag(conn,key)


@router.post("/groove-trials/{key}/profiles",status_code=201)
def scan(key:int,body:Profile,user=Depends(allow("operator","admin"))):
    with transaction() as conn:
        return scans.record(conn,key,body,user["id"])


@router.post("/groove-trials/{key}/assess",status_code=202)
def model(key:int,user=Depends(allow("operator","admin"))):
    with transaction() as conn:
        return trials.queue(conn,key,user["id"])


@router.post("/groove-trials/{key}/trim",status_code=201)
def correction(key:int,body:TrimTag,user=Depends(allow("operator","admin"))):
    with transaction() as conn:
        return trimming.note(conn,key,body,user["id"])


@router.post("/groove-trials/{key}/archive")
def archive(key:int,user=Depends(allow("admin"))):
    with transaction() as conn:
        return trimming.archive(conn,key,user["id"])
