"""基于 LangChain 与 LangGraph 的旅行规划工作流。"""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from typing import Any, TypedDict

from langchain_core.prompts import ChatPromptTemplate
from langgraph.graph import END, START, StateGraph

from ..models.schemas import (
    Attraction,
    Budget,
    DayPlan,
    Hotel,
    Location,
    Meal,
    TripPlan,
    TripRequest,
    WeatherInfo,
)
from ..services.amap_service import get_amap_service
from ..services.llm_service import get_llm
from ..skills.plan_revision_skill import revise_trip_plan


class TripPlanningState(TypedDict, total=False):
    """LangGraph 节点之间传递的共享状态。"""

    request: TripRequest
    attractions: list[Attraction]
    weather_info: list[WeatherInfo]
    hotels: list[Hotel]
    trip_plan: TripPlan


PLANNER_SYSTEM_PROMPT = """
你是一名专业的中文旅行规划助手，擅长为中国用户生成清晰、实用、可执行的旅行计划。

请严格遵守以下规则：
1. 只返回合法 JSON，不要输出 Markdown、解释、前后缀说明。
2. 返回结果必须符合给定的输出结构。
3. 行程要符合中国用户的表达习惯与出行习惯，描述使用简体中文。
4. 行程安排要真实、连贯，尽量避免景点之间跨度过大。
5. 预算要尽量合理，金额使用整数。
6. 如果部分信息不确定，也要补齐完整结构，并给出稳妥默认值。
"""


class LangGraphTripPlanner:
    """使用 LangGraph 编排的旅行规划器。"""

    def __init__(self) -> None:
        self.name = "LangGraph 中文旅行规划器"
        self.amap_service = get_amap_service()
        self.llm = get_llm()
        self.workflow = self._build_workflow()
        self.workflow_steps = [
            "search_attractions",
            "search_weather",
            "search_hotels",
            "generate_plan",
        ]

    def _build_workflow(self):
        """当前生成流程采用串行工作流：先取候选数据，再交给 LLM 规划。"""
        graph = StateGraph(TripPlanningState)
        graph.add_node("search_attractions", self._search_attractions_node)
        graph.add_node("search_weather", self._search_weather_node)
        graph.add_node("search_hotels", self._search_hotels_node)
        graph.add_node("generate_plan", self._generate_plan_node)

        graph.add_edge(START, "search_attractions")
        graph.add_edge("search_attractions", "search_weather")
        graph.add_edge("search_weather", "search_hotels")
        graph.add_edge("search_hotels", "generate_plan")
        graph.add_edge("generate_plan", END)

        return graph.compile()

    def plan_trip(self, request: TripRequest) -> TripPlan:
        """根据初始请求生成一份旅行计划。"""
        print("\n" + "=" * 60)
        print("开始执行 LangGraph 旅行规划工作流")
        print(f"城市: {request.city}")
        print(f"日期范围: {request.start_date} -> {request.end_date}")
        print(f"旅行天数: {request.travel_days}")
        print("=" * 60)

        try:
            result = self.workflow.invoke({"request": request})
            trip_plan = result.get("trip_plan")
            if trip_plan is None:
                raise ValueError("工作流未产出旅行计划。")
            return trip_plan
        except Exception as exc:
            print(f"旅行规划失败: {exc}")
            return self._create_fallback_plan(request)

    def revise_trip(self, current_plan: TripPlan, revision_request: str) -> TripPlan:
        """根据用户意见对现有旅行计划做二次修订。"""
        base_request = self._build_request_from_trip_plan(current_plan)

        try:
            revised_plan = revise_trip_plan(
                llm=self.llm,
                current_plan=current_plan,
                revision_request=revision_request,
            )
        except Exception as exc:
            print(f"行程修订失败: {exc}")
            raise ValueError(f"行程修订失败: {exc}") from exc

        return self._normalize_revised_plan(
            revised_plan=revised_plan,
            current_plan=current_plan,
            request=base_request,
        )

    def _search_attractions_node(self, state: TripPlanningState) -> dict[str, Any]:
        request = state["request"]
        attractions = self.amap_service.search_attractions(
            city=request.city,
            preferences=request.preferences,
            limit=max(request.travel_days * 3, 6),
        )
        return {"attractions": attractions}

    def _search_weather_node(self, state: TripPlanningState) -> dict[str, Any]:
        request = state["request"]
        weather_info = self.amap_service.get_weather(request.city)
        return {"weather_info": weather_info[: request.travel_days]}

    def _search_hotels_node(self, state: TripPlanningState) -> dict[str, Any]:
        request = state["request"]
        hotels = self.amap_service.search_hotels(
            city=request.city,
            accommodation=request.accommodation,
            limit=max(request.travel_days, 3),
        )
        return {"hotels": hotels}

    def _generate_plan_node(self, state: TripPlanningState) -> dict[str, Any]:
        request = state["request"]
        attractions = state.get("attractions", [])
        weather_info = state.get("weather_info", [])
        hotels = state.get("hotels", [])

        trip_plan = self._generate_plan_with_llm(
            request=request,
            attractions=attractions,
            weather_info=weather_info,
            hotels=hotels,
        )

        if trip_plan is None:
            trip_plan = self._create_fallback_plan(
                request=request,
                attractions=attractions,
                weather_info=weather_info,
                hotels=hotels,
            )
        else:
            trip_plan = self._normalize_plan(
                trip_plan=trip_plan,
                request=request,
                attractions=attractions,
                weather_info=weather_info,
                hotels=hotels,
            )

        return {"trip_plan": trip_plan}

    def _generate_plan_with_llm(
        self,
        request: TripRequest,
        attractions: list[Attraction],
        weather_info: list[WeatherInfo],
        hotels: list[Hotel],
    ) -> TripPlan | None:
        """调用 LLM 生成结构化旅行计划。"""
        schema = TripPlan.model_json_schema()
        prompt = ChatPromptTemplate.from_messages(
            [
                ("system", PLANNER_SYSTEM_PROMPT),
                (
                    "human",
                    """
请为 {city} 生成一份 {travel_days} 天的旅行计划。

用户原始请求：
{request_json}

候选景点：
{attractions_json}

天气信息：
{weather_json}

酒店候选：
{hotels_json}

输出结构定义：
{schema_json}

额外要求：
- 日期必须与用户请求保持一致。
- 每天尽量安排 2 到 3 个景点。
- 每天都要包含早餐、午餐、晚餐建议。
- 如果天气较差，优先安排室内景点或降低户外强度。
- 如果有酒店候选，请每天给出一个酒店推荐。
- 总预算和分项预算要尽量合理。
- 字段描述全部使用简体中文。
- 只能输出 JSON，不能输出任何解释性文字。
""".strip(),
                ),
            ]
        )

        try:
            messages = prompt.format_messages(
                city=request.city,
                travel_days=request.travel_days,
                request_json=json.dumps(request.model_dump(), ensure_ascii=False, indent=2),
                attractions_json=json.dumps([item.model_dump() for item in attractions], ensure_ascii=False, indent=2),
                weather_json=json.dumps([item.model_dump() for item in weather_info], ensure_ascii=False, indent=2),
                hotels_json=json.dumps([item.model_dump() for item in hotels], ensure_ascii=False, indent=2),
                schema_json=json.dumps(schema, ensure_ascii=False, indent=2),
            )
            response = self.llm.invoke(messages)
            content = response.content if isinstance(response.content, str) else json.dumps(response.content, ensure_ascii=False)
            payload = self._extract_json(content)
            return TripPlan.model_validate(payload)
        except Exception as exc:
            print(f"LLM 生成旅行计划失败: {exc}")
            return None

    def _extract_json(self, text: str) -> dict[str, Any]:
        """兼容模型包裹 ```json 代码块的情况，尽量提取出纯 JSON。"""
        if "```json" in text:
            start = text.find("```json") + 7
            end = text.find("```", start)
            text = text[start:end].strip()
        elif "```" in text:
            start = text.find("```") + 3
            end = text.find("```", start)
            text = text[start:end].strip()
        elif "{" in text and "}" in text:
            start = text.find("{")
            end = text.rfind("}") + 1
            text = text[start:end]

        return json.loads(text)

    def _normalize_plan(
        self,
        trip_plan: TripPlan,
        request: TripRequest,
        attractions: list[Attraction],
        weather_info: list[WeatherInfo],
        hotels: list[Hotel],
    ) -> TripPlan:
        """对初次生成的计划做结构补齐与预算修正。"""
        fallback_days = self._build_days_from_candidates(request, attractions, hotels)
        fallback_plan = TripPlan(
            city=request.city,
            start_date=request.start_date,
            end_date=request.end_date,
            days=fallback_days,
            weather_info=weather_info[: request.travel_days],
            overall_suggestions="建议提前预约热门景点，并根据天气灵活调整出行顺序。",
            budget=self._calculate_budget(fallback_days),
        )

        return self._merge_and_finalize_plan(
            candidate_plan=trip_plan,
            fallback_plan=fallback_plan,
            request=request,
        )

    def _normalize_revised_plan(
        self,
        revised_plan: TripPlan,
        current_plan: TripPlan,
        request: TripRequest,
    ) -> TripPlan:
        """对修订后的计划做结构补齐，未明确修改的部分尽量保留原值。"""
        return self._merge_and_finalize_plan(
            candidate_plan=revised_plan,
            fallback_plan=current_plan,
            request=request,
        )

    def _merge_and_finalize_plan(
        self,
        candidate_plan: TripPlan,
        fallback_plan: TripPlan,
        request: TripRequest,
    ) -> TripPlan:
        """统一处理计划的日期、缺失字段和预算。"""
        expected_dates = self._build_date_list(request.start_date, request.travel_days)

        if not candidate_plan.days:
            candidate_plan.days = fallback_plan.days

        normalized_days: list[DayPlan] = []
        for index in range(request.travel_days):
            day = candidate_plan.days[index] if index < len(candidate_plan.days) else fallback_plan.days[index]
            fallback_day = fallback_plan.days[index]

            day.date = expected_dates[index]
            day.day_index = index
            day.transportation = day.transportation or fallback_day.transportation or request.transportation
            day.accommodation = day.accommodation or fallback_day.accommodation or request.accommodation
            day.description = day.description or fallback_day.description
            day.attractions = day.attractions or fallback_day.attractions
            day.meals = day.meals or fallback_day.meals
            day.hotel = day.hotel or fallback_day.hotel

            normalized_days.append(day)

        candidate_plan.city = request.city
        candidate_plan.start_date = request.start_date
        candidate_plan.end_date = request.end_date
        candidate_plan.days = normalized_days
        candidate_plan.weather_info = candidate_plan.weather_info[: request.travel_days] or fallback_plan.weather_info
        candidate_plan.overall_suggestions = candidate_plan.overall_suggestions or fallback_plan.overall_suggestions
        candidate_plan.budget = self._calculate_budget(candidate_plan.days)

        return candidate_plan

    def _create_fallback_plan(
        self,
        request: TripRequest,
        attractions: list[Attraction] | None = None,
        weather_info: list[WeatherInfo] | None = None,
        hotels: list[Hotel] | None = None,
    ) -> TripPlan:
        """当外部服务或 LLM 失败时，返回一份规则兜底计划。"""
        attractions = attractions or []
        weather_info = weather_info or []
        hotels = hotels or []

        days = self._build_days_from_candidates(request, attractions, hotels)

        return TripPlan(
            city=request.city,
            start_date=request.start_date,
            end_date=request.end_date,
            days=days,
            weather_info=weather_info[: request.travel_days],
            overall_suggestions="建议提前预约热门景点，预留机动时间，并关注天气变化。",
            budget=self._calculate_budget(days),
        )

    def _build_days_from_candidates(
        self,
        request: TripRequest,
        attractions: list[Attraction],
        hotels: list[Hotel],
    ) -> list[DayPlan]:
        """用候选景点和酒店构造一份可展示的基础日程。"""
        dates = self._build_date_list(request.start_date, request.travel_days)
        days: list[DayPlan] = []

        fallback_attractions = attractions.copy()
        if not fallback_attractions:
            fallback_attractions = [
                Attraction(
                    name=f"{request.city}推荐景点{i + 1}",
                    address=request.city,
                    location=Location(longitude=116.397128 + i * 0.01, latitude=39.916527 + i * 0.01),
                    visit_duration=120,
                    description=f"{request.city}的经典旅行打卡点",
                    category="景点",
                    ticket_price=0,
                )
                for i in range(max(request.travel_days * 2, 2))
            ]

        for index in range(request.travel_days):
            start = index * 2
            day_attractions = fallback_attractions[start : start + 2] or fallback_attractions[:2]
            hotel = hotels[index % len(hotels)] if hotels else None
            day_meals = self._build_default_meals(request.city, index)

            days.append(
                DayPlan(
                    date=dates[index],
                    day_index=index,
                    description=f"第{index + 1}天在{request.city}的轻松行程，兼顾景点体验与休息。",
                    transportation=request.transportation,
                    accommodation=request.accommodation,
                    hotel=hotel,
                    attractions=day_attractions,
                    meals=day_meals,
                )
            )

        return days

    def _build_default_meals(self, city: str, day_index: int) -> list[Meal]:
        """为兜底计划生成餐饮建议。"""
        return [
            Meal(
                type="breakfast",
                name=f"{city}早餐推荐",
                description=f"第{day_index + 1}天早餐，建议选择酒店附近口碑餐馆。",
                estimated_cost=25,
            ),
            Meal(
                type="lunch",
                name=f"{city}午餐推荐",
                description="建议在中午景点周边安排当地特色午餐。",
                estimated_cost=50,
            ),
            Meal(
                type="dinner",
                name=f"{city}晚餐推荐",
                description="晚间可选择当地代表性餐厅，方便结束后返回住宿。",
                estimated_cost=80,
            ),
        ]

    def _calculate_budget(self, days: list[DayPlan]) -> Budget:
        """按当前行程粗略估算预算。"""
        total_attractions = sum(
            attraction.ticket_price or 0
            for day in days
            for attraction in day.attractions
        )
        total_hotels = sum(
            day.hotel.estimated_cost if day.hotel else 0
            for day in days
        )
        total_meals = sum(
            meal.estimated_cost or 0
            for day in days
            for meal in day.meals
        )
        total_transportation = max(len(days), 1) * 80

        return Budget(
            total_attractions=total_attractions,
            total_hotels=total_hotels,
            total_meals=total_meals,
            total_transportation=total_transportation,
            total=total_attractions + total_hotels + total_meals + total_transportation,
        )

    def _build_date_list(self, start_date: str, travel_days: int) -> list[str]:
        start = datetime.strptime(start_date, "%Y-%m-%d")
        return [
            (start + timedelta(days=offset)).strftime("%Y-%m-%d")
            for offset in range(travel_days)
        ]

    def _build_request_from_trip_plan(self, trip_plan: TripPlan) -> TripRequest:
        """把现有 TripPlan 还原成一份最小可用的 TripRequest。"""
        first_day = trip_plan.days[0] if trip_plan.days else None
        return TripRequest(
            city=trip_plan.city,
            start_date=trip_plan.start_date,
            end_date=trip_plan.end_date,
            travel_days=len(trip_plan.days),
            transportation=first_day.transportation if first_day else "公共交通",
            accommodation=first_day.accommodation if first_day else "舒适型酒店",
            preferences=[],
            free_text_input="",
        )


_trip_planner: LangGraphTripPlanner | None = None


def get_trip_planner_agent() -> LangGraphTripPlanner:
    """返回共享的旅行规划器实例。"""
    global _trip_planner

    if _trip_planner is None:
        _trip_planner = LangGraphTripPlanner()

    return _trip_planner
