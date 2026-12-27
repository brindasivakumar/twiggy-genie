
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import os

from app.api.restaurants import router as restaurant_router
from app.api.menu import router as menu_router
from app.api.auth import router as auth_router
from app.api.eval import router as eval_router
from app.api.cart import router as cart_router
from app.api.orders import router as orders_router
from app.api.users import router as users_router

app = FastAPI(
    title="Twiggy Genie API",
    description="AI-powered restaurant ordering platform",
    version="1.0.0",
)

# CORS configuration
# Read allowed origins from CORS_ORIGINS env var (comma-separated).
# Default to development origins if not set.
cors_origins_str = os.getenv(
    "CORS_ORIGINS",
    "http://127.0.0.1:5173,http://localhost:5173",
)
cors_origins = [origin.strip() for origin in cors_origins_str.split(",")]

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)


# Register API routers
app.include_router(restaurant_router)
app.include_router(menu_router)
app.include_router(auth_router)
app.include_router(eval_router)
app.include_router(cart_router)
app.include_router(orders_router)
app.include_router(users_router)

@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "application": "Twiggy Genie API",
    }
