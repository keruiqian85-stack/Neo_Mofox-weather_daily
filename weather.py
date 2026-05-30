"""和风天气 API 调用层。

封装 QWeather v7 API 的 7 天天气预报查询，使用 httpx 异步请求。
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field

import httpx

logger = logging.getLogger("weather_daily")

# 和风城市名称映射（GeoID -> 中文简称）
CITY_NAMES: dict[str, str] = {
    "101230701": "苏州",
    "101281601": "东莞",
    "101270101": "成都",
    "101190601": "扬州",
    "101250501": "黄冈",
    "101030100": "天津",
    "101300101": "南宁",
    "101220701": "宿州",
    "101280101": "广州",
    "101020100": "上海",
}


@dataclass
class DailyWeather:
    """单日天气预报数据。"""

    date: str  # 日期 YYYY-MM-DD
    temp_max: int  # 最高温度 (℃)
    temp_min: int  # 最低温度 (℃)
    cond_txt_day: str  # 白天天气现象（如"晴"、"多云"）
    cond_txt_night: str  # 夜间天气现象
    wind_dir: str  # 风向
    wind_scale: str  # 风力等级
    precip: str  # 降水量（mm）
    humidity: int  # 相对湿度（%）


@dataclass
class CityWeather:
    """单个城市的完整天气预报。"""

    city: str  # 城市中文名
    geo_id: str  # GeoID
    daily: list[DailyWeather] = field(default_factory=list)
    warnings: list["WeatherWarning"] = field(default_factory=list)


@dataclass
class WeatherWarning:
    """实时天气预警数据。"""

    title: str
    type_name: str
    severity: str
    severity_color: str
    pub_time: str
    text: str


@dataclass
class TropicalStorm:
    """热带气旋列表数据。"""

    storm_id: str
    name: str
    basin: str
    year: str
    current: "TropicalPoint | None" = None
    forecast: "TropicalPoint | None" = None


@dataclass
class TropicalPoint:
    """热带气旋路径或预报点。"""

    time: str
    lat: str
    lon: str
    storm_type: str
    pressure: str
    wind_speed: str
    move_speed: str
    move_dir: str


class WeatherApiClient:
    """和风天气 API 客户端。

    和风天气 2026 起逐步停用公共 API 域名，新凭据需要使用控制台提供的专属 API Host。
    """

    DEFAULT_API_HOST = "api.qweather.com"

    def __init__(self, api_key: str, api_env: str = "de", api_host: str = "") -> None:
        self.api_key = api_key
        self.api_env = api_env
        host = (api_host or self.DEFAULT_API_HOST).strip().removeprefix("https://").removeprefix("http://")
        self.client = httpx.AsyncClient(base_url=f"https://{host}", timeout=15.0)

    async def close(self) -> None:
        """关闭 HTTP 客户端。"""
        await self.client.aclose()

    async def fetch_forecast(self, geo_id: str, days: int = 7) -> DailyWeather | None:
        """查询单个城市的未来 N 天天气预报。

        Args:
            geo_id: 和风城市 GeoID
            days: 预报天数（3 或 7）

        Returns:
            明天的天气预报数据，失败返回 None
        """
        url = f"/v7/weather/{min(days, 7)}d"
        params = {"location": geo_id, "key": self.api_key}

        try:
            resp = await self.client.get(url, params=params)
            resp.raise_for_status()
            data = resp.json()
        except httpx.HTTPStatusError as e:
            logger.error(f"天气 API 请求失败 (GeoID={geo_id}): {e}")
            return None
        except Exception as e:
            logger.error(f"天气 API 调用异常 (GeoID={geo_id}): {e}")
            return None

        if data.get("code") != "200":
            logger.error(f"天气 API 返回错误码: {data.get('code')} (GeoID={geo_id})")
            return None

        daily_list = data.get("daily", [])
        if not daily_list:
            logger.warning(f"天气 API 返回空数据 (GeoID={geo_id})")
            return None

        # 返回明天的预报（索引 1），如果没有明天则返回今天
        idx = 1 if len(daily_list) > 1 else 0
        item = daily_list[idx]

        return DailyWeather(
            date=item.get("fxDate", ""),
            temp_max=int(item.get("tempMax", 0)),
            temp_min=int(item.get("tempMin", 0)),
            cond_txt_day=item.get("textDay") or item.get("condTxtDay", ""),
            cond_txt_night=item.get("textNight") or item.get("condTxtNight", ""),
            wind_dir=item.get("windDirDay") or item.get("windDir", ""),
            wind_scale=item.get("windScaleDay") or item.get("windScale", ""),
            precip=item.get("precip", "0"),
            humidity=int(item.get("humidity", 0)),
        )

    async def fetch_warnings(self, geo_id: str) -> list[WeatherWarning]:
        """查询单个城市正在生效的天气预警。"""
        params = {"location": geo_id, "key": self.api_key}

        try:
            resp = await self.client.get("/v7/warning/now", params=params)
            resp.raise_for_status()
            data = resp.json()
        except httpx.HTTPStatusError as e:
            logger.error(f"天气预警 API 请求失败 (GeoID={geo_id}): {e}")
            return []
        except Exception as e:
            logger.error(f"天气预警 API 调用异常 (GeoID={geo_id}): {e}")
            return []

        if data.get("code") != "200":
            logger.error(f"天气预警 API 返回错误码: {data.get('code')} (GeoID={geo_id})")
            return []

        warnings: list[WeatherWarning] = []
        for item in data.get("warning", []):
            warnings.append(
                WeatherWarning(
                    title=item.get("title", ""),
                    type_name=item.get("typeName", ""),
                    severity=item.get("severity", ""),
                    severity_color=item.get("severityColor", ""),
                    pub_time=item.get("pubTime", ""),
                    text=item.get("text", ""),
                )
            )
        return warnings

    async def fetch_all_cities(self, geo_ids: list[str], days: int = 7) -> list[CityWeather]:
        """并发查询多个城市的天气预报。

        Args:
            geo_ids: GeoID 列表
            days: 预报天数

        Returns:
            各城市天气预报列表
        """
        coros = [self.fetch_forecast(geo_id, days) for geo_id in geo_ids]
        weather_list = await asyncio.gather(*coros)

        city_weathers: list[CityWeather] = []
        for geo_id, weather in zip(geo_ids, weather_list):
            if weather is not None:
                city_weathers.append(
                    CityWeather(city=CITY_NAMES.get(geo_id, geo_id), geo_id=geo_id, daily=[weather])
                )
        return city_weathers

    async def attach_warnings(self, city_weathers: list[CityWeather]) -> None:
        """为已获取天气的城市补充实时预警。"""
        warning_list = await asyncio.gather(
            *(self.fetch_warnings(cw.geo_id) for cw in city_weathers)
        )
        for city_weather, warnings in zip(city_weathers, warning_list):
            city_weather.warnings = warnings

    async def fetch_active_storms(self, basin: str = "NP", year: int | None = None) -> list[TropicalStorm]:
        """查询活跃热带气旋列表。"""
        if year is None:
            from datetime import datetime

            year = datetime.now().year

        params = {"basin": basin, "year": str(year), "key": self.api_key}

        try:
            resp = await self.client.get("/v7/tropical/storm-list", params=params)
            resp.raise_for_status()
            data = resp.json()
        except httpx.HTTPStatusError as e:
            logger.error(f"热带气旋 API 请求失败: {e}")
            return []
        except Exception as e:
            logger.error(f"热带气旋 API 调用异常: {e}")
            return []

        if data.get("code") != "200":
            logger.error(f"热带气旋 API 返回错误码: {data.get('code')}")
            return []

        storms: list[TropicalStorm] = []
        for item in data.get("storm", []):
            if item.get("isActive") != "1":
                continue
            storms.append(
                TropicalStorm(
                    storm_id=item.get("id") or item.get("stormId", ""),
                    name=item.get("name", ""),
                    basin=item.get("basin", ""),
                    year=item.get("year", ""),
                )
            )
        if storms:
            await asyncio.gather(*(self._enrich_storm(storm) for storm in storms))
        return storms

    async def _enrich_storm(self, storm: TropicalStorm) -> None:
        """补充热带气旋当前路径点和最近预报点。"""
        storm.current, storm.forecast = await asyncio.gather(
            self.fetch_storm_current(storm.storm_id),
            self.fetch_storm_forecast_point(storm.storm_id),
        )

    async def fetch_storm_current(self, storm_id: str) -> TropicalPoint | None:
        """查询活跃热带气旋最新路径点。"""
        params = {"stormid": storm_id, "key": self.api_key}

        try:
            resp = await self.client.get("/v7/tropical/storm-track", params=params)
            resp.raise_for_status()
            data = resp.json()
        except httpx.HTTPStatusError as e:
            logger.error(f"热带气旋路径 API 请求失败 (storm_id={storm_id}): {e}")
            return None
        except Exception as e:
            logger.error(f"热带气旋路径 API 调用异常 (storm_id={storm_id}): {e}")
            return None

        if data.get("code") != "200":
            logger.error(f"热带气旋路径 API 返回错误码: {data.get('code')} (storm_id={storm_id})")
            return None

        track = data.get("track") or []
        if not track:
            return None
        return _parse_tropical_point(track[-1], time_key="time")

    async def fetch_storm_forecast_point(self, storm_id: str) -> TropicalPoint | None:
        """查询活跃热带气旋最近预报点。"""
        params = {"stormid": storm_id, "key": self.api_key}

        try:
            resp = await self.client.get("/v7/tropical/storm-forecast", params=params)
            resp.raise_for_status()
            data = resp.json()
        except httpx.HTTPStatusError as e:
            logger.error(f"热带气旋预报 API 请求失败 (storm_id={storm_id}): {e}")
            return None
        except Exception as e:
            logger.error(f"热带气旋预报 API 调用异常 (storm_id={storm_id}): {e}")
            return None

        if data.get("code") != "200":
            logger.error(f"热带气旋预报 API 返回错误码: {data.get('code')} (storm_id={storm_id})")
            return None

        forecast = data.get("forecast") or []
        if not forecast:
            return None
        return _parse_tropical_point(forecast[0], time_key="fxTime")


def _parse_tropical_point(item: dict, *, time_key: str) -> TropicalPoint:
    return TropicalPoint(
        time=item.get(time_key, ""),
        lat=item.get("lat", ""),
        lon=item.get("lon", ""),
        storm_type=item.get("type", ""),
        pressure=item.get("pressure", ""),
        wind_speed=item.get("windSpeed", ""),
        move_speed=item.get("moveSpeed", ""),
        move_dir=item.get("moveDir", ""),
    )
