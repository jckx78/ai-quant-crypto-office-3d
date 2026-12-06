"""FastAPI application entrypoint for AI Quant Crypto Office 3D."""

from __future__ import annotations

import asyncio
import logging
import time
from contextlib import asynccontextmanager
from typing import Set

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from app.agents.quant_agents import AgentPipelineOrchestrator
from app.api.agents import router as agents_router
from app.api.health import router as health_router
from app.api.market import router as market_router
from app.api.paper_trading import router as paper_trading_router
from app.api.scanner import router as scanner_router
from app.api.settings import router as settings_router
from app.api.signals import router as signals_router
from app.config import get_settings
from app.db.database import init_db
from app.engine.paper_trader import PaperTradingEngine
from app.engine.scanner_runner import AutomatedMarketScanner
from app.services.market_service import MarketDataService
from app.services.settings_service import SettingsService

settings = get_settings()
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()

    market_service = MarketDataService(settings)
    settings_service = SettingsService(settings)
    paper_trader = PaperTradingEngine()
    orchestrator = AgentPipelineOrchestrator()
    scanner = AutomatedMarketScanner(
        market_service=market_service,
        settings_service=settings_service,
        paper_trader=paper_trader,
        orchestrator=orchestrator,
    )

    app.state.market_service = market_service
    app.state.settings_service = settings_service
    app.state.paper_trader = paper_trader
    app.state.orchestrator = orchestrator
    app.state.scanner = scanner
    app.state.ws_clients: Set[WebSocket] = set()

    async def broadcast_json(payload: dict) -> None:
        if not app.state.ws_clients:
            return
        disconnected: list[WebSocket] = []
        for ws in list(app.state.ws_clients):
            try:
                await ws.send_json(payload)
            except Exception:
                disconnected.append(ws)
        for ws in disconnected:
            app.state.ws_clients.discard(ws)

    scanner.set_broadcast(broadcast_json)

    last_paper_check = 0.0

    async def handle_ws_ticks(updates: list[dict]) -> None:
        nonlocal last_paper_check
        await broadcast_json({"type": "market_ticks", "updates": updates[:120]})

        now = time.monotonic()
        if now - last_paper_check >= 3.0:
            last_paper_check = now
            price_map = {str(u["symbol"]): float(u["last_price"]) for u in updates}
            try:
                cfg = await settings_service.get_settings()
                changed = await paper_trader.process_price_updates(price_map, cfg)
                if changed:
                    await broadcast_json(
                        {
                            "type": "paper_trades_updated",
                            "trades": [t.model_dump(mode="json") for t in changed],
                        }
                    )
            except Exception:
                pass

    market_service.ws.add_listener(handle_ws_ticks)

    await scanner.load_latest_from_db()
    await market_service.start()
    await scanner.start()
    try:
        yield
    finally:
        await scanner.stop()
        await market_service.stop()


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router)
app.include_router(market_router)
app.include_router(scanner_router)
app.include_router(signals_router)
app.include_router(agents_router)
app.include_router(paper_trading_router)
app.include_router(settings_router)


@app.websocket("/ws/stream")
async def websocket_stream(websocket: WebSocket) -> None:
    await websocket.accept()
    app.state.ws_clients.add(websocket)
    service: MarketDataService = app.state.market_service
    scanner: AutomatedMarketScanner = app.state.scanner
    orchestrator: AgentPipelineOrchestrator = app.state.orchestrator
    try:
        await websocket.send_json(
            {
                "type": "connection_status",
                "status": service.get_connection_status().model_dump(mode="json"),
            }
        )
        await websocket.send_json(
            {
                "type": "scanner_status",
                "data": (await scanner.get_status()).model_dump(mode="json"),
            }
        )
        await websocket.send_json(
            {
                "type": "agents_snapshot",
                "data": [a.model_dump(mode="json") for a in orchestrator.get_all_live_states()],
            }
        )
        while True:
            await asyncio.sleep(3.0)
            await websocket.send_json(
                {
                    "type": "connection_status",
                    "status": service.get_connection_status().model_dump(mode="json"),
                }
            )
    except WebSocketDisconnect:
        pass
    finally:
        app.state.ws_clients.discard(websocket)
