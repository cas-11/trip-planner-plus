"""旅行规划相关接口。"""

from fastapi import APIRouter, HTTPException

from ...agents.trip_planner_agent import get_trip_planner_agent
from ...models.schemas import TripPlanResponse, TripRequest, TripRevisionRequest

router = APIRouter(prefix="/trip", tags=["旅行规划"])


@router.post(
    "/plan",
    response_model=TripPlanResponse,
    summary="生成旅行计划",
    description="根据用户输入生成一份完整的旅行计划。",
)
async def plan_trip(request: TripRequest):
    try:
        agent = get_trip_planner_agent()
        trip_plan = agent.plan_trip(request)

        return TripPlanResponse(
            success=True,
            message="旅行计划生成成功",
            data=trip_plan,
        )
    except Exception as exc:
        print(f"生成旅行计划失败: {exc}")
        raise HTTPException(
            status_code=500,
            detail=f"生成旅行计划失败: {exc}",
        ) from exc


@router.post(
    "/revise",
    response_model=TripPlanResponse,
    summary="修订旅行计划",
    description="根据用户对当前计划的意见，生成一份新的旅行计划。",
)
async def revise_trip(request: TripRevisionRequest):
    try:
        agent = get_trip_planner_agent()
        trip_plan = agent.revise_trip(
            current_plan=request.current_plan,
            revision_request=request.revision_request,
        )

        return TripPlanResponse(
            success=True,
            message="旅行计划修订成功",
            data=trip_plan,
        )
    except Exception as exc:
        print(f"修订旅行计划失败: {exc}")
        raise HTTPException(
            status_code=500,
            detail=f"修订旅行计划失败: {exc}",
        ) from exc


@router.get(
    "/health",
    summary="健康检查",
    description="检查旅行规划服务是否正常。",
)
async def health_check():
    try:
        agent = get_trip_planner_agent()
        return {
            "status": "healthy",
            "service": "trip-planner",
            "planner_name": agent.name,
            "workflow_steps": agent.workflow_steps,
            "supports_revision": True,
        }
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"服务不可用: {exc}",
        ) from exc
