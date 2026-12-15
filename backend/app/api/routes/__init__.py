from fastapi import APIRouter

from app.api.routes.analytics import router as analytics_router
from app.api.routes.body_metrics import router as body_metrics_router
from app.api.routes.days import router as days_router
from app.api.routes.lab import router as lab_router
from app.api.routes.nutrition import router as nutrition_router
from app.api.routes.protocol import router as protocol_router
from app.api.routes.workouts import router as workouts_router

ROUTERS: list[APIRouter] = [
    days_router,
    body_metrics_router,
    workouts_router,
    nutrition_router,
    protocol_router,
    lab_router,
    analytics_router,
]
