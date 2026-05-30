# weather_daily

Neo-MoFox 每日天气预报插件。插件会在每天固定时间调用和风天气 API，汇总多个城市的明日天气，并发送到指定 QQ 群聊。

## 功能

- 每日定时发送多个城市的明日天气预报
- 支持按和风天气 GeoID 配置城市列表
- 支持附加当地实时天气预警
- 可选附加活跃热带气旋情报
- 自动复用框架的 `StreamManager` 生成群聊 `stream_id`

## 目录结构

```text
plugins/weather_daily/
├── __init__.py
├── config.example.toml
├── config.py
├── manifest.json
├── plugin.py
└── weather.py
```

## 依赖

- Neo-MoFox `>= 1.0.0`
- Python `>= 3.11`
- `httpx`
- 和风天气开发者账号与 API Key

插件依赖已在 `manifest.json` 的 `python_dependencies` 中声明。

## 配置

插件配置文件路径：

```text
config/plugins/weather_daily/config.toml
```

示例：

```toml
[weather]
api_key = "YOUR_QWEATHER_API_KEY"
api_env = "de"
api_host = "YOUR_DEDICATED_HOST.qweatherapi.com"
cities = ["101230701", "101281601", "101020100"]

[scheduler]
send_hour = 16
send_minute = 0
force_overwrite = true

[extras]
enable_warnings = true
enable_tropical_cyclone = false
tropical_basin = "NP"
max_warnings_per_city = 2
max_storms = 3

[delivery]
target_chat_id = "YOUR_QQ_GROUP_ID"
platform = "qq"
```

### 配置项说明

| 配置项 | 说明 |
| --- | --- |
| `weather.api_key` | 和风天气 API Key，必填 |
| `weather.api_env` | API 环境标记，默认 `de` |
| `weather.api_host` | 和风天气专属 API Host，新凭据建议填写控制台提供的专属域名 |
| `weather.cities` | 城市 GeoID 列表 |
| `scheduler.send_hour` | 每天发送小时，范围 `0-23` |
| `scheduler.send_minute` | 每天发送分钟，范围 `0-59` |
| `scheduler.force_overwrite` | 同名调度任务存在时是否覆盖 |
| `extras.enable_warnings` | 是否附加实时天气预警 |
| `extras.enable_tropical_cyclone` | 是否附加热带气旋情报，可能产生额外 API 计费 |
| `extras.tropical_basin` | 热带气旋流域，默认 `NP` |
| `extras.max_warnings_per_city` | 每个城市最多展示的预警数量 |
| `extras.max_storms` | 最多展示的活跃热带气旋数量 |
| `delivery.target_chat_id` | 目标 QQ 群号，必填 |
| `delivery.platform` | 消息平台，默认 `qq` |

## 城市 GeoID

和风天气使用 GeoID 标识城市。可以在和风天气控制台或城市查询接口中查找需要的城市编码。

插件内置了部分常用城市名称映射：

| GeoID | 城市 |
| --- | --- |
| `101230701` | 苏州 |
| `101281601` | 东莞 |
| `101270101` | 成都 |
| `101190601` | 扬州 |
| `101250501` | 黄冈 |
| `101030100` | 天津 |
| `101300101` | 南宁 |
| `101220701` | 宿州 |
| `101280101` | 广州 |
| `101020100` | 上海 |

未在映射表中的 GeoID 仍可查询，消息中会直接显示 GeoID。

## 消息示例

```text
【明日天气预报】2026-05-29

━━━━━━━━━━━━━━━
苏州  🌡️ 18~28℃  晴转多云  北风3-4级
东莞  🌡️ 24~32℃  晴  南风2-3级

【当地预警】
苏州: 雷电黄色预警（黄色）

━━━━━━━━━━━━━━━
更新时间: 16:00
```

## 发布前注意

- 不要把真实 `api_key`、专属 `api_host`、私人群号提交到 GitHub。
- 建议只提交插件目录和一份脱敏后的示例配置。
- `enable_tropical_cyclone` 可能调用额外接口并产生计费，公开示例建议保持 `false`。
- 如果你同时保留 `weather_daily2`，注意它和 `weather_daily` 代码高度重复，插件名、配置目录和任务名需要保持一致，避免加载两个插件时行为混淆。

## 许可

按所在仓库的许可证发布。
