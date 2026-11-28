"""API v1 router aggregation."""

from fastapi import APIRouter

from app.api.v1.routers import auth, dashboard, ideas, jobs, projects

api_v1_router = APIRouter()
api_v1_router.include_router(auth.router)
api_v1_router.include_router(dashboard.router)
api_v1_router.include_router(ideas.router)
api_v1_router.include_router(projects.router)
api_v1_router.include_router(jobs.router)
