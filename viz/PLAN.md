# 可视化计划：页面骨架、地图回放、时间滑块（C，第一步）

分支 `viz`，从 `main` 7c6598c 开出。本文件只管第一步：页面骨架、视图 1 的地图和时间滑块。
侧栏内容、对话面板、协议轨迹、热图、成本视图在骨架里只留位置，后续各写一节。

## 原则

- **只读运行输出，不碰模型调用逻辑。** 输入是 `runs/<run>/` 或 `results/<run>/` 里 `run_day.py` 写出的文件。
- **字段名以 A 最新代码（main 7c6598c）为准**，不以 MVP 计划第六节为准。两者不一致的地方见下文"与 MVP 计划第六节的差异"，组里确认后回头改第六节。
- **纯静态页面**：一个 HTML、一个 JS、一个 CSS，d3 v7 从 cdnjs 引入，不需要构建步骤。
  本地用 `python -m http.server`（在仓库根目录）打开 `viz/index.html`，之后可以直接放到 GitHub Pages。
- **mock 数据只用来开发。** 页面检测到 `backend == "mock"` 时，顶部显示常驻提示条"mock 数据，数字无意义"。

## 文件结构

    viz/
      PLAN.md           本文件
      index.html        页面骨架
      app.js            数据加载、状态、地图、滑块
      style.css         布局和颜色变量
      data/             导出的数据（每次运行一个 json，加上 index.json）
    export_viz.py       把一次运行的输出文件合并成 viz/data/<run>.json（仓库根目录，与 run_day.py 同级）

## 数据接口（按 A 最新代码）

### 来源文件与字段

| 文件 | 结构（实际写出的） | 第一步用到 |
|---|---|---|
| `world.json` | `{parish, stats, agents[], parcels[]}` | 全部 |
| `world.json` → `parcels[]` | `uid, place, function, top, props[], rent, rent_raw, owner, tenant, trade, x, y` | 地块点、颜色、悬停原文 |
| `world.json` → `agents[]` | `id, name, occupation, home_uid, tenure, landlord, rent, workplaces[], provenance{}, street, relations{}, identity, attested` | agent 点、实心或空心 |
| `schedules.json` | `{"A1": {"slots": [{hour, location, activity, meets[]}]}}`，多一层 `slots` | 每小时位置、会面 |
| `memories.json` | `{"A1": [[hour, text], ...]}`，按小时排好序 | 第二步侧栏 |
| `plans_raw.json` | 与 `schedules.json` 同结构，是协调之前的原始计划 | 第四步协议轨迹 |
| `shared_memory.json` | `{event{id,name,date,sources,note}, event_description{location,start_hour,end_hour,kind,description} 或 null, explicit_cache}` | 第一步在地图上标出事件（仅 shared 模式有地点和时间） |
| `dialogues.json` | `[{a, b, hour, location, lines[], mentions[], facts_in_memory[], facts_not_said[]}]`；10-01 的第一次运行没有后两个字段 | 第三步 |
| `interviews.json` | `{objects, answers, by_object}` | 第五步热图 |
| `trace.jsonl` | 每行 `{seq, t, phase, agent, kind, hour, detail{}, tokens}`，`detail` 是对象；11-05 之前的运行没有这个文件 | 第四步 |
| `metrics.json` | `{parish, factors, backend, model, population, schedule, meetings, conversations, interview_consistency, protocol, cost}` | 运行选择器、成本视图 |

trace 的 `kind` 实际取值：`started`、`event_described`、`plan_called`、`violations_before`、`repair_called`、
`violations_after`、`invitation_sent`、`meeting_committed`、`meeting_declined`、`meeting_aborted_mismatch`、
`invitation_to_agent_not_run`、`dialogue_called`、`conversation_held`、`interview_called`、`interview_answered`、`finished`。
后两种 aborted 类只在发生时出现。

### `viz/data/<run>.json`：导出脚本只做合并，不改名

字段名一律沿用来源文件的名字，导出脚本只做三件事：

1. **合并**：把上表各文件放进一个对象，键名就是来源文件名去掉扩展名
   （`world`、`schedules`、`memories`、`plans_raw`、`shared_memory`、`dialogues`、`interviews`、`trace`、`metrics`）。
   缺失的文件给空值：`trace` 给 `[]`，`plans_raw` 给 `{}`。
2. **补算三样代码里没有导出、前端又需要的东西**，放进 `derived`，并且和来源字段分开：
   - `derived.locations`：`PARISH_CHURCH` 的坐标，与 `world.build_world` 同一算法（`place` 含 "chiesa" 的地块取坐标质心，San Boldo 是 BLD-0001、0002、0010、0025）；`OUTSIDE_PARISH` 为 null。
   - `derived.parcel_use`：`{uid: 类别}`，规则见下文"颜色"。这是**显示用的分类**，不是 B 的真值映射表；B 的表定下来后，热图用 B 的。
   - `derived.register_line`：`{uid: 原文行}`，与 `world.Parcel.register_line` 同一格式，即 agent 在 prompt 里看到的那一行。
3. **标记**：`run{name, mock, has_trace}`，供提示条和运行选择器用。

另写 `viz/data/index.json`：每次运行一行（`name`、`factors`、`backend`、`model`、`agents_run`、`has_trace`、`mock`、`cost.tokens_per_agent_day`），给运行选择器用。

`verdicts` 等 B 的 `verify.py` 出来后再加，加的时候只增字段，不改已有字段。

## 页面骨架

    ┌──────────────────────────────────────────────────────────────┐
    │ 顶栏：运行选择器 │ 因子标签 knowledge/mode/dialogue │ 模型 │ mock 提示条 │
    ├───────────────────────────────────────────┬──────────────────┤
    │ 视图标签：地图 │ 对话 │ 协议 │ 热图 │ 成本       │                  │
    ├───────────────────────────────────────────┤  右侧栏（第二步）  │
    │                                           │  agent 身份       │
    │              地图（视图 1）                 │  记忆流到当前小时   │
    │                                           │  悬停地块的原文     │
    │  ┌─────────────┐                          │                  │
    │  │堂区外 A49…   │  图例                     │                  │
    │  └─────────────┘                          │                  │
    ├───────────────────────────────────────────┴──────────────────┤
    │ ▶ 播放  ◀ ▶ 单步  ────●──────────── 06 … 21  当前 10:00  速度 │
    └──────────────────────────────────────────────────────────────┘

- **全局状态**只有一个对象：`{run, hour, selectedAgent, hoveredParcel, view}`。所有视图都订阅它，改动时重画。
- **URL hash 同步**，例如 `#run=<name>&h=10&a=A7`，方便在报告和组内直接分享某个时刻。
- 宽度小于 900px 时，右侧栏移到地图下方。

## 地图（视图 1）

### 坐标与比例尺

- 坐标是 EPSG:32633 的米制值，San Boldo 的 59 个地块范围约 251 m × 100 m，没有重合点。
- 用两个 `d3.scaleLinear`，**x、y 共用同一缩放比例**以保持形状不变形；y 轴要翻转，因为北在上。四周留 5% 边距。
- 支持 `d3.zoom` 缩放平移，因为全市数据以后会大得多。第一步可以先固定视野。
- 只有点数据，没有建筑轮廓，第一步不加底图。之后如果需要，再叠运河或街道作为参考层（单独一节）。

### 地块

- 每个地块画成一个圆点。颜色按 `derived.parcel_use`：
  - `top`：CASA → 住宅，BOTTEGA → 铺子，MIXED → 混合，MAGAZZINO → 仓库，OTHER 或空 → 其他
  - `props` 含 `VUOTA` → 空置，画空心圆加虚线描边，**优先于 top**
  - San Boldo 共有 4 个空置地块，其中 3 个是房子、1 个是铺子（BLD-0027）。`stats.vacant_parcels` 只统计房子，所以显示 3，这里要按 4 画。
- 教堂：在 `derived.locations.PARISH_CHURCH` 画一个独立标记（十字或方块），不画成普通地块。
- 悬停地块：浮层显示原文行（`derived.register_line`）、此刻在这里的 agent 数，以及住在这里的 agent。
- 图例固定在地图左下角。

### agent

- 每小时的位置取自 `schedules[aid].slots` 中 `hour == 当前小时` 那一格的 `location`：
  - 地块 id → 画在地块周围
  - `PARISH_CHURCH` → 画在教堂标记周围
  - `OUTSIDE_PARISH` → 放进左下"堂区外"框里，按 id 排成网格。没有住所的 4 个人（A49–A52）就是在这里出现。
- **同一地点多个 agent**：mock 数据里同一小时同一地点最多有 24 人，例如弥撒时的教堂。做法是按 id 排序后沿螺旋线排开（相位角固定为黄金角，半径随人数开方增长），这样同一个 agent 在相邻小时位置稳定，不会乱跳。
- 实心表示 attested，空心表示合成。合成层（`--synth`）现在还没有，但样式先定好。
- 换小时的时候，点平滑移动到新位置，过渡时长约为播放间隔的 60%。
- 点击 agent：设为 `selectedAgent`，高亮它和它的会面对象，右侧栏显示身份和记忆流（第二步）。
- `world.agents` 里有、但 `schedules` 里没有的 agent（用 `--limit` 时没被跑到的人）：在地图上隐藏，图例里注明"本次运行 n / 52 人"。

### 会面

- 判定规则与 `constraints.meeting_ok` 一致：同一小时、同一地点，**双方的 `meets` 互相列出对方**。
- 双方必然在同一地点，所以连线是同一个簇里两个点之间的短线。连线样式要醒目（粗、用强调色），否则在簇里看不出来。
- 只有一方列出对方的情况（independent 模式下大部分会面都是这样）：画虚线。协调模式下这种情况应该是 0，看到虚线就说明协议有问题，这本身就有诊断价值。
- shared 模式下 `shared_memory.event_description` 有地点和起止时间，滑块处在事件时段内时，在事件地点画一圈光晕。local 模式没有统一描述，不画。

## 时间滑块

- 范围 6 到 21，步长 1 小时，与 `constraints.HOURS` 一致。刻度每小时一个，标签每 3 小时一个。
- 控件：播放/暂停、上一小时/下一小时、速度（0.5×、1×、2×，1× 为每小时 1.2 秒）。
- 键盘：空格播放/暂停，← → 单步。
- 刻度上方画一条细的密度带，标出每小时发生的会面数和对话数（对话数来自 `dialogues[].hour`），让人一眼看出一天里哪些时段有交互。
- 播放到 21 点自动停止，不循环。

## 开发数据

| 用途 | 数据 |
|---|---|
| 调内容、检查文本 | `results/` 里 10-01 的 6 次真实运行，每次 5 个 agent，没有 trace |
| 调密度、动画、性能，测协议轨迹 | 本地 mock 运行，每次 52 个 agent，带 trace：`python run_day.py --backend mock`，配置分别加 `--mode independent`、`--knowledge local` |

mock 的对话文本是占位符，数字没有意义，不能截图进报告。

## 第一步的完成标准

- [ ] `python export_viz.py --include-runs` 能把 `results/` 和 `runs/` 里的全部运行导出，字段名与来源文件一致
- [ ] 打开页面能在运行之间切换，mock 运行显示提示条
- [ ] 59 个地块按类别上色，4 个空置地块是空心圆，教堂单独标出，悬停显示原文行
- [ ] 52 人的 mock 运行能逐小时播放，24 人挤在同一地点时不重叠，堂区外的 4 人出现在侧框里
- [ ] coordinated 运行只有实线会面；independent 运行出现虚线
- [ ] URL hash 能复现某次运行的某个小时

## 需要组里确认

1. **改第六节**：MVP 计划第六节的 schema 与代码不一致，包括 `schedules` 多一层 `slots`、trace 的 `kind` 取值、`detail` 是对象、对话字段叫 `facts_in_memory`、`world.json` 里没有 `locations`。建议以代码为准改第六节，以后只增字段、不改名。
2. **教堂坐标**：现在由导出脚本补算。另一个办法是请 A 在 `world.to_json()` 里加一行导出 `locations`，这样前后端就不用各算一遍。
3. **`export_viz.py` 归属**：它是 B 第 2 天的任务。C 先写一个只合并、不改名的最小版本，B 接手后可以往里加验证结果。
