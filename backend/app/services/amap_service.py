"""Amap Web Service client wrappers."""

from __future__ import annotations

from typing import Any, Optional

import httpx

from ..config import get_settings
from ..models.schemas import Attraction, Hotel, Location, POIInfo, WeatherInfo

AMAP_BASE_URL = "https://restapi.amap.com"

_amap_service: "AmapService | None" = None


def _parse_location(raw_location: str | None) -> Optional[Location]:
    if not raw_location or "," not in raw_location:
        return None

    try:
        longitude_str, latitude_str = raw_location.split(",", 1)
        return Location(longitude=float(longitude_str), latitude=float(latitude_str))
    except (TypeError, ValueError):
        return None


def _safe_float(value: Any) -> Optional[float]:
    if value in (None, "", []):
        return None

    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _safe_int(value: Any, default: int = 0) -> int:
    if value in (None, "", []):
        return default

    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


class AmapService:
    """Thin wrapper around the Amap Web Service API."""

    def __init__(self) -> None:
        settings = get_settings()
        if not settings.amap_api_key:
            raise ValueError("AMAP_API_KEY is required.")

        self.api_key = settings.amap_api_key
        self.timeout = 20.0

    def _request(self, path: str, params: dict[str, Any]) -> dict[str, Any]:
        # 所有高德 Web Service 调用统一走这里，便于集中处理鉴权、超时和错误格式。
        request_params = {"key": self.api_key, **params}

        with httpx.Client(base_url=AMAP_BASE_URL, timeout=self.timeout) as client:
            response = client.get(path, params=request_params)
            response.raise_for_status()
            data = response.json()

        status = data.get("status")
        if status not in (None, "1", 1):
            raise ValueError(data.get("info") or data.get("errmsg") or "Amap request failed.")

        return data

    def _search_place(self, keywords: str, city: str, citylimit: bool = True, offset: int = 10) -> list[dict[str, Any]]:
        # 地点搜索是景点、酒店等候选数据的共同底座，因此抽成内部通用方法。
        data = self._request(
            "/v3/place/text",
            {
                "keywords": keywords,
                "city": city,
                "citylimit": "true" if citylimit else "false",
                "offset": str(offset),
                "page": "1",
                "extensions": "all",
            },
        )
        return data.get("pois", []) or []

    def search_poi(self, keywords: str, city: str, citylimit: bool = True) -> list[POIInfo]:
        pois = self._search_place(keywords=keywords, city=city, citylimit=citylimit)
        results: list[POIInfo] = []

        for poi in pois:
            location = _parse_location(poi.get("location"))
            if location is None:
                continue

            results.append(
                POIInfo(
                    id=poi.get("id") or "",
                    name=poi.get("name") or keywords,
                    type=poi.get("type") or "POI",
                    address=poi.get("address") or poi.get("pname") or city,
                    location=location,
                    tel=poi.get("tel") or None,
                )
            )

        return results

    def search_attractions(self, city: str, preferences: list[str], limit: int = 9) -> list[Attraction]:
        # 先把业务里的“偏好标签”映射成更适合高德搜索的关键词，
        # 再去重、补图和补默认字段，最终转成统一的 Attraction 模型。
        keyword_map = {
            "历史文化": ["博物馆", "古迹", "历史景点"],
            "自然风光": ["公园", "风景区", "自然景区"],
            "美食": ["美食街", "步行街", "热门景点"],
            "购物": ["商圈", "步行街", "购物中心"],
            "艺术": ["美术馆", "艺术中心", "展览馆"],
            "休闲": ["城市公园", "休闲广场", "景区"],
        }

        search_terms: list[str] = []
        if preferences:
            for preference in preferences[:3]:
                search_terms.extend(keyword_map.get(preference, [preference]))
        else:
            search_terms = ["热门景点", "景区", "公园"]

        seen: set[str] = set()
        attractions: list[Attraction] = []

        for keyword in search_terms:
            if len(attractions) >= limit:
                break

            for poi in self._search_place(keyword, city, citylimit=True, offset=6):
                poi_id = poi.get("id") or ""
                if not poi_id or poi_id in seen:
                    continue

                location = _parse_location(poi.get("location"))
                if location is None:
                    continue

                seen.add(poi_id)
                photo_list = poi.get("photos") or []
                attractions.append(
                    Attraction(
                        name=poi.get("name") or keyword,
                        address=poi.get("address") or city,
                        location=location,
                        visit_duration=120,
                        description=poi.get("type") or f"{city}推荐景点",
                        category=(poi.get("type") or "景点").split(";")[0],
                        rating=_safe_float(poi.get("biz_ext", {}).get("rating") or poi.get("rating")),
                        photos=[photo.get("url") for photo in photo_list if photo.get("url")],
                        poi_id=poi_id,
                        image_url=photo_list[0].get("url") if photo_list else None,
                        ticket_price=0,
                    )
                )

                if len(attractions) >= limit:
                    break

        return attractions

    def search_hotels(self, city: str, accommodation: str, limit: int = 5) -> list[Hotel]:
        # 酒店搜索目前是“高德候选 + 本地预算估算”的轻量策略，
        # 后续如果接入更细的酒店数据源，可以只替换这里。
        keyword_map = {
            "经济型酒店": "经济型酒店",
            "舒适型酒店": "舒适型酒店",
            "豪华酒店": "豪华酒店",
            "民宿": "民宿",
        }
        estimated_cost_map = {
            "经济型酒店": 300,
            "舒适型酒店": 500,
            "豪华酒店": 900,
            "民宿": 400,
        }

        keyword = keyword_map.get(accommodation, "酒店")
        hotels: list[Hotel] = []

        for poi in self._search_place(keyword, city, citylimit=True, offset=limit):
            location = _parse_location(poi.get("location"))
            if location is None:
                continue

            rating_value = poi.get("biz_ext", {}).get("rating") or poi.get("rating") or ""
            hotels.append(
                Hotel(
                    name=poi.get("name") or keyword,
                    address=poi.get("address") or city,
                    location=location,
                    price_range=accommodation,
                    rating=str(rating_value),
                    distance="市区范围内",
                    type=(poi.get("type") or accommodation).split(";")[0],
                    estimated_cost=estimated_cost_map.get(accommodation, 400),
                )
            )

            if len(hotels) >= limit:
                break

        return hotels

    def geocode(self, address: str, city: Optional[str] = None) -> Optional[Location]:
        params: dict[str, Any] = {"address": address}
        if city:
            params["city"] = city

        data = self._request("/v3/geocode/geo", params)
        geocodes = data.get("geocodes") or []
        if not geocodes:
            return None

        return _parse_location(geocodes[0].get("location"))

    def get_weather(self, city: str) -> list[WeatherInfo]:
        # 高德天气接口需要 adcode，先地理编码一次再查天气可以提高稳定性。
        city_geocode = self._request("/v3/geocode/geo", {"address": city})
        geocodes = city_geocode.get("geocodes") or []
        city_code = geocodes[0].get("adcode") if geocodes else city

        data = self._request(
            "/v3/weather/weatherInfo",
            {
                "city": city_code,
                "extensions": "all",
            },
        )

        forecasts = data.get("forecasts") or []
        if not forecasts:
            return []

        casts = forecasts[0].get("casts") or []
        weather_list: list[WeatherInfo] = []
        for cast in casts:
            weather_list.append(
                WeatherInfo(
                    date=cast.get("date") or "",
                    day_weather=cast.get("dayweather") or "",
                    night_weather=cast.get("nightweather") or "",
                    day_temp=_safe_int(cast.get("daytemp")),
                    night_temp=_safe_int(cast.get("nighttemp")),
                    wind_direction=cast.get("daywind") or "",
                    wind_power=cast.get("daypower") or "",
                )
            )

        return weather_list

    def plan_route(
        self,
        origin_address: str,
        destination_address: str,
        origin_city: Optional[str] = None,
        destination_city: Optional[str] = None,
        route_type: str = "walking",
    ) -> dict[str, Any]:
        # 路线规划统一先做地理编码，把上层传入的自然语言地址转换成坐标。
        origin = self.geocode(origin_address, origin_city)
        destination = self.geocode(destination_address, destination_city)

        if origin is None or destination is None:
            raise ValueError("Failed to geocode route addresses.")

        origin_text = f"{origin.longitude},{origin.latitude}"
        destination_text = f"{destination.longitude},{destination.latitude}"

        if route_type == "driving":
            data = self._request(
                "/v3/direction/driving",
                {"origin": origin_text, "destination": destination_text},
            )
            route = (data.get("route") or {}).get("paths") or []
            first_path = route[0] if route else {}
            distance = float(_safe_float(first_path.get("distance")) or 0)
            duration = _safe_int(first_path.get("duration"))
        elif route_type == "transit":
            data = self._request(
                "/v3/direction/transit/integrated",
                {
                    "origin": origin_text,
                    "destination": destination_text,
                    "city": origin_city or destination_city or "",
                    "cityd": destination_city or origin_city or "",
                },
            )
            route = (data.get("route") or {}).get("transits") or []
            first_path = route[0] if route else {}
            distance = float(_safe_float(first_path.get("distance")) or 0)
            duration = _safe_int(first_path.get("duration"))
        else:
            data = self._request(
                "/v3/direction/walking",
                {"origin": origin_text, "destination": destination_text},
            )
            route = (data.get("route") or {}).get("paths") or []
            first_path = route[0] if route else {}
            distance = float(_safe_float(first_path.get("distance")) or 0)
            duration = _safe_int(first_path.get("duration"))

        return {
            "distance": distance,
            "duration": duration,
            "route_type": route_type,
            "description": f"{route_type} route from {origin_address} to {destination_address}",
        }

    def get_poi_detail(self, poi_id: str) -> dict[str, Any]:
        data = self._request("/v3/place/detail", {"id": poi_id})
        pois = data.get("pois") or []
        return pois[0] if pois else {}

    def health_metadata(self) -> dict[str, Any]:
        return {
            "provider": "amap-webservice",
            "configured": True,
        }


def get_amap_service() -> AmapService:
    """Return a shared Amap service instance."""
    global _amap_service

    if _amap_service is None:
        # 共享单例可以减少重复读取配置，也便于后续统一接入监控或缓存。
        _amap_service = AmapService()

    return _amap_service
