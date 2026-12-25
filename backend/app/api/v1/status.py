from fastapi import APIRouter

from app.api.deps import SettingsDep

router = APIRouter()


@router.get("/status")
def api_status(settings: SettingsDep) -> dict[str, str | bool]:
    return {
        "service": settings.app_name,
        "version": "v1",
        "phase": "pilot",
        "eval_hooks_enabled": settings.eval_hooks_enabled,
        "operator_token_required": bool(settings.ops_api_token) or settings.is_production,
    }
