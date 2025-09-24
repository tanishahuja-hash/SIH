from fastapi import APIRouter

# Import all endpoint routers
from app.api.v1.endpoints import (
    auth,
    documents,
    fra_claims,
    assets,
    asset_mapping,
    gis,
    schemes,
    users,
    admin
)

api_router = APIRouter()

# Include all routers with their prefixes
api_router.include_router(
    auth.router,
    prefix="/auth",
    tags=["Authentication"]
)

api_router.include_router(
    documents.router,
    prefix="/documents",
    tags=["Document Processing"]
)

api_router.include_router(
    fra_claims.router,
    prefix="/fra-claims",
    tags=["FRA Claims"]
)

api_router.include_router(
    assets.router,
    prefix="/assets",
    tags=["Asset Management"]
)

api_router.include_router(
    asset_mapping.router,
    prefix="/assets",
    tags=["Asset Mapping"]
)

api_router.include_router(
    gis.router,
    prefix="/gis",
    tags=["WebGIS"]
)

api_router.include_router(
    schemes.router,
    prefix="/schemes",
    tags=["Government Schemes"]
)

api_router.include_router(
    users.router,
    prefix="/users",
    tags=["User Management"]
)

api_router.include_router(
    admin.router,
    prefix="/admin",
    tags=["Administration"]
)