"""项目中使用的 Pydantic 数据模型。"""

from typing import List, Optional, Union

from pydantic import BaseModel, Field, field_validator


class TripRequest(BaseModel):
    """初次生成旅行计划时的请求结构。"""

    city: str = Field(..., description="目的地城市")
    start_date: str = Field(..., description="开始日期，格式 YYYY-MM-DD")
    end_date: str = Field(..., description="结束日期，格式 YYYY-MM-DD")
    travel_days: int = Field(..., description="旅行天数", ge=1, le=30)
    transportation: str = Field(..., description="交通方式偏好")
    accommodation: str = Field(..., description="住宿偏好")
    preferences: List[str] = Field(default_factory=list, description="旅行偏好标签")
    free_text_input: Optional[str] = Field(default="", description="额外的自然语言要求")


class TripRevisionRequest(BaseModel):
    """根据当前计划做二次修改时的请求结构。"""

    current_plan: "TripPlan" = Field(..., description="当前已生成的旅行计划")
    revision_request: str = Field(..., description="用户对当前旅行计划的修改意见")


class POISearchRequest(BaseModel):
    """POI 搜索请求。"""

    keywords: str = Field(..., description="搜索关键词")
    city: str = Field(..., description="城市")
    citylimit: bool = Field(default=True, description="是否限制在当前城市范围内")


class RouteRequest(BaseModel):
    """路线规划请求。"""

    origin_address: str = Field(..., description="起点地址")
    destination_address: str = Field(..., description="终点地址")
    origin_city: Optional[str] = Field(default=None, description="起点城市")
    destination_city: Optional[str] = Field(default=None, description="终点城市")
    route_type: str = Field(default="walking", description="路线类型：walking/driving/transit")


class Location(BaseModel):
    """经纬度坐标。"""

    longitude: float = Field(..., description="经度")
    latitude: float = Field(..., description="纬度")


class Attraction(BaseModel):
    """景点信息。"""

    name: str = Field(..., description="景点名称")
    address: str = Field(..., description="景点地址")
    location: Location = Field(..., description="景点坐标")
    visit_duration: int = Field(..., description="建议游览时长，单位分钟")
    description: str = Field(..., description="景点描述")
    category: Optional[str] = Field(default="景点", description="景点类别")
    rating: Optional[float] = Field(default=None, description="评分")
    photos: List[str] = Field(default_factory=list, description="图片 URL 列表")
    poi_id: Optional[str] = Field(default="", description="POI ID")
    image_url: Optional[str] = Field(default=None, description="封面图片 URL")
    ticket_price: int = Field(default=0, description="门票价格")


class Meal(BaseModel):
    """餐饮信息。"""

    type: str = Field(..., description="餐别：breakfast/lunch/dinner/snack")
    name: str = Field(..., description="餐饮名称")
    address: Optional[str] = Field(default=None, description="地址")
    location: Optional[Location] = Field(default=None, description="坐标")
    description: Optional[str] = Field(default=None, description="描述")
    estimated_cost: int = Field(default=0, description="预估花费")


class Hotel(BaseModel):
    """住宿信息。"""

    name: str = Field(..., description="酒店名称")
    address: str = Field(default="", description="酒店地址")
    location: Optional[Location] = Field(default=None, description="酒店坐标")
    price_range: str = Field(default="", description="价格范围")
    rating: str = Field(default="", description="评分")
    distance: str = Field(default="", description="距离说明")
    type: str = Field(default="", description="住宿类型")
    estimated_cost: int = Field(default=0, description="预估花费")


class DayPlan(BaseModel):
    """单日行程。"""

    date: str = Field(..., description="日期，格式 YYYY-MM-DD")
    day_index: int = Field(..., description="第几天，从 0 开始")
    description: str = Field(..., description="当日安排说明")
    transportation: str = Field(..., description="交通方式")
    accommodation: str = Field(..., description="住宿偏好")
    hotel: Optional[Hotel] = Field(default=None, description="推荐酒店")
    attractions: List[Attraction] = Field(default_factory=list, description="景点列表")
    meals: List[Meal] = Field(default_factory=list, description="餐饮列表")


class WeatherInfo(BaseModel):
    """天气信息。"""

    date: str = Field(..., description="日期，格式 YYYY-MM-DD")
    day_weather: str = Field(default="", description="白天天气")
    night_weather: str = Field(default="", description="夜间天气")
    day_temp: Union[int, str] = Field(default=0, description="白天气温")
    night_temp: Union[int, str] = Field(default=0, description="夜间气温")
    wind_direction: str = Field(default="", description="风向")
    wind_power: str = Field(default="", description="风力")

    @field_validator("day_temp", "night_temp", mode="before")
    @classmethod
    def parse_temperature(cls, value):
        """把类似 25°C、25℃ 的字符串温度转成整数。"""
        if isinstance(value, str):
            cleaned = (
                value.replace("°C", "")
                .replace("℃", "")
                .replace("°", "")
                .strip()
            )
            try:
                return int(cleaned)
            except ValueError:
                return 0
        return value


class Budget(BaseModel):
    """预算汇总。"""

    total_attractions: int = Field(default=0, description="景点门票总价")
    total_hotels: int = Field(default=0, description="酒店总价")
    total_meals: int = Field(default=0, description="餐饮总价")
    total_transportation: int = Field(default=0, description="交通总价")
    total: int = Field(default=0, description="总预算")


class TripPlan(BaseModel):
    """完整旅行计划。"""

    city: str = Field(..., description="目的地城市")
    start_date: str = Field(..., description="开始日期")
    end_date: str = Field(..., description="结束日期")
    days: List[DayPlan] = Field(..., description="每日行程")
    weather_info: List[WeatherInfo] = Field(default_factory=list, description="天气信息")
    overall_suggestions: str = Field(..., description="总体建议")
    budget: Optional[Budget] = Field(default=None, description="预算信息")


class TripPlanResponse(BaseModel):
    """旅行计划接口响应。"""

    success: bool = Field(..., description="是否成功")
    message: str = Field(default="", description="响应消息")
    data: Optional[TripPlan] = Field(default=None, description="旅行计划数据")


class POIInfo(BaseModel):
    """POI 信息。"""

    id: str = Field(..., description="POI ID")
    name: str = Field(..., description="名称")
    type: str = Field(..., description="类型")
    address: str = Field(..., description="地址")
    location: Location = Field(..., description="坐标")
    tel: Optional[str] = Field(default=None, description="电话")


class POISearchResponse(BaseModel):
    """POI 搜索响应。"""

    success: bool = Field(..., description="是否成功")
    message: str = Field(default="", description="响应消息")
    data: List[POIInfo] = Field(default_factory=list, description="POI 列表")


class RouteInfo(BaseModel):
    """路线信息。"""

    distance: float = Field(..., description="距离，单位米")
    duration: int = Field(..., description="耗时，单位秒")
    route_type: str = Field(..., description="路线类型")
    description: str = Field(..., description="路线说明")


class RouteResponse(BaseModel):
    """路线规划响应。"""

    success: bool = Field(..., description="是否成功")
    message: str = Field(default="", description="响应消息")
    data: Optional[RouteInfo] = Field(default=None, description="路线数据")


class WeatherResponse(BaseModel):
    """天气查询响应。"""

    success: bool = Field(..., description="是否成功")
    message: str = Field(default="", description="响应消息")
    data: List[WeatherInfo] = Field(default_factory=list, description="天气数据")


class ErrorResponse(BaseModel):
    """通用错误响应。"""

    success: bool = Field(default=False, description="是否成功")
    message: str = Field(..., description="错误消息")
    error_code: Optional[str] = Field(default=None, description="错误码")


TripRevisionRequest.model_rebuild()
