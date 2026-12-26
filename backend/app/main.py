
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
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


@app.on_event("startup")
def startup_event():
    connect_to_database()


@app.on_event("shutdown")
def shutdown_event():
    close_database()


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
