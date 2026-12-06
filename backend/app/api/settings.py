"""Persistent system settings API endpoints."""

from fastapi import APIRouter, Request

from app.models.trading import SystemSettingsModel
from app.services.settings_service import SettingsService

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("", response_model=SystemSettingsModel)
async def get_system_settings(request: Request) -> SystemSettingsModel:
    svc: SettingsService = request.app.state.settings_service
    return await svc.get_settings()


@router.put("", response_model=SystemSettingsModel)
async def update_system_settings(
    request: Request,
    payload: SystemSettingsModel,
) -> SystemSettingsModel:
    svc: SettingsService = request.app.state.settings_service
    return await svc.update_settings(payload)
