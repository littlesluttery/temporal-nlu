# temporal-nlu

跨语言（中文 / 英文）自然语言时间表达解析器，基于纯标准库自研解析核心，附带可选 FastAPI HTTP 服务和内置演示页面。

解析结果统一输出为本地时间字符串 `YYYY-MM-DD HH:MM:SS`，支持秒级时间点 / 时间段、区间组合、模糊时间、法定节假日与工作日过滤，以及 `type="set"` 的不连续日期段表达。

## 特性

- **中文规则**：相对日 / 周 / 月 / 年、季度、时段、钟点（支持中文数字与秒）、时间段、日 + 时间范围组合、工作日过滤、模糊量、精确数量偏移、开放区间、中国法定节日。
- **英文规则**：相对日 / 周 / 月 / 年、时段、12/24 小时钟点（含秒）、英文时间段、日 + 时间范围组合、`past/last N` 窗口、国际节日。
- **日历层**：中国法定节假日与调休（2024–2026 年度数据 + 缺失年份退化）、US / GB / JP 国际节日规则引擎，支持 `workday_only` / `holiday_only` / `exclude_holidays` 过滤并处理过滤后的日期空洞。
- **统一输出格式**：所有 `start` / `end` / `segments` 为本地时间 `YYYY-MM-DD HH:MM:SS`（无 `T`、无偏移），时区见响应顶层 `timezone`；纯日期 / 整天结果按包含式输出 `00:00:00` → `23:59:59`。
- **协议化警告**：低置信度、开放区间、日历缺失年份、过滤后为空、DST 不存在 / 歧义时间等均以结构化 `warnings` 返回。
- **演示前端**：`GET /` 提供交互式工作台，支持全部请求选项、示例芯片、结果卡片、警告与原始 JSON 查看。

## 环境要求

- Python >= 3.8
- 核心依赖：Python 3.8 使用 `backports.zoneinfo`，Windows 使用 `tzdata`（`pyproject.toml` 已按环境声明）
- HTTP 服务与测试为可选依赖组

## 安装

```bash
# 仅解析核心
pip install -e .

# 含 HTTP API 与演示页面
pip install -e ".[api]"

# 含开发 / 测试工具
pip install -e ".[dev]"
```

## 快速开始（Python）

```python
from temporal import ParseOptions, ParseRequest, parse_text

response = parse_text(
    ParseRequest(
        text="今天八点十分30秒到下午2点30分，把穿棕色上衣的人给我筛出来，一次拉20条。",
        anchor="2026-12-23T10:30:00+08:00",
        timezone="Asia/Shanghai",
        language_hint="zh",
        country="CN",
        options=ParseOptions(max_results=5),
    )
)

print(response.to_dict())
```

输出示例：

```json
{
  "request_id": "req_5774acccb5b7",
  "anchor_used": "2026-12-23 10:30:00",
  "timezone": "Asia/Shanghai",
  "results": [
    {
      "matched_text": "今天八点十分30秒到下午2点30分",
      "type": "range",
      "start": "2026-12-23 08:10:30",
      "end": "2026-12-23 14:30:00",
      "granularity": "second",
      "confidence": 0.94,
      "source": "zh.day_time_range"
    }
  ],
  "warnings": []
}
```

整天结果示例（基准时间 `anchor` 为 `2026-12-23T10:30:00+08:00`）：

```json
// "今天"
{
  "matched_text": "今天",
  "type": "range",
  "start": "2026-12-23 00:00:00",
  "end": "2026-12-23 23:59:59",
  "granularity": "day",
  "confidence": 0.95,
  "source": "zh.relative_day"
}
```

## HTTP API

启动服务：

```bash
PYTHONPATH=src python -m uvicorn temporal.api.app:app --host 127.0.0.1 --port 8000
# 浏览器打开 http://127.0.0.1:8000/
```

解析接口：`POST /v1/temporal/parse`

```bash
curl -X POST http://127.0.0.1:8000/v1/temporal/parse \
  -H "Content-Type: application/json" \
  -d '{
    "text": "今天八点十分30秒到下午2点30分，把穿棕色上衣的人给我筛出来，一次拉20条。",
    "anchor": "2026-12-23T10:30:00+08:00",
    "timezone": "Asia/Shanghai",
    "language_hint": "zh",
    "country": "CN",
    "options": {"max_results": 5}
  }'
```

### 请求字段

| 字段 | 类型 | 必填 | 默认值 | 说明 |
|---|---|---|---|---|
| `text` | string | 是 | — | 待解析文本，最大 10000 字符 |
| `anchor` | string | 否 | 服务端当前时刻 | 基准时间，ISO 8601；不带偏移时按 `timezone` 解释 |
| `timezone` | string | 否 | `Asia/Shanghai` | IANA 时区名 |
| `language_hint` | string | 否 | 自动检测 | `zh` / `en` |
| `country` | string | 否 | `CN` | 日历规则国家：`CN` / `US` / `GB` / `JP` |
| `options.calendar_mode` | string | 否 | `none` | `none` / `workday_only` / `holiday_only` / `exclude_holidays` |
| `options.granularity` | string | 否 | `auto` | `auto` / `day`（收敛到整日） / `datetime`（等价于 `auto`） |
| `options.max_results` | integer | 否 | `5` | 1–50 |
| `options.min_confidence` | number | 否 | `0.5` | 0–1，低于阈值保留结果并追加 `LOW_CONFIDENCE` |
| `options.week_start_day` | string | 否 | `monday` | `monday` / `sunday`；旧名 `weekend_start_day` 兼容 |
| `options.include_past_candidates` | boolean | 否 | `false` | 节日是否额外保留最近一次已结束的候选 |

### 响应字段

| 字段 | 类型 | 说明 |
|---|---|---|
| `request_id` | string | `req_` + 12 位十六进制文本 |
| `anchor_used` | string | 实际使用的基准时间，`YYYY-MM-DD HH:MM:SS`（已转换到请求时区） |
| `timezone` | string | 请求时区 |
| `results[]` | array | 解析结果列表 |
| `results[].matched_text` | string | 命中的原始文本片段 |
| `results[].type` | string | `point` / `range` / `set` |
| `results[].start` / `end` | string \| null | 本地时间 `YYYY-MM-DD HH:MM:SS`；开放区间 `end = null`；`point` 时 `end == start` |
| `results[].granularity` | string | 语义精度：`day` / `hour` / `minute` / `second` |
| `results[].confidence` | number | 0–1 确定性置信度 |
| `results[].source` | string | 规则 / 组合来源，如 `zh.relative_day`、`zh.day_time_range`、`zh.workday` |
| `results[].calendar_applied` | object | 可选；`{mode, country, excluded_dates, note}` |
| `results[].segments` | array | 仅 `set`；连续日期段 `{start, end}` |
| `warnings[]` | array | 结构化警告 `{code, message, matched_text?, result_index?}` |

### 输出时间约定

- 所有时间均为请求时区下的本地时间，格式 `YYYY-MM-DD HH:MM:SS`。
- 整天 / 日粒度结果按包含式输出：`start` 为覆盖首日 `00:00:00`，`end` 为最后一天 `23:59:59`。
  - 例：`今天`（anchor 2026-12-23）→ `2026-12-23 00:00:00` → `2026-12-23 23:59:59`
  - 例：`12月26号` → `2026-12-26 00:00:00` → `2026-12-26 23:59:59`
- 时刻范围输出左端点到右端点；若终点不晚于起点则终点顺延一天。
  - 例：`今天八点十分30秒到下午2点30分` → `2026-12-23 08:10:30` → `2026-12-23 14:30:00`
- `set` 的顶层 `start` / `end` 为首段首日 `00:00:00` 与末段末日 `23:59:59`，`segments` 各段同样为包含式整天边界。
- `calendar_applied.excluded_dates` 仍为 `YYYY-MM-DD` 日期列表。

### 错误响应

校验失败统一返回 HTTP 400：

```json
{
  "error": {
    "code": "INVALID_TIMEZONE",
    "message": "Unknown or invalid timezone: Mars/Olympus",
    "field": "timezone"
  }
}
```

常见错误码：`INVALID_REQUEST`、`INVALID_TEXT`、`TEXT_TOO_LONG`、`INVALID_ANCHOR`、`INVALID_TIMEZONE`、`INVALID_LANGUAGE_HINT`、`UNSUPPORTED_COUNTRY`、`INVALID_OPTION`。

### 警告码

`LOW_CONFIDENCE`、`OPEN_INTERVAL`、`EMPTY_AFTER_CALENDAR_FILTER`、`CALENDAR_YEAR_NOT_COVERED`、`HOLIDAY_YEAR_NOT_COVERED`、`HOLIDAY_NOT_STATUTORY`、`ANCHOR_TIMEZONE_MISMATCH`、`DST_NONEXISTENT_LOCAL_TIME`、`DST_AMBIGUOUS_LOCAL_TIME`、`MAX_RESULTS_TRUNCATED`。

## 支持的表达（摘要）

- **中文**
  - 相对日：大前天 / 前天 / 昨天 / 今天 / 明天 / 后天 / 大后天 / 大大后天
  - 相对周 / 月 / 年：上周、本周、下周、上上周末、本周末、本月、月初 / 月中 / 月末、今年、上半年、Q1–Q4 等
  - 钟点：`下午三点半`、`八点十分30秒`、`下午三点十五分三十秒`、`15:30:45`、`2026年12月25日 14:00:30`
  - 时间段：`上午9点到下午5点`、`8:10:30-14:30:00`、`今天八点十分30秒到下午2点30分`
  - 日 + 时段 / 钟点：`昨天早上`、`明天下午三点`、`2026年12月25日 14:00`
  - 工作日：`本周工作日`（自动按中国法定工作日过滤，跨假期缺口输出 `set`）
  - 模糊量：`前两天`、`前几天`、`前几周`、`近几天`、`近半年`、`两三个月前` 等
  - 精确偏移：`三天前`、`两周前`、`两个月后`、`过去 2 周`
  - 开放区间：`明天起`、`从下周开始`、`下周开始`
  - 中国节日：春节、国庆节、劳动节、清明节、端午节、中秋节、元旦
- **英文**
  - `yesterday`、`today`、`tomorrow`、`last week`、`next month`、`this year`
  - `3 PM`、`3:30 pm`、`3:30:45 pm`、`15:30:45`
  - `from 9 AM to 5 PM`、`today from 8:10:30 to 14:30`
  - `yesterday morning`、`morning`、`afternoon`、`noon`、`midnight`
  - `past 3 days`、`Christmas`、`Thanksgiving`、`Easter`、`New Year's Day`

更完整的语法、优先级、日历数据与设计决策见 `docs/design.md`。

## 日历数据

- 中国法定节假日与调休数据位于 `src/temporal/calendar/data/cn/2024.json`、`2025.json`、`2026.json`。
- 国际节日规则数据位于 `src/temporal/calendar/data/intl/{US,GB,JP}.json`。
- 缺失年份退化为周末规则并返回 `CALENDAR_YEAR_NOT_COVERED` / `HOLIDAY_YEAR_NOT_COVERED` 警告；需要日历过滤但国家不支持时返回 400 `UNSUPPORTED_COUNTRY`。

## 测试与质量检查

```bash
python -m pytest
python -m ruff check src tests
python -m ruff format --check src tests
```

当前测试覆盖标准表达表、优先级、序列化、日历、时区 / DST、英文规则与 FastAPI 接口。

## 项目结构

```text
src/temporal/
  models.py            # 枚举与核心数据模型
  options.py           # 请求与选项校验
  timezones.py         # 时区与 DST 本地时间处理
  numerals.py          # 中文 / 英文数字解析
  ast_nodes.py         # 表达式 AST
  rules/               # 规则基类、中文 / 英文规则包、组合器
  resolver.py          # AST → 绝对时间区间
  serialization.py     # 统一输出格式与时区转换
  service.py           # 解析编排、重叠裁决、日历过滤
  calendar/            # 日历 Provider、CN 数据、国际节日规则
  api/                 # FastAPI 适配与演示前端静态资源
docs/design.md         # 详细设计说明
tests/                 # pytest 测试套件
pyproject.toml
```
