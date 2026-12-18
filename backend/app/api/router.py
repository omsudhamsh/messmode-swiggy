from __future__ import annotations

from fastapi import APIRouter

from app.api import (
    admin,
    auth,
    colleges,
    dev,
    feedback,
    health,
    integrations,
    internal,
    menus,
    notifications,
    orders,
    rep,
    tonight,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(colleges.router)
api_router.include_router(menus.router)
api_router.include_router(tonight.router)
api_router.include_router(orders.router)
api_router.include_router(feedback.router)
api_router.include_router(notifications.router)
api_router.include_router(integrations.router)
api_router.include_router(rep.router)
api_router.include_router(admin.router)
api_router.include_router(internal.router)
api_router.include_router(dev.router)
