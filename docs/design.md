# 自然语言时间解析：详细设计（对齐稿）

本文档是对 `deepseek_markdown_20261226_b8d85c.md` 设计方案的工程落地稿，已确认以下决策：

| 决策点 | 结论 |
|---|---|
| 运行时依赖 | 解析核心与日历层纯标准库自研；仅 HTTP 适配层使用 FastAPI |
| 区间语义 | 内部统一半开 `[start, end)`；外部输出统一为本地时间字符串 `YYYY-MM-DD HH:MM:SS`（无时区偏移，时区见顶层 `timezone`） |
| 日粒度端点 | 纯日期/整日结果（含 `SET` 与 `segments`）按包含式输出：`start` 为当日 `00:00:00`，`end` 为最后一天 `23:59:59`；时刻范围终点取右端点原值 |
| 粒度约定 | 所有 `start`/`end`/`segments` 端点固定为秒级 `YYYY-MM-DD HH:MM:SS`；`granularity` 字段保留表达式语义精度（`day` / `hour` / `minute` / `second`），时间范围（由钟点/时段组成及 `日 + 时间范围`）统一为 `second` |
| 日历过滤空洞 | 用 `type="set"` + `segments` 表达不连续日期段，同时保留 `calendar_applied.excluded_dates` 明细 |
| 置信度与警告 | `warnings` 使用结构化对象（`code` / `message` / `matched_text` / `result_index`） |
| 默认值 | `timezone="Asia/Shanghai"`，`country="CN"`，`anchor` 省略取服务端当前时刻 |
| 日历过滤后为空 | 不产出结果项，仅在顶层 `warnings` 中追加 `EMPTY_AFTER_CALENDAR_FILTER` |

## 1. 环境与工程基线

- 代码兼容 Python ≥ 3.8（当前运行环境为 3.8.5）：
  - `zoneinfo` 通过兼容导入：3.9+ 用标准库 `zoneinfo`，3.8 用条件依赖 `backports.zoneinfo`；
  - Windows 缺少系统时区库，使用数据包 `tzdata`；
  - 枚举采用 `class X(str, Enum)`；类型注解统一 `from __future__ import annotations` 延迟求值，运行期对外模型使用 `typing.Optional` 等 3.8 可求值写法；
  - 数据文件使用标准库 `json`（不依赖 `tomllib`/`tomli`）。
- 目录采用 `src` 布局，`pyproject.toml` 声明包信息、可选依赖组 `api` / `dev`。
- 全程时区感知 `datetime`，禁止 naive datetime 参与运算。
- 质量工具：`pytest`（测试）、`ruff`（lint/format）、`mypy`（类型检查，按环境可用情况执行）。

## 2. 包结构

```text
src/temporal/
  __init__.py            # 对外导出 parse_text、ParseRequest、ParseOptions 等
  models.py              # 枚举、Interval、ParsedItem、ParseResponse、WarningEntry、CalendarApplied
  errors.py              # TemporalError / RequestValidationError
  options.py             # ParseOptions、ParseRequest、字段校验与 anchor 解析
  timezones.py           # zoneinfo 兼容导入、时区校验、本地时间 DST 消歧
  numerals.py            # 中文数字 / 英文数词解析
  lexicon/
    schema.py            # Lexeme 定义
    zh.py                # 中文词表与别名映射
    en.py                # 英文词表
  ast_nodes.py           # 表达式 AST（frozen dataclass）
  rules/
    base.py              # Rule 协议、Candidate、REGISTRY 的注册与构建
    zh.py                # 中文规则（含秒级钟点）
    en.py                # 英文规则（含秒级钟点）
    composers.py         # 邻接/连接词组合：日+时段、日+钟点、时段/钟点区间、日+时间范围、日区间、“工作日”、开放区间
  resolver.py            # AST + anchor + tz → Resolution，含周/月/年/模糊量/偏移计算
  score.py               # 确定性置信度常量与小工具
  calendar/
    provider.py          # CalendarProvider 协议、注册表、领域标签
    cn.py                # 中国法定节假日与调休（年度数据 + 缺失年份退化）
    intl.py              # 国际节假日规则引擎（固定日、第 n 个周几、复活节）
    data/
      cn/2024.json  2025.json  2026.json
      intl/US.json  GB.json  JP.json
  service.py             # 解析编排：扫描→规则→重叠裁决→解析→日历→收尾
  serialization.py       # 内部模型 → API JSON（含 end 语义转换）
  api/
    app.py               # FastAPI 应用与路由
    schemas.py           # Pydantic 请求/响应模型（3.8 兼容写法）
tests/
  ...
```

## 3. 核心模型约定

- `Interval(start: datetime, end: datetime | None, granularity: Granularity)`：`end is None` 表示开放区间；`POINT` 时 `end == start`。
- `ParsedItem`：`matched_text / type / start / end / granularity / confidence / source / calendar_applied / segments`。
- `DateSegment(start: date, end: date)`：内部日粒度、两端包含，仅用于 `type="set"` 与 `segments`；序列化时转换为包含式本地时间字符串（`00:00:00` / `23:59:59`）。
- 序列化规则：
  - 所有结果（`range` / `point` / `set`）的 `start`、`end`、`segments` 端点均输出本地时间 `YYYY-MM-DD HH:MM:SS`（无 `T`、无时区偏移）；`point` 输出 `end == start`。
  - 整日/日粒度结果按包含式输出：`start` 为覆盖首日 `00:00:00`，`end` 为最后一天 `23:59:59`。例如 `昨天` 输出 `2026-12-22 00:00:00` → `2026-12-22 23:59:59`；`今天`（anchor 2026-12-23）输出 `2026-12-23 00:00:00` → `2026-12-23 23:59:59`；`本周` 输出周一 `00:00:00` → 周日 `23:59:59`。
  - 时间范围（`zh.time_range` / `zh.day_time_range` / `en.time_range` / `en.day_time_range`）统一 `granularity="second"`，起点为左端点、终点为右端点；若终点不晚于起点则终点顺延一天。例如 `今天八点十分30秒到下午2点30分` 输出 `2026-12-23 08:10:30` → `2026-12-23 14:30:00`。
  - 开放区间：`start` 为本地时间字符串，`end = null`，并产生 `OPEN_INTERVAL` 警告。
  - `set`：顶层 `start` 为首段首日 `00:00:00`、`end` 为末段末日 `23:59:59`；`segments` 各段同样为首日 `00:00:00` 至末日 `23:59:59`；`calendar_applied.excluded_dates` 仍为 `YYYY-MM-DD` 日期列表。
  - `options.granularity="day"`：把任意结果收敛到其覆盖的整日（语义 `granularity="day"`，仍输出 `00:00:00` → `23:59:59`）。
  - `options.granularity="datetime"`：与 `auto` 等价（输出始终为 `YYYY-MM-DD HH:MM:SS`），保留该枚举值用于协议兼容。

## 4. 解析管线

```text
text
 → normalize()          全角数字、全角冒号/连字符/波浪号/空格规范化为等长 ASCII，保持偏移不变
 → match_atoms()        按语言包运行全部原子规则，产出 Candidate(span, expr, priority, confidence, source)
 → compose()            邻接组合（日+时段、日+钟点、日+时间范围）、连接词区间组合、工作日后缀、开放区间
 → resolve_overlaps()   按 (priority 降序, span 长度降序, confidence 降序) 贪心，保留原文顺序
 → resolve_expr()       anchor + timezone + provider → Resolution（可能为 None：非法日期等）
 → apply_calendar()     options.calendar_mode 或表达自带 workday 意图 → RANGE / SET / 空
 → finalize()           置信度阈值警告、max_results 截断、granularity 选项、序列化
```

- 语言包：`language_hint="zh"` 只跑中文包，`"en"` 只跑英文包；省略时按文本是否含 CJK 字符确定主包顺序，主包优先保证同 span 冲突时中文规则优先。
- 规则注册：`Rule` 含 `rule_id`、`language`、`priority`、`pattern`、`confidence` 与 `build(match) -> Expr | None`。新增表达优先新增规则/词表项，不修改主流程。
- 优先级分层（数值越大越优先）：
  - 102 绝对日期时间（ISO 等）
  - 100 绝对日期
  - 98 时段+钟点、显式日期+钟点（直接规则）
  - 94 钟点（冒号 / 带时段）
  - 92 组合区间（连接词）、工作日复合
  - 88 相对日/周/月/年、节假日名、模糊表表达
  - 84 单独时段词
  - 82 模糊滚动窗口 / 过去 N
  - 86 精确数量偏移（N 天前/后）
- 重叠裁决贪心且确定，不做置信度融合投票。

## 5. 中文规则覆盖（首期完整）

- 时段：凌晨 00–05、清晨 05–08、早上 05–09、上午 08–12、中午 11–13、下午 13–18、傍晚 18–19、晚上 19–23、深夜 23–24:00、午夜 00:00 单点。粒度 `hour`。
- 相对日：昨天/昨日、前天、大前天、今天/今日、明天/明日、后天、大后天、大大后天（偏移 -3…+4，含 -2/-1/0/1/2/3/4）。
- 相对周：上周、本周/这周/这一周、下周、上上周（完整周）；上周末、上上周末、本周末、这周末、下周末（周六至周日）。周起始默认周一，可由 `options.week_start_day="sunday"` 调整；“周末”固定为属于该周的周六加紧随其后的周日。
- 相对月：上月/上个月、上上月/上上个月、本月/这个月/这月、下月/下个月；月初（1–10）、月中（11–20）、月末/月底（21–月末）。
- 相对年：前年、去年、今年、明年；上半年、下半年；第一/二/三/四季度、Q1–Q4。
- 钟点：`时段? + 中文数字/阿拉伯数字 + 点/时 + (半 | N分 | N分N秒 | N秒 | 数字分N秒)`，分/秒支持中文数字（如“八点十分30秒”“下午三点十五分三十秒”）；`时段? + H:MM(:SS)?` 24 小时制。带时段始终匹配；裸“N点”仅在带分/秒/半时匹配，裸“N点”整点需前接日锚点（今天、明天、日期等）或后接“到/至/连接词 + 另一钟点”，避免“三点意见”等误报。秒范围 0–59，非法秒数不产出结果。时段消歧：
  - 凌晨 12 → 00:00；上午/早上/清晨 12 → 12:00；
  - 中午 1–10 → 13–22（12 → 12:00）；
  - 下午/傍晚 h<12 → h+12；
  - 晚上 h<12 → h+12；晚上/深夜 12 → 次日 00:00（`day_shift=1`）；深夜 0–5 保持凌晨时刻。
- 组合：
  - 日 + 时段（昨天早上）→ 当日时段交集；
  - 日 + 钟点（明天下午三点 / 2026年12月25日 14:00）→ 单点；
  - 日 + 时间范围（今天八点十分30秒到下午2点30分 / 2026年12月25日 08:10:30到14:30）→ 以该日为基准的时间范围，`granularity="second"`；
  - 钟点/时段 + 连接词（到/至/~/～/—/–/-）+ 钟点/时段（上午9点到下午5点）→ 当日区间；结束不晚于开始时顺延一天；统一 `granularity="second"`；
  - 日级 + 连接词 + 日级（昨天到后天）→ 日区间；
  - 日/周 + `工作日`（本周工作日）→ 强制工作日过滤；
  - 前缀 `从` 或后缀 `起`/`开始`（明天起、从下周开始）→ 开放区间 `end=null`。
- 绝对日期：`YYYY年M月D日/号`、`YYYY-MM-DD`、`M月D日/号`（无年份取锚点年）、ISO 日期时间 `YYYY-MM-DD[T ]HH:MM(:SS)?`；非法日期不产出结果。
- 精确数量偏移：`N天/日/周/星期/个星期/个月/月/年 + 前后/之前之后/以前以后`，输出单日（日粒度）。
- 模糊量（§15 全表）：前两天/前两三天、前几天/前几日、前几周/前几个星期、前几个月、一两周前、两三个月前、一两年前（过去片段，截止不含锚点日）；近几天/最近几天、近几周/最近几周、近几个月/最近几个月、近半年/最近半年、近一年/最近一年（滚动窗口，含锚点日）；`过去 N 天/周/个月/年` 精确回溯。实现上两类分开建模，测试显式断言“前几天”不含锚点日、“近几天”含锚点日。
- 中国法定假日名：春节、国庆节/国庆、劳动节/五一、清明节/清明、端午节/端午、中秋节/中秋、元旦/元旦节；按中国年度数据解析为假期区间；锚点当日已过该假期则取下一年的未结束/未来一次；`include_past_candidates=true` 额外保留最近一次已结束假期。
- 国际节日名：Christmas/Christmas Day、Thanksgiving/Thanksgiving Day、Easter/Easter Sunday、New Year's Day/New Year；按内置规则（固定日、第 4 个周四、复活节 computus）计算单日。`country` 对应日历不把该节日列为法定假日时追加 `HOLIDAY_NOT_STATUTORY` 警告，但不丢弃结果。

## 6. 英文规则覆盖（首期基础包）

- 时段：morning 05–12、afternoon 12–18、evening 18–22、night 22–24、noon 12:00 单点、midnight 00:00 单点。
- 相对日：yesterday、today、tomorrow、day before yesterday、day after tomorrow。
- 周/月/年：last/this/next week、last/this/next weekend、last/this/next month、last/this/next year。
- 钟点：`H AM/PM`、`H:MM AM/PM`、`H:MM:SS AM/PM`、24 小时 `H:MM(:SS)?`；连接词 `to/until/till/through/-/–` 组成区间（from 9 AM to 5 PM，匹配片段可含前导 from），时间段统一 `granularity="second"`。
- 组合：yesterday morning 等日+时段；`today from 8:10:30 to 14:30` 等日+时间范围；`past/last N days/weeks/months/years` 滚动窗口。
- 节日：Christmas、Thanksgiving、Easter、New Year's Day。

## 7. 置信度与警告

确定性查表（`score.py`）：

| 类别 | 分值 |
|---|---|
| 绝对日期/时间 | 0.98 |
| 精确相对日/周/月/年、绝对日期 | 0.95 |
| 时段+钟点、钟点区间 | 0.92–0.95 |
| 日+时段、日+钟点、工作日复合 | 0.90–0.93 |
| 单独时段 | 0.88 |
| 精确数量偏移、过去 N | 0.90 / 0.85 |
| 模糊表表达 | 0.60–0.75（逐项配置） |
| 法定/国际节日名 | 0.90 / 0.85 |
| 开放区间 | 基础分 − 0.02 |

- 默认阈值 `min_confidence=0.5`；低于阈值保留结果并产生 `LOW_CONFIDENCE`。
- 警告代码：`LOW_CONFIDENCE`、`OPEN_INTERVAL`、`EMPTY_AFTER_CALENDAR_FILTER`、`CALENDAR_YEAR_NOT_COVERED`、`HOLIDAY_YEAR_NOT_COVERED`、`HOLIDAY_NOT_STATUTORY`、`ANCHOR_TIMEZONE_MISMATCH`、`DST_NONEXISTENT_LOCAL_TIME`、`DST_AMBIGUOUS_LOCAL_TIME`、`MAX_RESULTS_TRUNCATED`。

## 8. 日历层

- `CalendarProvider` 协议：`country`、`covers(year)`、`is_holiday(date)`、`is_workday(date)`、`holiday_name(date)`、`holiday_ranges(name, year)`。
- **CN（`cn.py`）**：加载 `data/cn/<year>.json`：
  ```json
  {
    "year": 2026,
    "holidays": [
      {"name": "元旦", "start": "2026-01-01", "end": "2026-01-03"},
      ...
    ],
    "makeup_workdays": ["2026-01-04", ...]
  }
  ```
  覆盖 2024、2025、2026（以国务院办公厅公告为准，2026 年春节为 2 月 15—23 日共 9 天）。`is_holiday` 查假期展开表；`is_workday = 调休上班日 或 (非周末且非假期)`；缺失年份退化周末规则并产生 `CALENDAR_YEAR_NOT_COVERED`。农历换算与节气计算首期不引入：年度公告数据是唯一事实来源；待需要自动推算未公布年份时再扩展 `lunar.py` 与 `solar_terms.py`。
- **国际（`intl.py`）**：规则条目类型 `fixed(month, day)`、`nth_weekday(month, weekday, nth)`、`easter_offset(days)`；复活节采用匿名格里高利算法自研。数据覆盖 US、GB、JP；未支持国家在需要日历过滤时返回 400 `UNSUPPORTED_COUNTRY`。
- **过滤语义**：

| calendar_mode | 保留日期 | 空隙处理 | excluded_dates |
|---|---|---|---|
| `none` | 全部 | — | — |
| `workday_only` | `is_workday()` | 连续→RANGE，不连续→SET | 被剔除的法定假日日期 |
| `holiday_only` | `is_holiday()` | 同上 | 空 |
| `exclude_holidays` | 非 `is_holiday()` | 同上 | 被剔除的法定假日日期 |

- `calendar_applied`：`{mode, country, excluded_dates, note}`；`note` 为中文说明（如“该区间已按中国法定工作日历过滤”）。
- 过滤针对日粒度区间；非日粒度先把区间展开到覆盖日期再过滤。

## 9. API 契约

`POST /v1/temporal/parse`，请求与响应字段按原文档，补充约定：

- 请求校验失败统一 400，响应体 `{"error": {"code": "...", "message": "...", "field": "..."}}`。
- 请求字段与默认值：`timezone="Asia/Shanghai"`、`country="CN"`、`options.calendar_mode="none"`、`options.max_results=5`（1–50）、`options.granularity="auto"`、`options.week_start_day="monday"`、`options.include_past_candidates=false`、`options.min_confidence=0.5`；旧名 `options.weekend_start_day` 映射为 `week_start_day`。
- 响应：`request_id`（`req_` + 12 位十六进制）、`anchor_used`（本地时间 `YYYY-MM-DD HH:MM:SS`）、`timezone`、`results[]`、`warnings[]`。
- `results[]` 字段：`matched_text`、`type`、`start`、`end`、`granularity`、`confidence`、`source`、`calendar_applied`（可选）、`segments`（仅 `set`）。`start`/`end`/`segments` 统一为本地时间 `YYYY-MM-DD HH:MM:SS`，整日结果终点为 `23:59:59`。
- `source` 为规则包 id，如 `zh.relative_day`、`zh.period_clock`、`zh.clock_cn`、`zh.time_range`、`zh.day_time_range`、`zh.fuzzy`、`en.time_range`、`en.day_time_range`。

### 9.1 内置演示前端

- `GET /` 返回 `src/temporal/api/static/index.html`；`/static/*` 托管 `styles.css` 与 `app.js`。资源随 `temporal.api` 包数据一起打包，全部原生实现、无外部 CDN 依赖。
- 页面能力：文本输入与示例芯片（覆盖工作日、时段、模糊量、开放区间、节假日、`SET`、英文与国际日历）、锚点/时区/国家/语言以及全部 `options` 控件；结果卡片展示 `matched_text`、`type`、`start`/`end`、`granularity`、`confidence`、`source`、`calendar_applied` 与 `segments`；同时展示结构化 `warnings` 与可折叠的原始响应 JSON。
- 页面加载后自动解析默认示例，支持“当前时刻”一键填入本机时间与 IANA 时区，客户端会做基础校验并对 XHR 错误与网络异常分别提示。
- 启动命令：

```bash
PYTHONPATH=src python -m uvicorn temporal.api.app:app --host 127.0.0.1 --port 8000
# 浏览器打开 http://127.0.0.1:8000/
```

## 10. 测试矩阵

1. 标准表逐行：§10 时段、§11 相对日、§12 周、§13 月、§14 年、§15 模糊量。
2. 规则优先级：§17 五条 + 钟点优先于时段 + 昨天早上交集 + 开放区间。
3. 序列化：所有结果统一本地时间 `YYYY-MM-DD HH:MM:SS`；整日结果及 `SET`/`segments` 为 `00:00:00` → `23:59:59`，时刻范围终点取右端点，开放区间 `end=null`；覆盖 `granularity` 选项、秒级钟点与统一 `second` 粒度时间段（含 `今天八点十分30秒到下午2点30分` 与混杂筛选文本）。
4. 日历：CN 2026 国庆/春节、workday_only 跨假期产出 SET、excluded_dates、缺失年份警告、US Thanksgiving、GB Christmas、CN 下 Christmas 非假日警告、Easter 计算。
5. 时区与 DST：anchor 偏移冲突警告、America/New_York 2026-03-08 02:30 不存在、2026-11-01 01:30 歧义、Asia/Shanghai 无 DST。
6. 协议：sanitization、非法时区/国家/anchor/枚举、多表达顺序、max_results 截断、结构化 warnings。
7. API：TestClient 成功与 400 分支。
8. 英文包基础用例与中英混排。

## 11. 里程碑

1. M0：文档、脚手架、models/options/errors/timezones/numerals/score。
2. M1：中文规则全量 + composers + resolver + 序列化 + service + 标准表测试。
3. M2：CN 年度数据、国际规则引擎、日历过滤与 SET。
4. M3：英文基础包。
5. M4：FastAPI 适配与 API 测试、全量回归、README（可选）。
