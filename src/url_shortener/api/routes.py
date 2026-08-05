from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from url_shortener.core.codegen import generate_code
from url_shortener.core.config import settings
from url_shortener.core.rate_limit import rate_limit
from url_shortener.db.redis import redis_client
from url_shortener.db.session import get_db
from url_shortener.models import Click, Link
from url_shortener.schemas import ShortenRequest, ShortenResponse, StatsResponse

router = APIRouter()

CACHE_TTL_SECONDS = 3600
MAX_CODE_ATTEMPTS = 5


@router.post("/shorten", response_model=ShortenResponse, dependencies=[Depends(rate_limit)])
async def shorten_url(payload: ShortenRequest, db: AsyncSession = Depends(get_db)) -> ShortenResponse:
    target_url = str(payload.url)

    for _ in range(MAX_CODE_ATTEMPTS):
        code = generate_code()
        link = Link(code=code, target_url=target_url)
        db.add(link)
        try:
            await db.commit()
        except IntegrityError:
            await db.rollback()
            continue
        else:
            await redis_client.set(f"link:{code}", target_url, ex=CACHE_TTL_SECONDS)
            return ShortenResponse(
                code=code,
                short_url=f"{settings.base_url}/{code}",
                target_url=target_url,
            )

    raise HTTPException(status_code=500, detail="Could not generate a unique code, try again")


@router.get("/{code}")
async def redirect_to_target(
    code: str, request: Request, background_tasks: BackgroundTasks, db: AsyncSession = Depends(get_db)
) -> RedirectResponse:
    cache_key = f"link:{code}"
    target_url = await redis_client.get(cache_key)

    link_id: int | None = None
    if target_url is None:
        result = await db.execute(select(Link).where(Link.code == code))
        link = result.scalar_one_or_none()
        if link is None:
            raise HTTPException(status_code=404, detail="Link not found")
        target_url = link.target_url
        link_id = link.id
        await redis_client.set(cache_key, target_url, ex=CACHE_TTL_SECONDS)
    else:
        result = await db.execute(select(Link.id).where(Link.code == code))
        link_id = result.scalar_one_or_none()

    if link_id is not None:
        background_tasks.add_task(
            _log_click,
            link_id=link_id,
            user_agent=request.headers.get("user-agent"),
            referrer=request.headers.get("referer"),
        )

    return RedirectResponse(url=target_url, status_code=307)


async def _log_click(link_id: int, user_agent: str | None, referrer: str | None) -> None:
    from url_shortener.db.session import async_session_factory

    async with async_session_factory() as session:
        session.add(Click(link_id=link_id, user_agent=user_agent, referrer=referrer))
        await session.commit()


@router.get("/stats/{code}", response_model=StatsResponse)
async def get_stats(code: str, db: AsyncSession = Depends(get_db)) -> StatsResponse:
    result = await db.execute(select(Link).where(Link.code == code))
    link = result.scalar_one_or_none()
    if link is None:
        raise HTTPException(status_code=404, detail="Link not found")

    count_result = await db.execute(select(func.count()).select_from(Click).where(Click.link_id == link.id))
    total_clicks = count_result.scalar_one()

    return StatsResponse(
        code=link.code,
        target_url=link.target_url,
        created_at=link.created_at,
        total_clicks=total_clicks,
    )
