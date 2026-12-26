
import os
import asyncio

from app.services.order_status_service import advance_due_orders

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routes.auth import router as auth_router
from app.routes.genie import router as genie_router
from app.routes.profile import router as profile_router
from app.routes.restaurants import router as restaurants_router
from app.routes.carts import router as carts_router
from app.routes.orders import router as orders_router

from app.database.mongodb import (
    connect_to_database,
    close_database
)

from app.routes.evaluation import router as evaluation_router


app = FastAPI(
    title="Twiggy Genie API",
    description="AI-powered food ordering backend",
    version="1.0.0"
)


# Comma-separated list, e.g. https://your-app.vercel.app
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        origin.strip().rstrip("/")
        for origin in os.getenv(
            "FRONTEND_ORIGINS",
            "http://localhost:3000"
        ).split(",")
        if origin.strip()
    ],
    allow_methods=["*"],
    allow_headers=["*"]
)


order_simulator_task = None


async def run_order_simulator():
    interval = max(5, int(os.getenv("ORDER_SIMULATOR_INTERVAL_SECONDS", "15")))
    while True:
        try:
            advanced = await asyncio.to_thread(advance_due_orders)
            if advanced:
                print(f"Order simulator advanced {advanced} order(s).")
        except Exception as error:
            # Keep the API alive if a simulator tick fails; next tick retries.
            print(f"Order simulator tick failed: {error}")
        await asyncio.sleep(interval)


@app.on_event("startup")
async def startup_event():
    global order_simulator_task
    connect_to_database()
    order_simulator_task = asyncio.create_task(run_order_simulator())


@app.on_event("shutdown")
async def shutdown_event():
    global order_simulator_task
    if order_simulator_task:
        order_simulator_task.cancel()
        try:
            await order_simulator_task
        except asyncio.CancelledError:
            pass
        order_simulator_task = None
    close_database()


app.include_router(
    auth_router,
    prefix="/api/auth",
    tags=["Authentication"]
)


app.include_router(
    evaluation_router,
    prefix="/api/eval",
    tags=["Evaluation"]
)


@app.get("/")
def home():
    return {
        "message": "Welcome to Twiggy Genie API",
        "status": "running"
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}

app.include_router(
    profile_router,
    prefix="/api/profile",
    tags=["Profile"]
)

app.include_router(
    restaurants_router,
    prefix="/api/restaurants",
    tags=["Restaurants"]
)

app.include_router(
    carts_router,
    prefix="/api/cart",
    tags=["Cart"]
)

app.include_router(
    orders_router,
    prefix="/api/orders",
    tags=["Orders"]
)

app.include_router(
    genie_router,
    prefix="/api/genie",
    tags=["Genie"]
)
