"""FastAPI application entrypoint."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from ..config import get_settings, print_config, validate_config
from .routes import map as map_routes
from .routes import poi, trip

settings = get_settings()

# API 入口本身保持很薄：初始化配置、挂载路由、处理启动检查。
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="基于 LangChain 和 LangGraph 的智能旅行规划助手 API",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.get_cors_origins_list(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 所有业务接口统一挂到 /api 下，便于前后端联调和后续网关转发。
app.include_router(trip.router, prefix="/api")
app.include_router(poi.router, prefix="/api")
app.include_router(map_routes.router, prefix="/api")


@app.on_event("startup")
async def startup_event():
    # 启动时先打印配置摘要并校验关键环境变量，尽量把问题暴露在应用启动阶段。
    print("\n" + "=" * 60)
    print(f"{settings.app_name} v{settings.app_version}")
    print("=" * 60)

    print_config()
    validate_config()

    print("\nAPI docs: http://localhost:8000/docs")
    print("ReDoc: http://localhost:8000/redoc")
    print("=" * 60 + "\n")


@app.on_event("shutdown")
async def shutdown_event():
    print("\n" + "=" * 60)
    print("Application shutting down...")
    print("=" * 60 + "\n")


@app.get("/")
async def root():
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "status": "running",
        "docs": "/docs",
        "redoc": "/redoc",
    }


@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "service": settings.app_name,
        "version": settings.app_version,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.api.main:app",
        host=settings.host,
        port=settings.port,
        reload=True,
    )
