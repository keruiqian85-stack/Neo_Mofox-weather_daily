"""weather_daily 插件配置。

配置文件默认路径：config/plugins/weather_daily/config.toml
"""

from __future__ import annotations

from typing import ClassVar

from src.core.components.base.config import BaseConfig, Field, SectionBase, config_section


class WeatherDailyConfig(BaseConfig):
    """weather_daily 插件配置。"""

    config_name: ClassVar[str] = "config"
    config_description: ClassVar[str] = "每日天气预报定时发送插件配置"

    @config_section("weather")
    class WeatherSection(SectionBase):
        """天气 API 配置。"""

        api_key: str = Field(
            default="",
            description="和风天气 API Key（注册地址：https://dev.qweather.com/）",
        )
        api_env: str = Field(
            default="de",
            description="API 环境：de（大陆，推荐）或 hk（台湾/香港）",
        )
        api_host: str = Field(
            default="",
            description="和风天气专属 API Host（控制台-设置中查看，例如 abc123.qweatherapi.com）",
        )
        # 和风城市 GeoID 映射
        cities: list[str] = Field(
            default=[
                "101230701",  # 苏州
                "101281601",  # 东莞
                "101270101",  # 成都
                "101190601",  # 扬州
                "101250501",  # 黄冈
                "101030100",  # 天津
                "101300101",  # 南宁
                "101280101",  # 广州
                "101020100",  # 上海
            ],
            description="要发送天气预报的城市 GeoID 列表（和风城市编码）",
        )

    @config_section("scheduler")
    class SchedulerSection(SectionBase):
        """调度配置。"""

        send_hour: int = Field(
            default=16,
            description="每天发送天气预报的小时（0-23）",
        )
        send_minute: int = Field(
            default=0,
            description="每天发送天气预报的分钟（0-59）",
        )
        force_overwrite: bool = Field(
            default=True,
            description="如果同名调度任务已存在，是否强制覆盖",
        )

    @config_section("extras")
    class ExtrasSection(SectionBase):
        """附加天气情报配置。"""

        enable_warnings: bool = Field(
            default=True,
            description="是否附加各城市正在生效的天气预警",
        )
        enable_tropical_cyclone: bool = Field(
            default=False,
            description="是否附加活跃热带气旋情报（该接口通常会产生额外计费）",
        )
        tropical_basin: str = Field(
            default="NP",
            description="热带气旋流域，当前和风天气主要支持 NP（西北太平洋）",
        )
        max_warnings_per_city: int = Field(
            default=2,
            description="每个城市最多展示的预警数量",
        )
        max_storms: int = Field(
            default=3,
            description="最多展示的活跃热带气旋数量",
        )

    @config_section("delivery")
    class DeliverySection(SectionBase):
        """消息投递配置。"""

        target_chat_id: str = Field(
            default="",
            description="目标群聊 QQ 群号（stream_id 会基于此生成，公开发布时不要写入私人群号）",
        )
        platform: str = Field(
            default="qq",
            description="消息发送的平台名称",
        )

    weather: WeatherSection = Field(default_factory=WeatherSection)
    scheduler: SchedulerSection = Field(default_factory=SchedulerSection)
    extras: ExtrasSection = Field(default_factory=ExtrasSection)
    delivery: DeliverySection = Field(default_factory=DeliverySection)
