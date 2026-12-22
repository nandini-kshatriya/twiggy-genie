import asyncio
import logging
from contextlib import asynccontextmanager, suppress

from anyio import to_thread
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .config import settings
from .db import session_scope
from .mcp_http import wrap_with_mcp
from .mcp_server import mcp
from .seed import init_db
from .services.catalog import catalog
from .services.errors import DomainError
from .services.events import bus
from .services.orders import advance_active_orders

log = logging.getLogger("twiggy")


def _check_production_settings() -> None:
    if not settings.is_sqlite and settings.jwt_secret in ("", "dev-only-change-me"):
        raise RuntimeError("Set JWT_SECRET before running against a real database.")


def _advance_orders() -> list:
    with session_scope() as s:
        return advance_active_orders(s)


async def order_simulator(stop: asyncio.Event) -> None:
    """Moves orders along PLACED → … → DELIVERED and pushes each change to the user's open tabs."""
    while not stop.is_set():
        try:
            for user_id, view in await to_thread.run_sync(_advance_orders):
                bus.publish(user_id, "order", view)
        except Exception:  # keep the loop alive; the next tick retries
            log.exception("order simulator tick failed")
        with suppress(TimeoutError):
            await asyncio.wait_for(stop.wait(), timeout=settings.sim_tick_seconds)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    _check_production_settings()
    await to_thread.run_sync(init_db)
    with session_scope() as s:
        catalog.load(s)
    bus.bind_loop(asyncio.get_running_loop())
    stop = asyncio.Event()
    sim = asyncio.create_task(order_simulator(stop))
    async with mcp.session_manager.run():
        yield
    stop.set()
    await sim


api = FastAPI(title="Twiggy", version="1.0.0", lifespan=lifespan)
api.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@api.exception_handler(DomainError)
async def domain_error_handler(_request: Request, exc: DomainError):
    return JSONResponse(status_code=exc.status_code, content=exc.to_dict())


@api.get("/api/health")
def health():
    return {
        "ok": True,
        "restaurants": len(catalog.restaurants),
        "dishes": len(catalog.dishes),
        "agent": "llm" if settings.llm_enabled else "rules",
    }


from .api import accounts, chat, commerce, groups  # noqa: E402

api.include_router(accounts.router)
api.include_router(commerce.router)
api.include_router(chat.router)
api.include_router(groups.router)

_dist = settings.frontend_dist
if (_dist / "index.html").exists():
    api.mount("/assets", StaticFiles(directory=_dist / "assets"), name="assets")

    @api.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        if path.startswith("api/"):
            return JSONResponse(status_code=404, content={"error": "NOT_FOUND"})
        candidate = (_dist / path).resolve()
        if path and candidate.is_file() and candidate.is_relative_to(_dist.resolve()):
            return FileResponse(candidate)
        return FileResponse(_dist / "index.html")


app = wrap_with_mcp(api, settings.public_base_url)
