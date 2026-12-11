from typing import Annotated,Literal
from pydantic import BaseModel, Field, StringConstraints

Code=Annotated[str,StringConstraints(pattern=r"^[A-Z0-9-]{3,24}$")]
Height=Annotated[float,Field(ge=0,le=20,allow_inf_nan=False)]


class ChannelEntry(BaseModel):
    channel:Annotated[int,Field(ge=1,le=8)]


class Profile(BaseModel):
    endpoint:Literal["near","far"]
    points_mm:Annotated[list[Height],Field(min_length=6,max_length=6)]


class TrimTag(BaseModel):
    tile_code:Code
    trim_tag:Code
