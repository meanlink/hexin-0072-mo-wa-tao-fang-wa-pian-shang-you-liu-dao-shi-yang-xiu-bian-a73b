from fastapi import APIRouter,Depends

from core.access import allow
from core.db import transaction
from domain import reads,scans,tiles,trials,trimming
from domain.contracts import ChannelEntry,Code,Profile,TrimTag

router=APIRouter()


@router.get("/tile-catalog/{code}")
def lookup(code:Code,_=Depends(allow())):
    with transaction() as conn:
        return tiles.detail(conn,code)


@router.post("/tile-catalog/{code}/trials",status_code=201)
def start(code:Code,body:ChannelEntry,user=Depends(allow("operator","admin"))):
    with transaction() as conn:
        return trials.create(conn,code,body.channel,user["id"])


@router.get("/groove-trials/{key}")
def report(key:int,_=Depends(allow())):
    with transaction() as conn:
        return reads.trace(conn,key)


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
