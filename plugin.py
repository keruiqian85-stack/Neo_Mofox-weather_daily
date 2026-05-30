"""weather_daily 插件入口。

每天定时发送多个城市的天气预报到指定群聊。
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta

from src.core.components import BasePlugin, register_plugin
from src.kernel.concurrency import get_task_manager
from src.kernel.logger import get_logger
from src.kernel.scheduler import TriggerType

from .config import WeatherDailyConfig
from .weather import TropicalStorm, WeatherApiClient


logger = get_logger("weather_daily")
SECONDS_PER_DAY = 24 * 60 * 60


def _format_weather_message(
    city_weathers: list,
    storms: list[TropicalStorm] | None = None,
    show_tropical_cyclone: bool = False,
    max_warnings_per_city: int = 2,
) -> str:
    """将城市天气预报格式化为群消息文本。

    格式示例：
    【明日天气预报】2026-05-29
    ━━━━━━━━━━━━━━━
    苏州  🌤️ 18~28℃ 晴转多云 北风3-4级
    东莞  ☀️ 24~32℃ 晴 南风2-3级
    ...
    """
    forecast_date = city_weathers[0].daily[0].date if city_weathers and city_weathers[0].daily else ""
    if not forecast_date:
        forecast_date = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")

    lines = [f"【明日天气预报】{forecast_date}", "", "━━━━━━━━━━━━━━━"]

    # 按输入顺序排列
    for cw in city_weathers:
        daily = cw.daily[0]
        temp = f"{daily.temp_min}~{daily.temp_max}℃"
        cond = daily.cond_txt_day if daily.cond_txt_day != daily.cond_txt_night else daily.cond_txt_day
        wind = f"{daily.wind_dir}{daily.wind_scale}级" if daily.wind_scale else ""

        parts = [cw.city, "🌡️", temp, cond]
        if wind:
            parts.append(wind)
        lines.append("  ".join(parts))

    warning_lines: list[str] = []
    for cw in city_weathers:
        for warning in cw.warnings[:max(0, max_warnings_per_city)]:
            title = warning.title or warning.type_name or "天气预警"
            level = warning.severity or warning.severity_color
            label = f"{title}（{level}）" if level else title
            warning_lines.append(f"{cw.city}: {label}")

    if warning_lines:
        lines.append("")
        lines.append("【当地预警】")
        lines.extend(warning_lines)

    if show_tropical_cyclone:
        lines.append("")
        lines.append("【热带气旋】")
        if storms:
            for storm in storms:
                name = storm.name or storm.storm_id or "未命名"
                lines.append(f"{name}  {storm.basin}  {storm.storm_id}")
                if storm.current:
                    lines.append(f"  当前: {_format_tropical_point(storm.current)}")
                if storm.forecast:
                    lines.append(f"  预报: {_format_tropical_point(storm.forecast)}")
        else:
            lines.append("暂无活跃热带气旋")

    lines.append("")
    lines.append("━━━━━━━━━━━━━━━")
    lines.append(f"更新时间: {datetime.now().strftime('%H:%M')}")

    return "\n".join(lines)


def _format_tropical_point(point: object) -> str:
    parts: list[str] = []
    time = getattr(point, "time", "")
    storm_type = getattr(point, "storm_type", "")
    lat = getattr(point, "lat", "")
    lon = getattr(point, "lon", "")
    wind_speed = getattr(point, "wind_speed", "")
    pressure = getattr(point, "pressure", "")
    move_dir = getattr(point, "move_dir", "")
    move_speed = getattr(point, "move_speed", "")

    if time:
        parts.append(time.replace("T", " "))
    if storm_type:
        parts.append(storm_type)
    if lat and lon:
        parts.append(f"{lat}N {lon}E")
    if wind_speed:
        parts.append(f"最大风速{wind_speed}m/s")
    if pressure:
        parts.append(f"中心气压{pressure}hPa")
    if move_dir or move_speed:
        move = f"{move_dir}{move_speed}km/h" if move_speed else move_dir
        parts.append(f"移动{move}")

    return "，".join(parts) if parts else "暂无详细路径数据"


@register_plugin
class WeatherDailyPlugin(BasePlugin):
    """每日天气预报定时发送插件。"""

    plugin_name: str = "weather_daily"
    plugin_description: str = "每天定时发送多个城市的天气预报到指定群聊"
    plugin_version: str = "0.1.0"

    configs: list[type] = [WeatherDailyConfig]
    dependent_components: list[str] = []

    def __init__(self, config: WeatherDailyConfig | None = None) -> None:
        super().__init__(config)
        self._schedule_id: str | None = None
        self._register_task_id: str | None = None
        self._client: WeatherApiClient | None = None

    def get_components(self) -> list[type]:
        """返回本插件提供的组件类。"""
        return []

    async def on_plugin_loaded(self) -> None:
        """插件加载完成后：等待 scheduler 就绪后注册调度任务。"""
        tm = get_task_manager()
        task = tm.create_task(
            self._register_schedule_when_ready(),
            name="weather_daily_register_schedule",
            daemon=True,
        )
        self._register_task_id = task.task_id

    async def on_plugin_unloaded(self) -> None:
        """插件卸载前：移除 schedule 并清理资源。"""
        from src.kernel.scheduler import get_unified_scheduler

        if self._schedule_id:
            scheduler = get_unified_scheduler()
            try:
                await scheduler.remove_schedule(self._schedule_id)
            except Exception:
                pass

        if self._register_task_id:
            try:
                get_task_manager().cancel_task(self._register_task_id)
            except Exception:
                pass

        if self._client:
            try:
                await self._client.close()
            except Exception:
                pass

    async def _register_schedule_when_ready(self) -> None:
        """等待 scheduler 运行后注册调度任务。"""
        from src.kernel.scheduler import get_unified_scheduler

        if not isinstance(self.config, WeatherDailyConfig):
            logger.warning("weather_daily config 未加载，无法注册 schedule")
            return

        scheduler = get_unified_scheduler()

        # 等待 scheduler.start() 就绪
        for attempt in range(600):
            try:
                self._schedule_id = await self._create_next_schedule()
                logger.info(f"weather_daily 调度任务已注册 (ID: {self._schedule_id[:8]}...)")
                return
            except RuntimeError:
                await asyncio.sleep(0.5)
                continue
            except Exception as e:
                logger.warning(f"注册 weather_daily 调度任务失败: {e}")
                await asyncio.sleep(2.0)

        logger.warning("等待 scheduler 就绪超时，weather_daily 调度任务未注册")

    async def _create_next_schedule(self) -> str:
        """注册每日固定时间发送任务。"""
        from src.kernel.scheduler import get_unified_scheduler

        if not isinstance(self.config, WeatherDailyConfig):
            raise RuntimeError("weather_daily config 未加载")

        trigger_at = _make_trigger_time(
            self.config.scheduler.send_hour,
            self.config.scheduler.send_minute,
        )
        scheduler = get_unified_scheduler()
        schedule_id = await scheduler.create_schedule(
            callback=self._send_weather_job,
            trigger_type=TriggerType.TIME,
            trigger_config={
                "trigger_at": trigger_at.isoformat(),
                "interval_seconds": SECONDS_PER_DAY,
            },
            is_recurring=True,
            task_name="weather_daily_daily",
            force_overwrite=self.config.scheduler.force_overwrite,
        )
        self._schedule_id = schedule_id
        logger.info(f"weather_daily 下一次发送时间: {trigger_at:%Y-%m-%d %H:%M:%S}, 间隔: 24小时")
        return schedule_id

    async def _send_weather_job(self) -> None:
        """调度回调：获取天气预报并发送到群聊。"""
        if not isinstance(self.config, WeatherDailyConfig):
            logger.error("weather_daily config 未加载，跳过天气预报发送")
            return

        api_key = self.config.weather.api_key.strip()
        if not api_key:
            logger.warning("weather_daily API Key 未配置，跳过天气预报发送")
            return

        # 初始化客户端（复用连接）
        if self._client is None:
            self._client = WeatherApiClient(
                api_key=api_key,
                api_env=self.config.weather.api_env,
                api_host=self.config.weather.api_host,
            )

        geo_ids = self.config.weather.cities
        city_weathers = await self._client.fetch_all_cities(geo_ids, days=7)

        if not city_weathers:
            logger.warning("天气 API 返回空结果，未发送消息")
            return

        # 过滤掉无效数据
        city_weathers = [cw for cw in city_weathers if cw.daily]

        if not city_weathers:
            logger.warning("天气 API 没有返回有效数据，未发送消息")
            return

        if self.config.extras.enable_warnings:
            await self._client.attach_warnings(city_weathers)

        storms: list[TropicalStorm] = []
        if self.config.extras.enable_tropical_cyclone:
            storms = await self._client.fetch_active_storms(
                basin=self.config.extras.tropical_basin,
            )
            storms = storms[: max(0, self.config.extras.max_storms)]

        message = _format_weather_message(
            city_weathers,
            storms=storms,
            show_tropical_cyclone=self.config.extras.enable_tropical_cyclone,
            max_warnings_per_city=self.config.extras.max_warnings_per_city,
        )

        # Use the framework stream id for this group instead of a hand-written
        # id. send_api resolves group/private targets from StreamManager.
        from src.core.managers.stream_manager import get_stream_manager

        group_id = str(self.config.delivery.target_chat_id)
        if not group_id:
            logger.warning("weather_daily 目标群聊未配置，跳过天气预报发送")
            return

        platform = self.config.delivery.platform
        chat_stream = await get_stream_manager().get_or_create_stream(
            platform=platform,
            group_id=group_id,
            chat_type="group",
        )
        stream_id = chat_stream.stream_id

        from src.app.plugin_system.api.send_api import send_text

        success = await send_text(
            content=message,
            stream_id=stream_id,
            platform=platform,
        )

        if success:
            logger.info(f"weather_daily 天气预报已发送到 {stream_id}")
        else:
            logger.error(f"weather_daily 天气预报发送失败 (stream_id={stream_id})")


def _make_trigger_time(send_hour: int = 16, send_minute: int = 0) -> datetime:
    """构造今天的发送时间点。"""
    now = datetime.now()
    trigger = now.replace(
        hour=max(0, min(23, send_hour)),
        minute=max(0, min(59, send_minute)),
        second=0,
        microsecond=0,
    )
    # 如果已经过了今天的时间点，设为明天的
    if trigger <= now:
        trigger = trigger + timedelta(days=1)
    return trigger
