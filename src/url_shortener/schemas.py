from datetime import datetime

from pydantic import BaseModel, HttpUrl


class ShortenRequest(BaseModel):
    url: HttpUrl


class ShortenResponse(BaseModel):
    code: str
    short_url: str
    target_url: str


class StatsResponse(BaseModel):
    code: str
    target_url: str
    created_at: datetime
    total_clicks: int
