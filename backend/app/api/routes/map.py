"""Map service API routes."""

from fastapi import APIRouter, HTTPException, Query

from ...models.schemas import POISearchResponse, RouteRequest, RouteResponse, WeatherResponse
from ...services.amap_service import get_amap_service

router = APIRouter(prefix="/map", tags=["地图服务"])


@router.get(
    "/poi",
    response_model=POISearchResponse,
    summary="搜索 POI",
    description="根据关键词搜索感兴趣地点。",
)
async def search_poi(
    keywords: str = Query(..., description="搜索关键词", examples=["故宫"]),
    city: str = Query(..., description="城市", examples=["北京"]),
    citylimit: bool = Query(True, description="是否限制在当前城市内"),
):
    try:
        service = get_amap_service()
        pois = service.search_poi(keywords, city, citylimit)

        return POISearchResponse(
            success=True,
            message="POI 搜索成功",
            data=pois,
        )
    except Exception as exc:
        print(f"POI 搜索失败: {exc}")
        raise HTTPException(
            status_code=500,
            detail=f"POI 搜索失败: {exc}",
        ) from exc


@router.get(
    "/weather",
    response_model=WeatherResponse,
    summary="查询天气",
    description="查询指定城市的天气信息。",
)
async def get_weather(
    city: str = Query(..., description="城市名称", examples=["北京"]),
):
    try:
        service = get_amap_service()
        weather_info = service.get_weather(city)

        return WeatherResponse(
            success=True,
            message="天气查询成功",
            data=weather_info,
        )
    except Exception as exc:
        print(f"天气查询失败: {exc}")
        raise HTTPException(
            status_code=500,
            detail=f"天气查询失败: {exc}",
        ) from exc


@router.post(
    "/route",
    response_model=RouteResponse,
    summary="规划路线",
    description="规划两点之间的路线。",
)
async def plan_route(request: RouteRequest):
    try:
        service = get_amap_service()
        route_info = service.plan_route(
            origin_address=request.origin_address,
            destination_address=request.destination_address,
            origin_city=request.origin_city,
            destination_city=request.destination_city,
            route_type=request.route_type,
        )

        return RouteResponse(
            success=True,
            message="路线规划成功",
            data=route_info,
        )
    except Exception as exc:
        print(f"路线规划失败: {exc}")
        raise HTTPException(
            status_code=500,
            detail=f"路线规划失败: {exc}",
        ) from exc


@router.get(
    "/health",
    summary="健康检查",
    description="检查地图服务是否正常。",
)
async def health_check():
    try:
        service = get_amap_service()
        return {
            "status": "healthy",
            "service": "map-service",
            **service.health_metadata(),
        }
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"服务不可用: {exc}",
        ) from exc
