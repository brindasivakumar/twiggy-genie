
from fastapi import FastAPI

from app.api.restaurants import router as restaurant_router
from app.api.menu import router as menu_router
from app.api.auth import router as auth_router
from app.api.eval import router as eval_router
from app.api.cart import router as cart_router
from app.api.orders import router as orders_router

app = FastAPI(
    title="Twiggy Genie API",
    description="AI-powered restaurant ordering platform",
    version="1.0.0",
)


# Register API routers
app.include_router(restaurant_router)
app.include_router(menu_router)
app.include_router(auth_router)
app.include_router(eval_router)
app.include_router(cart_router)
app.include_router(orders_router)

@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "application": "Twiggy Genie API",
    }
