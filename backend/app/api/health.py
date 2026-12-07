"""Health check and Binance connection status endpoints."""

from fastapi import APIRouter, Request

from app.models.market import ConnectionStatusResponse
from app.services.market_service import MarketDataService

router = APIRouter(tags=["health"])


@router.get("/")
async def root() -> dict:
    return {
        "status": "ok",
        "service": "AI Quant Crypto Office 3D Backend",
        "health": "/api/health",
        "docs": "/docs",
    }


@router.get("/api/health")
async def health_check(request: Request) -> dict:
    service: MarketDataService = request.app.state.market_service
    conn = service.get_connection_status()
    return {
        "status": "ok",
        "service": "ai-quant-crypto-office-3d",
        "binance": conn.model_dump(mode="json"),
    }


@router.get("/api/connection-status", response_model=ConnectionStatusResponse)
async def connection_status(request: Request, verify_ping: bool = False) -> ConnectionStatusResponse:
    service: MarketDataService = request.app.state.market_service
    if verify_ping:
        await service.rest.ping()
    return service.get_connection_status()
