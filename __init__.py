"""weather_daily 插件 - 每日天气预报定时发送。"""

from .config import WeatherDailyConfig
from .weather import WeatherApiClient, CITY_NAMES

__all__ = ["WeatherDailyConfig", "WeatherApiClient", "CITY_NAMES"]
