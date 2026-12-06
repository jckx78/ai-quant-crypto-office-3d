"""Market scanner endpoints and automation controls (START/STOP/SCAN AGAIN/PAUSE/RESUME)."""

from __future__ import annotations

import asyncio
from typing import List, Optional

from fastapi import APIRouter, Query, Request

from app.engine.scanner_runner import AutomatedMarketScanner
from app.models.trading import ScannerRow, ScannerStatusResponse

router = APIRouter(prefix="/api/scanner", tags=["scanner"])


@router.get("/status", response_model=ScannerStatusResponse)
async def get_scanner_status(request: Request) -> ScannerStatusResponse:
    scanner: AutomatedMarketScanner = request.app.state.scanner
    return await scanner.get_status()


@router.get("/results", response_model=List[ScannerRow])
async def get_scanner_results(
    request: Request,
    trend: Optional[str] = Query(default=None),
    direction: Optional[str] = Query(default=None),
) -> List[ScannerRow]:
    scanner: AutomatedMarketScanner = request.app.state.scanner
    rows = scanner.latest_rows
    if trend:
        rows = [r for r in rows if r.trend.value == trend.upper()]
    if direction:
        rows = [r for r in rows if r.signal_direction.value == direction.upper()]
    return rows


@router.post("/start", response_model=ScannerStatusResponse)
async def start_scanner(request: Request) -> ScannerStatusResponse:
    scanner: AutomatedMarketScanner = request.app.state.scanner
    await scanner.start()
    return await scanner.get_status()


@router.post("/stop", response_model=ScannerStatusResponse)
async def stop_scanner(request: Request) -> ScannerStatusResponse:
    scanner: AutomatedMarketScanner = request.app.state.scanner
    await scanner.stop()
    return await scanner.get_status()


@router.post("/pause", response_model=ScannerStatusResponse)
async def pause_scanner(request: Request) -> ScannerStatusResponse:
    scanner: AutomatedMarketScanner = request.app.state.scanner
    await scanner.pause()
    return await scanner.get_status()


@router.post("/resume", response_model=ScannerStatusResponse)
async def resume_scanner(request: Request) -> ScannerStatusResponse:
    scanner: AutomatedMarketScanner = request.app.state.scanner
    await scanner.resume()
    return await scanner.get_status()


@router.post("/scan-now")
async def trigger_scan_now(
    request: Request,
    limit: Optional[int] = Query(default=None, ge=1, le=200),
) -> dict:
    scanner: AutomatedMarketScanner = request.app.state.scanner
    if scanner._scan_lock.locked():
        return {"status": "already_scanning"}
    asyncio.create_task(scanner.run_scan_cycle(max_pairs_override=limit))
    return {"status": "scan_started"}
