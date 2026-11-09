# 可视化计划（C）

分支 `viz`，从 `main` 7c6598c 开出。本文件按步骤记录 C 的计划、实现和验收；最新进度见下面的总览，各步细节在后文对应章节。

## 进度总览（11-09 12:00 核对，晚上更新第 4 步）

按 MVP 计划，这一周从 11-05 开始，今天是第 5 天。

| 步骤 | 视图 / 内容 | 状态 | 提交 | 说明 |
|---|---|---|---|---|
| 1 | 页面骨架、地图回放、时间滑块 | ✅ 完成 | abd2134 起 | 完成标准全部通过（9 次运行核对，见第一步完成标准） |
| 1+ | 组内反馈：全英文、悬停浮层、姓名、底图开关、缓存版本号、并列柱、记忆倒序 | ✅ 完成 | ab1d186–71a6a0d | |
| 2 | agent 侧栏与会面连线 | ⏸ 降为有余力 | 92d4864 | 11-08 决定：骨架已能回答这一步的问题。必须的两条：选中的人不被收进徽标（✅），接口定稿（进行中，见"需要组里确认"） |
| 3 | 对话面板 | ✅ 完成 | 92d4864 | 判定边框等 B 的输出带上 `fact` 字段 |
| 4 | 协议轨迹 | ✅ 完成 | 见第四步实现记录 | 用 11-09 的五次试跑和三次 mock 验证；52 人真实运行出来后再核对一遍 |
| 5 | 知识热图 | ✅ 完成 | 8dc25a1 | 已读 B 现在的 `verify.py` 输出画判定边框 |
| 6 | 成本对比 | ✅ 完成 | 见第六步实现记录 | 规模块等 A 第 5 天的其他堂区；要重新导出一次 `index.json` |
| 7 | 演示走查、更新 README、冻结 | ⬜ | | 全组 |
| — | 数据层：`export_viz.py`（合并、`city.json`、读 `validation/verdicts.jsonl`） | ✅ 完成 | 3219536、67fb1e0 | |
| — | 给 B 的判定输出接口规格 | ✅ 起草，待 B 确认 | 67fb1e0 | 见文末"判定输出接口" |
| — | `review.md` 的 15 条打磨项 | ⬜ 0/15 | | 都不影响核心功能，第 7 天前挑着做 |

**阻塞和依赖**

- A：学校服务器密钥被封，全堂区真实运行（52 人）还没有。52 人规模下的真实检查在等它；协议轨迹视图可以先用 11-09 的 5 人试跑做。
- B：判定输出按接口规格加字段（`hour`、`dialogue`、`fact`、`truth`、`no_claim`），用途真值改用 MID。在那之前页面用 B 现在的格式，已经能工作。
- 全组：MVP 计划第六节改成以代码为准；MID 映射里两种组合怎么归类；GitHub Pages 发布方式。

**接下来（按优先级）**

1. 成本视图（第 6 步）：已完成；A 跑出其他堂区后，规模块自动出图。
2. 协议轨迹（第 4 步）：已完成；52 人真实运行出来后核对一遍，看排序位置的小图有没有趋势。
3. `review.md` 里会被演示看到的几条：教堂标记被挡、运行文件加载失败没提示、切换运行丢选中、触屏看不到浮层。

---

# 第一步：页面骨架、地图回放、时间滑块

## 原则

- **只读运行输出，不碰模型调用逻辑。** 输入是 `runs/<run>/` 或 `results/<run>/` 里 `run_day.py` 写出的文件。
- **字段名以 A 最新代码（main 7c6598c）为准**，不以 MVP 计划第六节为准。两者不一致的地方见第一步末尾"需要组里确认"第 1 条，组里确认后回头改第六节。
- **不写死人数和地块数。** 所有数量都从数据里读：agent 来自 `world.agents`，本次跑了哪些人来自 `schedules` 的键，地块来自 `world.parcels`。文中出现的 59、52、4、24 都是 San Boldo 的值，只用于验收，不能写进代码。以后会跑 San Fantin（74 条）和约 200 条的堂区，开了 `--synth` 人数也会变。
- **纯静态页面**：一个 HTML、一个 CSS，脚本按视图分文件（`app.js` 负责状态、地图和时间轴，`dialogue.js`、`heatmap.js` 各管一个视图），d3 v7 从 cdnjs 引入，不需要构建步骤。本地在仓库根目录运行 `python -m http.server`，打开 `viz/index.html`。
- **mock 数据只用来开发。** 页面检测到 `run.mock` 为真时，顶部显示常驻提示条"mock 数据，数字无意义"。

## 文件结构

    viz/
      PLAN.md           本文件
      index.html        页面骨架
      app.js            数据加载、状态、地图、滑块
      style.css         布局和颜色变量
      data/             导出的数据，已 gitignore（见"发布"）
        index.json      运行列表
        <run>.json      每次运行一个
        city.json       全城登记册点位，所有运行共用
    export_viz.py       把运行输出合并成 viz/data/ 下的文件（仓库根目录，与 run_day.py 同级）

**发布**：`viz/data/` 是生成的产物，和 `runs/` 一样不进仓库，需要时运行 `python export_viz.py --include-runs` 重新生成。放到 GitHub Pages 时有两种做法，留给组里定：只把 `results/` 里真实运行的导出提交到 `viz/data/` 的一个子目录；或者在 GitHub Actions 里构建时运行 `export_viz.py`。mock 导出不发布。

## 数据接口（按 A 最新代码）

### 来源文件与字段

| 文件 | 结构（实际写出的） | 第一步用到 |
|---|---|---|
| `world.json` | `{parish, stats, agents[], parcels[]}` | 全部 |
| `world.json` → `parcels[]` | `uid, place, function, top, props[], rent, rent_raw, owner, tenant, trade, x, y` | 地块点位、颜色、悬停原文 |
| `world.json` → `agents[]` | `id, name, occupation, home_uid, tenure, landlord, rent, workplaces[], provenance{}, street, relations{}, identity, attested` | agent 点、实心或空心 |
| `schedules.json` | `{"A1": {"slots": [{hour, location, activity, meets[]}]}}`，多一层 `slots` | 每小时位置、会面 |
| `memories.json` | `{"A1": [[hour, text], ...]}`，按小时排好序 | 第二步侧栏 |
| `plans_raw.json` | 与 `schedules.json` 同结构，是协调之前的原始计划 | 第四步协议轨迹 |
| `shared_memory.json` | `{event{id,name,date,sources,note}, event_description{location,start_hour,end_hour,kind,description} 或 null, explicit_cache}` | 第一步在地图上标出事件（仅 shared 模式有地点和时间） |
| `dialogues.json` | `[{a, b, hour, location, lines[], mentions[], facts_in_memory[], facts_not_said[]}]`；10-01 的第一次运行没有后两个字段 | 第三步 |
| `interviews.json` | `{objects, answers, by_object}` | 第五步热图 |
| `trace.jsonl` | 每行 `{seq, t, phase, agent, kind, hour, detail{}, tokens}`，`detail` 是对象；11-05 之前的运行没有这个文件 | 第四步 |
| `metrics.json` | `{parish, factors, backend, model, population, schedule, meetings, conversations, interview_consistency, protocol, cost}` | 运行选择器、成本视图 |

trace 的 `kind` 在代码里的全部取值：

- 流程：`started`、`resumed`（续跑接合点）、`finished`、`crashed_on_purpose`（只在 `--crash-after` 测试时出现）
- 调用：`event_described`、`plan_called`、`repair_called`、`dialogue_called`、`interview_called`
- 协议：`violations_before`、`violations_after`、`invitation_sent`、`meeting_committed`、`meeting_declined`、`meeting_aborted_mismatch`、`invitation_to_agent_not_run`
- 结果：`conversation_held`、`conversation_failed`、`interview_answered`、`interview_failed`、`agent_skipped`（计划解析失败）

失败类和 aborted 类只在发生时出现，前端遇到不认识的 `kind` 要能忽略而不报错。

### `viz/data/<run>.json`：导出脚本只做合并，不改名

字段名一律沿用来源文件的名字，导出脚本只做三件事：

1. **合并**：把上表各文件放进一个对象，键名就是来源文件名去掉扩展名
   （`world`、`schedules`、`memories`、`plans_raw`、`shared_memory`、`dialogues`、`interviews`、`trace`、`metrics`）。
   缺失的文件给空值：`trace` 给 `[]`，`plans_raw` 给 `{}`。
2. **补算三样代码里没有导出、前端又需要的东西**，放进 `derived`，并且和来源字段分开：
   - `derived.locations`：`PARISH_CHURCH` 的坐标，与 `world.build_world` 同一算法（`place` 含 "chiesa" 的地块取坐标质心）；`OUTSIDE_PARISH` 为 null。
   - `derived.parcel_use`：`{uid: 类别}`，规则见下文"地块"。这是**显示用的分类**，不是 B 的真值映射表；B 的表定下来后，热图用 B 的。
   - `derived.register_line`：`{uid: 原文行}`，与 `world.Parcel.register_line` 同一格式，即 agent 在 prompt 里看到的那一行。
3. **标记**：`run{name, mock, has_trace}`，供提示条和运行选择器用。

`viz/data/index.json`：每次运行一行，字段为 `name`、`file`、`mock`、`has_trace`、`factors`、`backend`、`model`、`agents_run`、`tokens_per_agent_day`（平铺，不嵌套在 `cost` 里），给运行选择器用。

`viz/data/city.json`（已在 `export_viz.py` 里实现，`--tsv` 指定登记册路径）：从登记册 TSV 读全城所有记录的 `x`、`y` 和 `parish_std`，只存这三项，坐标取整到米，所有运行共用一份。

`verdicts` 等 B 的 `verify.py` 出来后再加，加的时候只增字段，不改已有字段。

## 页面骨架

    ┌──────────────────────────────────────────────────────────────┐
    │ 顶栏：运行选择器 │ 因子标签 │ 模型 │ 本次运行 n / N 人 │ mock 提示条 │
    ├───────────────────────────────────────────┬──────────────────┤
    │ 视图标签：地图 │ 对话 │ 协议 │ 热图 │ 成本       │                  │
    ├───────────────────────────────────────────┤  右侧栏（第二步）  │
    │                                           │  agent 身份       │
    │              地图（视图 1）                 │  记忆流到当前小时   │
    │                                           │  悬停地块的原文     │
    │  ┌─────────┐                ┌────────┐    │                  │
    │  │ 堂区外   │   近似位置说明  │  图例   │    │                  │
    │  └─────────┘                └────────┘    │                  │
    ├───────────────────────────────────────────┴──────────────────┤
    │ 会面与对话密度带                                                │
    │ ▶ 播放  ◀ ▶ 单步  ────●──────────── 06 … 21  当前 10:00  速度 │
    └──────────────────────────────────────────────────────────────┘

- **全局状态**只有一个对象：`{run, hour, selectedAgent, hoveredParcel, view}`。所有视图都订阅它，改动时重画。
- **URL hash 同步**，例如 `#run=<name>&h=10&a=A7`，方便在报告和组内直接分享某个时刻。
- 宽度小于 900px 时，右侧栏移到地图下方。
- 顶栏的 n 是 `schedules` 的键数，N 是 `world.agents` 的长度。

## 地图（视图 1）

### 坐标与比例尺

- 坐标是 EPSG:32633（UTM 33N）的米制值，平面坐标，不需要地图投影。San Boldo 的地块范围约 251 m × 100 m，没有重合点。
- 用两个 `d3.scaleLinear`，**x、y 共用同一缩放比例**以保持形状不变形；y 轴要翻转，因为北在上。四周留 5% 边距。
- 支持 `d3.zoom` 缩放平移。默认视野框住当前堂区。
- **位置是近似的。** 按数据集 README，这些点是专家根据抄录的位置描述人工定位的，不是测绘结果。地图右下角常驻一行说明"位置为人工定位的近似点"。

### 底图：全城登记册点位

- 读 `city.json`，把全城 32,361 条记录画成很淡的灰色小点，作为最底层。街巷和运河的空隙会自然显现，这就是数据本身的样子，不额外加工。
- 点数多，这一层用 `<canvas>` 画，上面的地块、agent、连线用 SVG 叠加。缩放时两层用同一个变换。
- 当前堂区以外的点更淡一级，让当前堂区突出。
- 不画街道折线：`place` 是抄录下来的位置描述，不是标准化的街名（San Boldo 59 个地块有 27 种写法，同一条巷子就有四五种），也没有沿街的顺序，连线会画出数据里没有的街道。`place` 原文只在悬停浮层里显示。

### 地块

- **记号是定位针**：针尖对准坐标点，针身在上方。路径自己定义一次（`<defs>` 里一个 `<path>`），用 `<use>` 复用。
- **颜色**按 `derived.parcel_use`：
  - `top`：CASA → 住宅，BOTTEGA → 铺子，MIXED → 混合，MAGAZZINO → 仓库，OTHER 或空 → 其他
  - `props` 含 `VUOTA` → 空置，画成虚线描边的空心针，**优先于 top**
  - San Boldo 有 4 个空置地块，其中 3 个是房子、1 个是铺子（BLD-0027）。`stats.vacant_parcels` 只统计房子，所以显示 3，这里要按 `props` 画。
- **针的大小没有含义**：不代表建筑大小，也不代表租金。图例写"登记册记录（点位）"，不写"建筑"。
- 教堂：在 `derived.locations.PARISH_CHURCH` 画一个独立标记，和地块的针区分开。
- 悬停地块：浮层显示原文行（`derived.register_line`，含 `place` 原文）、此刻在这里的 agent 数，以及住在这里的 agent。
- 图例在地图右上角，可以折叠（窄屏默认折叠）。展开时，地图适配视野会给图例留出位置，避免压住地块；展开或收起时重新适配。

### 记号尺寸随屏幕自适应

地图按容器宽度缩放，同样两个地块，在 1200px 宽的地图上相隔约 24 到 48px，在 360px 的手机上只隔 7 到 14px。所以记号大小既不能写死，也不能跟着地图等比缩放（那样手机上会缩到看不清、点不中）。

- 定义 **d = 地块最近邻距离的中位数换算到当前屏幕的像素数**。初次绘制、窗口大小变化、缩放结束时重新计算。
- 针的高度 = `clamp(8px, 0.6 × d, 16px)`。
- d 小于 12px 时（例如手机默认视野，San Boldo 在 360px 宽下 d ≈ 10），地块只画小圆点，放大到 d 足够时才换成针（语义缩放）。阈值原定约 10px，实测 10px 时 8px 高的针已经挤在一起，所以取 12。
- agent 圆点半径、簇收成徽标的阈值、会面连线粗细都由 d 推算，不写死。
- 文字、图例、按钮、浮层用 rem，不跟地图缩放。触屏上可点击目标不小于约 24px，小记号靠点击展开簇来选中。

### agent

- 每小时的位置取自 `schedules[aid].slots` 中 `hour == 当前小时` 那一格的 `location`：
  - 地块 id → 画在该地块针尖周围
  - `PARISH_CHURCH` → 画在教堂标记周围
  - `OUTSIDE_PARISH` → 放进左下"堂区外"框里，按 id 排成网格
- 住在堂区外的人按 `home_uid == null` 判断，不按 id 范围（San Boldo 碰巧是 A49–A52）。
- **实心表示 `attested == true`，空心表示其余。** 只看这个字段，不按 id 猜。图例写"登记册有记录 / 合成补充"。这里区分的是数据来源，不是驱动方式：现在所有 agent 都由 LLM 驱动，没有规则驱动的 NPC。合成层（`--synth`）还没有，但样式先定好。
- `world.agents` 里有、但 `schedules` 里没有的 agent（用 `--limit` 时没被跑到的人）：在地图上隐藏，顶栏显示 n / N。
- 换小时的时候，点平滑移动到新位置，过渡时长约为播放间隔的 60%。
- 点击 agent：设为 `selectedAgent`，高亮它和它的会面对象，右侧栏显示身份和记忆流（第二步）。

### 同一地点的多个 agent

- **停留期间槽位不变**：载入运行时按小时顺序遍历日程。一个 agent 在某地连续停留期间一直占同一个槽位，离开时释放；新来的人按 id 顺序取最小的空槽位。槽位沿螺旋线排开（黄金角相位，半径随槽位编号开方增长）。停留的人不会移动，空槽保留。
  - 最初的方案是"整天固定槽位"（按当天到过这里的所有人编号），实测发现：一个地块当天来过 10 个人时，此刻只有 2 个人也会排得很开并被收成徽标。现在簇的大小只取决于同时在场的人数。
- **人多收成徽标**：一个地点当前人数排开后的簇半径超过约 1.5 × d 时，收成一个带人数的圆形徽标，悬停或点击展开。阈值由 d 推算，不写死人数。San Boldo mock 里观测到同一小时同一地点最多 24 人（弥撒时的教堂），只用来测试布局，不是上限。
- 展开的簇要画在最上层，不被地块和其他簇遮挡。

### 会面

- 判定规则与 `constraints.meeting_ok` 一致：同一小时、同一地点，**双方的 `meets` 互相列出对方**。
- 双方必然在同一地点，两个点只隔几个像素，直线会被圆点盖住。所以同一地点的会面画成**向簇外弯出的弧线**（二次贝塞尔，控制点从簇中心向外推），粗、用强调色。簇收成徽标时，徽标上加一个小标记表示里面有会面。
- 只有一方列出对方的情况（independent 模式下大部分会面都是这样）：画虚线。协调模式下这种情况应该是 0，因为单方面的会面在提交阶段已经被撤销，看到虚线就说明协议有问题，这本身就有诊断价值。
- shared 模式下 `shared_memory.event_description` 有地点和起止时间，滑块处在事件时段内时，在事件地点画一圈光晕。local 模式没有统一描述，不画。

### 配色

- 地块五个类别外加空置：选一套色盲友好的配色，并保证类别在灰度下也能区分。空置另用虚线空心针区分，不只靠颜色。
- agent 用单一强调色，靠实心、空心区分来源；会面连线用同色加深。
- 全城底图用最浅的中性灰。
- 所有颜色定义为 CSS 变量，适配深色模式。

## 时间滑块

- 范围 6 到 21，步长 1 小时，与 `constraints.HOURS` 一致。刻度每小时一个，标签每 3 小时一个。
- 控件：播放/暂停、上一小时/下一小时、速度（0.5×、1×、2×，1× 为每小时 1.2 秒）。
- 键盘：空格播放/暂停，← → 单步。
- 刻度上方画一条细的密度带：每小时两根**左右并列**的柱子，左边是互认会面数，右边是对话数（来自 `dialogues[].hour`），用两种深浅的蓝色区分；当前小时不透明，其余半透明。两个数不相加，因为一次会面可能产生一段对话，相加会重复计算。悬停提示为 `meetings: N` 和 `dialogues: N`。时间轴左边有标签 "Meetings / dialogues"，宽屏放在按钮上方、分两行，窄屏放在柱子上方一行。
- 播放到 21 点自动停止，不循环。

## 开发数据

| 用途 | 数据 |
|---|---|
| 调内容、检查文本 | `results/` 里 10-01 的 6 次真实运行，每次 5 个 agent，没有 trace；11-09 的 5 次 DeepSeek 试跑，每次 5 个 agent，带 trace |
| 调密度、动画、性能，测协议轨迹 | 本地 mock 运行，每次 52 个 agent，带 trace：`python run_day.py --backend mock`，配置分别加 `--mode independent`、`--knowledge local` |
| 测不同规模 | `--limit` 跑不同人数；之后换 `--parish "San Fantin"` |

mock 的对话文本是占位符，数字没有意义，不能截图进报告。

## 第一步的完成标准（以 San Boldo 验收）

11-09 用 9 次导出的运行（6 次真实、3 次 mock）逐条核对：每次都是 59 个针、4 个空置针；6 次真实 coordinated 运行和 2 次 mock coordinated 运行的单方会面都是 0，independent mock 有 58 条；连续停留的 agent 在相邻小时槽位变化次数为 0。

- [x] `python export_viz.py --include-runs` 能把 `results/` 和 `runs/` 里的全部运行导出，字段名与来源文件一致，并生成 `city.json`
- [x] 打开页面能在运行之间切换，mock 运行显示提示条，顶栏人数 n / N 与数据一致
- [x] 全城底图显示，当前堂区突出，右下角有近似位置说明
- [x] 59 个地块画成定位针并按类别上色，4 个空置地块是虚线空心针，教堂单独标出，悬停显示原文行
- [x] 1200px 宽和 360px 宽下都不重叠：宽屏显示针，窄屏显示圆点，放大后换成针
- [x] 52 人的 mock 运行能逐小时播放；人多的地点收成徽标，展开后不重叠；同一 agent 在相邻小时位置稳定
- [x] 堂区外的人出现在侧框里，判断依据是数据字段而不是 id
- [x] coordinated 运行只有实线会面；independent 运行出现虚线
- [x] URL hash 能复现某次运行的某个小时
- [x] 不改代码换一个 `--limit 5` 的运行，页面照常工作

## 需要组里确认

状态更新于 11-09。

1. **改第六节**（未决）：MVP 计划第六节的 schema 与代码不一致，包括 `schedules` 多一层 `slots`、trace 的 `kind` 取值、`detail` 是对象、对话字段叫 `facts_in_memory`、`world.json` 里没有 `locations`。建议以代码为准改第六节，以后只增字段、不改名。
2. **教堂坐标**（不阻塞）：现在由导出脚本补算。另一个办法是请 A 在 `world.to_json()` 里加一行导出 `locations`，这样前后端就不用各算一遍。
3. **`export_viz.py` 归属**（已定）：由 C 维护。它已经会读 B 的 `validation/verdicts.jsonl`，B 不用改它，只需按"判定输出接口"写自己的输出。
4. **GitHub Pages 发布方式**（未决）：提交真实运行的导出，还是在 Actions 里构建时生成，见"文件结构"下的"发布"。
5. **判定输出接口**（待 B 确认）：见文末。
6. **用途真值的 MID 映射**（待全组定）：`BOTTEGA,MAGAZZINO`、`BOTTEGA,CASA,MAGAZZINO` 两种组合怎么归类，OSPIZIO 等其他标签逐个确认。
7. **B 的核验结果是否入库**（未决）：`validation/` 已加入 `.gitignore`。建议平时忽略，B 认可的那一版复制到固定位置（如 `results/validation/`）再提交，报告引用那一份。

## 之后再说

- 建筑轮廓：`id_napo` 可以链接到 1808 年拿破仑地籍的多边形，但 San Boldo 只有 19/59 条记录匹配。
- 街道分组：需要先人工整理"位置描述 → 标准街名"的对照表。
- 在线底图（如 OpenStreetMap）：需要先把 UTM 坐标转成经纬度（`pyproj`）。

## 实现记录（第一步骨架，11-08）

- 已实现：`viz/index.html`、`viz/style.css`、`viz/app.js`，`export_viz.py` 生成 `city.json`。
- 查看：仓库根目录运行 `python export_viz.py --include-runs`，再运行 `python -m http.server`，打开 `http://localhost:8000/viz/`。
- 已用无头 Chrome 检查 1280、900、360 三种宽度，以及 5 人真实运行和 52 人 mock 运行：无控制台错误；没有地块被浮层遮住；窄屏无横向溢出、显示圆点；停留的 agent 跨小时位置不变；URL hash 能还原运行、小时和选中的 agent；切换运行后人数随数据变化。
- 调试：页面把状态对象挂在 `window.__viz` 上，可以在浏览器控制台查看。
- 还没做：侧栏以外的四个视图（只有占位）；教堂所在的展开簇会挡住教堂标记；协调模式 mock 数据里的会面很少，弧线主要在真实运行里验证过。

### 修改（11-08 晚，按组内反馈）

- 页面全部改为英文，代码里除注释外不含中文。
- 悬停浮层的登记册原文和图例里的会面线样本都用了 `.line` 类名，浮层被压成 16×2 像素；图例样本改名为 `.swatch-line`，浮层改为 `.register-line`，并放到图例上层。
- 侧栏标题加上 agent 姓名，格式为 `A4 · <name> · tenant · <occupation>`；地图圆点的悬停提示也带姓名。
- 底图点调小调淡，加了 "Base map" 开关可以关掉。
- 地块的高亮只在鼠标停在针上时显示；侧栏仍保留最后悬停的地块。
- `index.html` 引用 `style.css` 和 `app.js` 时带版本号（`?v=日期.序号`）。`python -m http.server` 不会让浏览器失效缓存，曾出现新 HTML 配旧 JS 的情况。**每次改 `app.js` 或 `style.css` 都要同时把两个版本号加一。**

## 历史底图选项（11-08 调研，待组里决定）

现在的底图是 1740 年登记册全城 32,361 条记录的点位。登记册只有点，没有街道、运河和建筑轮廓，所以底图只能是一片灰点，看不出城市结构。要换成真正的地图，有两个可靠来源：

| | Ughi 1729 年平面图 | 1808 年拿破仑地籍矢量地块 |
|---|---|---|
| 内容 | Lodovico Ughi《Iconografica rappresentatione della inclita città di Venezia》，8 张图纸拼成，128 × 177 cm | 2 万多个地块的矢量轮廓，与 Sommarioni 所有权记录相连 |
| 与 1740 年的时间差 | 早 11 年 | 晚 68 年 |
| 格式 | 扫描图片，没有坐标 | GeoJSON，已配准到 WGS84 经纬度 |
| 获取 | 美国国会图书馆数字化，声明不知道有任何版权限制，提供 IIIF 接口取高分辨率图像 | Zenodo（DOI 10.5281/zenodo.16761169），CC BY 4.0，EPFL Time Machine 2025 年发布 |
| 和现有数据的关系 | 无 | 同一团队出品；1740 登记册的 `id_napo` 字段就链接到这份数据 |
| 接入工作量 | 大：要自己做地理配准，在图上和现代地图上找 20 到 30 个控制点（教堂、桥、广场），用 QGIS Georeferencer 变形，再导出成图片或瓦片。手绘图局部有误差，配准后和登记册的点不会完全对齐。没找到别人公开的配准版本 | 小，约半天：用 `pyproj` 把经纬度转成 UTM 33N（EPSG:32633），导出成轮廓文件，画成淡灰色地块，运河和街道作为轮廓之间的空白自然显现 |
| 风险 | 配准精度 | 年代不符：1740 到 1808 年间街巷运河格局变化不大，但不是没变 |

**建议**：

1. 这周用 **1808 年矢量地块** 做底图，取代现有的灰点，或者两者叠加，用 "Base map" 开关切换。
2. 图例和地图角落必须写明 "Parcel outlines: 1808 Napoleonic cadastre (CC BY 4.0)"，不能让人以为是 1740 年的城市。CC BY 4.0 要求署名，页面上要标出数据来源。
3. Ughi 1729 年的图放进"之后再说"。如果组里有人有时间做配准，可以作为可切换的历史图层，视觉效果最好，时间也最接近。

**接入 1808 数据前要先确认**：数据实际的几何类型（论文只说是矢量化的地块几何，没有明说是多边形）、是否覆盖全城六个区、文件大小（决定前端是一次加载还是按视野裁剪）。

**来源**：

- Ughi 1729：<https://www.loc.gov/item/2006629148/>
- 1808 数据集论文：The 1808 Napoleonic Land Registers of Venice: Spatial and Textual Dataset, Journal of Open Humanities Data 11 (2025), doi:10.5334/johd.371
- 1808 专题地图：<https://epfl-timemachine.github.io/napoleonic-cadaster-maps>

---

# 第二步：agent 侧栏与会面连线（C，第 2 天）

> **11-08 决定：本步降为"有余力再做"。** 第一步的骨架已经有身份、姓名、记忆流和两种会面线，能回答这一步原本要回答的问题；时间优先给对话面板和热图。只保留两条必须：
> 1. 被选中的 agent 不会被收进徽标（✅ 已做，92d4864，第三步跳回地图依赖它）；
> 2. 第 2 天的接口定稿（进行中，见第一步"需要组里确认"）。
>
> 下文其余内容保留作为备选清单。连线点击打开对话已经在第三步做了。

第一步已经有了侧栏雏形（身份、记忆流、悬停地块）和地图上的会面弧线。第二步不是从零写，而是把这两块做成**能回答研究问题的工具**：选中一个人，能看清他一天去了哪、和谁见了面、见面是不是双方都认、说了什么进了记忆。第 2 天结束还有一个里程碑"接口定稿"，所以本步同时要把"需要组里确认"四条关掉。

## 先修第一步留下的问题（半天内）

不影响核心功能的小问题（教堂标记被挡、光晕时长、触屏浮层等）放在 `viz/review.md`，这里只列影响第二步的。

1. **选中的人看不见。** 选中的 agent 如果在收成徽标的簇里（或者从 URL hash 恢复选中），地图上找不到他。改为：`render()` 里若某簇包含 `S.selected`，强制按展开处理（不写进 `S.expanded`，取消选中后自动收回）。
2. **会面对象的高亮只认互认会面。** `partners` 现在只从 `mutual` 取；单方会面的另一方也要高亮，但用另一种样式（见下文"会面连线"）。
3. **单方会面里混着两种情况，现在分不出来**：对方跑了但不在同一地点 / 没列回来（协议问题），和对方根本没被跑（`--limit`，independent 模式下会出现；coordinated 模式在提交阶段已撤销，trace 记 `invitation_to_agent_not_run`）。`prepare()` 里把 `unilateral` 拆成 `oneSided` 和 `notRun` 两类，后者不画线，只在侧栏列出。

## 侧栏

从上到下四块，选中 agent 时第 2、3 块出现。

### 1. 身份卡（已有，补全）

- 标题行保持 `A4 · name · tenure · occupation`。
- 加上世界数据里已有、prompt 里也用到的字段：家（`home_uid`，点击在地图上闪一下该地块）、街（`street`）、房东和租金（`landlord`、`rent`）、工作地点（`workplaces`）。
- **关系**：`relations` 是 `{类型: [id...]}`（San Boldo 有 `neighbours`、`tenants` 等）。按类型分行，每个 id 做成可点击的小标签，点击即切换选中。不在本次运行里的人标签置灰，悬停提示"not run"。
- `provenance` 折叠在"Where this comes from"里，逐字段显示 `attested:BLD-xxxx` 或合成来源。这是 DH 课程里最该交代的东西。
- `identity` 原文较长，默认显示前三行，可展开。

### 2. 一天的日程条（新增）

一条 16 格的横条，6 到 21 点，每格一小时：

- 格子颜色 = 所在地点的类别（住宅、铺子……沿用地图配色；教堂、堂区外各一色）。
- 格子上方的小点 = 这一小时有会面：实心为互认，空心为单方。格子下方的短横 = 这一小时有对话。
- 当前小时加框；**点击格子跳到那个小时**（等同拖滑块）。
- 悬停显示 `10:00 · BLD-0004 · activity 原文 · meets: A5`。
- 下面一行文字小结：`Home 9 h · church 2 h · outside 0 h · 3 mutual meetings · 1 one-sided · 2 dialogues`。所有数都从 `slotAt` 和 `meetings` 算，不写死。

这一条让人一眼看出"这个人是不是一整天待在家里"（例如 151757 运行里 A1 前四个小时都在 BLD-0001；其他几次运行 A1 七八点就去了教堂），比翻记忆流快。

### 3. 记忆流（已有，改造）

`memories.json` 里实际只有两种条目，按前缀区分即可：

- `at <loc>: <activity>` → 日程条目，灰色小字，地点做成可点击。
- `talked with <id> at <loc>: ...` → 对话条目，强调样式，对方 id 可点击；正文默认折叠成一行，展开看全文。第三步对话面板做好后，这里加"Open dialogue"跳过去。
- 其他前缀原样显示，不报错（以后 A 可能加新类型）。
- 当前小时的条目高亮；滑块往后拖时新条目出现在顶部，加一个短暂的淡入，让播放时能看出"记忆在增长"。
- 顶部加一个过滤开关：All / Conversations only。

### 4. 本小时的会面（新增，选中 agent 时显示在记忆流上方）

列出当前小时与选中者有关的每一条：

- `Mutual · A5 · at BLD-0004`（有对话的加 `· dialogue, 6 lines`，行数来自 `dialogues[].lines.length`）
- `One-sided · A4 listed A7, A7 was at BLD-0012`（地点来自 `slotAt`，让"为什么没见成"直接可读）
- `Not run · A4 listed A31 (not in this run)`

trace 里的拒绝原因（`meeting_declined.was_at`、`meeting_aborted_mismatch`）留到第四步协议轨迹，本步只用 `schedules` 推得出的信息，这样没有 trace 的 10-01 运行也能用。

### 没选中时

侧栏显示本小时的全局小结：在场人数分布（各类地点多少人、堂区外多少人）、本小时互认会面列表（每行可点击选中一方）。这样播放时侧栏也有内容，不是一句 "Click a dot"。

## 会面连线

第一步已经画了互认（实线弧）和单方（虚线）。第二步补交互和语义：

- **可点击。** 弧线加一条透明的粗描边作为点击区（触屏至少约 24px）。点击：选中较小 id 的一方，侧栏"本小时的会面"滚到这一条并高亮。第三步之后改为直接打开那段对话。
- **悬停**：弧线加粗，浮层显示 `A4 ↔ A5 · BLD-0004 · 16:00 · dialogue: 6 lines` 或 `no dialogue`。
- **有对话 / 没对话分开画**：互认会面里，有对应 `dialogues` 记录的用实线，没有的用实线加中间一个空心点。图例补一行。没有对话有三种原因，要分开说明：`--dialogue off`；对话失败；**这对人当天早些时候已经聊过**（代码规定一对人一天只在第一次见面时对话，最常见，例如 152619 运行里 A4 ↔ A5 在 09:00 聊过，20:00 再见就没有对话）。第三种不能标成缺对话。
- **选中时的显示**：选中者的所有连线不透明，其他连线淡化到约 20%；单方连线里"选中者列了对方"和"对方列了选中者"用箭头方向区分（短箭头画在弧线末端）。
- **跨地点的单方会面**（A 在 BLD-0004 列了 B，B 在 BLD-0012）：现在画成两点之间的直线虚线，保留，这正是协议失败的样子；但默认只在选中其中一方时显示，否则 independent 运行里满屏虚线。图例下加开关 "Show all one-sided"。
- **堂区外的会面**：双方都在 `OUTSIDE_PARISH` 时地图上没位置。在"堂区外"框里两个点之间画短线，或在框标题旁加计数 `(1 meeting)`，侧栏照常列出。
- **徽标**：已有的"簇里有会面"小红点保留；悬停徽标时浮层列出簇内的会面对。

## 关系图层（可选，有余力再做）

地图右下加开关 "Social ties"：选中 agent 时，从他到 `relations` 里每个人的**家**画淡色细线（不随小时变）。和会面线叠在一起看，能直接回答"他今天见的是不是邻居和房东"。这是第 6 天"预测对照表"里关于社交结构的那几条最直观的图。只在选中时画，不选中不画，避免满屏线。

## 数据与代码改动

- `prepare()` 新增：`meetings[h].oneSided`、`meetings[h].notRun`（替代现在的 `unilateral`）；`dialogueBy`：`"a|b|h" → dialogue`；`daySummary(aid)`。
- 不需要改 `export_viz.py`，也不需要新文件：本步用到的字段全在 `world`、`schedules`、`memories`、`dialogues` 里。
- 侧栏代码从 `renderSide()` 拆成 `renderIdentity`、`renderDayStrip`、`renderHourMeetings`、`renderMemory`、`renderHourSummary`，`app.js` 超过约 800 行时把侧栏移到 `side.js`（仍不需要构建步骤）。
- 改完 `app.js` / `style.css` 记得两个版本号同时加一。

## 第 2 天的接口定稿（里程碑）

第一步"需要组里确认"四条，今天要有结论，否则第 3 天 A 的全堂区首跑出来，C 接不上：

1. **第六节改成以代码为准**：把本文件"数据接口"表发给组里，确认后改 MVP 计划第六节，约定以后只增字段、不改名。
2. **教堂坐标**：建议请 A 在 `world.to_json()` 里加 `locations`，`export_viz.py` 读到就用、读不到再自己算（两种都兼容，不阻塞）。
3. **`export_viz.py` 交给 B**：判定输出的格式见文末"判定输出接口（C 与 B）"，这里不再重复。
4. **发布方式**：提议只提交 `results/` 里真实运行的导出，最省事；Actions 构建等到确定要公开再说。

## 完成标准（San Boldo 验收）

- [x] 从 URL hash 恢复一个在教堂簇里的 agent：簇自动展开，该点可见且高亮（92d4864，mock 运行 A11 核对）
- [ ] 侧栏身份卡显示家、街、房东、工作地点、关系；点击关系标签能切换选中，未运行的人置灰
- [ ] 日程条 16 格，颜色与地图一致；点击格子跳到对应小时；小结里的数字与手算一致（用 10-01 运行里的 A1 和 A4 核对）
- [ ] 记忆流区分日程条目和对话条目，对话条目可展开，对方 id 可点击
- [ ] "本小时的会面"列出互认、单方（带对方所在地点）、未运行三类；没有 trace 的运行也正常
- [ ] 会面弧线可点击、可悬停（✅ 已做：点击打开对话，悬停显示有无对话），有对话和没对话样式不同；选中时其他连线淡化
- [ ] coordinated 真实运行只有实线（用 152619 运行逐条核对：5 次互认会面、4 段对话，其中 20:00 A4 ↔ A5 是会面而没有对话的例子）；independent mock 运行默认不满屏虚线，选中一方后才显示他的单方连线
- [ ] 360px 宽下侧栏在地图下方，日程条不横向溢出
- [ ] 换一个 `--limit 5` 的运行不改代码照常工作

---

# 第三步：对话面板（C，第 3 天；用 10-01 的真实运行即可，不依赖全堂区运行）

视图标签 "Dialogues"。它要回答项目的核心问题：**agent 在对话里说了什么事实，这些事实有没有根据，进了谁的记忆，后来又传到哪里。** 第 3 天先把对话和事实摆清楚；第 5 天叠上 B 的判定，见文末"和 B 的接口"。

## 原则

- **C 不判定真假。** 面板把"说了什么"和"登记册原文 / 共同描述"并排放（"说了什么"指对话原文，"登记册"指登记册记录行），判定留给 B 的 `verify.py`。第 3 天页面上不出现"对 / 错"字样，只出现"登记册怎么写"。
- **字段沿用 `dialogues.json`**，不需要改 `export_viz.py`。
- **旧运行照常显示。** 10-01 的第一次运行没有 `facts_in_memory` 和 `facts_not_said`；`--dialogue off` 的运行对话为空。都要有清楚的空状态，不报错。
- 界面文字全部英文。

## 数据实际长什么样（10-01 真实运行）

`dialogues.json` 每条：`{a, b, hour, location, lines[{speaker, text}], mentions[{about, field, value}], facts_in_memory[], facts_not_said[]}`。

几个会影响设计的事实：

1. **`mentions` 是模型自己列的，没有对应到哪一行**，`value` 也是原话（如 `"house in two soleri"`、`"sopra il Ponte vicin alla Chiesa"`）。
2. **`facts_in_memory` 和 `facts_not_said` 是 A 处理过的**：取值已规范化，字符串格式为 `"<about> <field>=<value>"`，例如 `"EV1 start_hour=8"`。其中 `facts_not_said` 是模型列了、但对话原文里找不到的。另外还有一类会被悄悄丢掉：对象或字段不合法，或者值规范化后是 `unknown`。这类在文件里没有逐条记录，只能用 `mentions` 总数减去另外两类算出个数。
3. **只有前 8 行进记忆。** `run_day.py` 用 `lines[:8]` 拼记忆和做事实匹配。prompt 要求 4 到 8 行，模型偶尔会超出，超出的行既不进记忆也不算事实。
4. **同一字段可以有多个值，而且不一定是矛盾。** 有一次 local 运行里，A1 和 A2 一段对话说了三个开始时间（8、15、16 点）。这可能是同一事件说法不一，也可能是弥撒、游行等不同活动。所以只能标"多个值"，不能标"矛盾"。
5. **对话文本里直接写对象 id**：prompt 要求按 id 说地块（`BLD-0002`）和事件（`EV1`），所以前端可以在原文里精确找出 id。数值和描述（开始时间、用途）只能近似匹配。

## 布局

三栏，左是对话列表，中是**对话原文**（agent 说的话），右是**事实**。右栏下方的"对象卡"显示**登记册记录行**（1740 年登记册里这个地块的那一行），不是对话原文。图里只用英文标签，避免中文双宽字符让各栏错位：

    +---------------------+-------------------------------+-----------------------+
    | DIALOGUES           | TRANSCRIPT                    | FACTS                 |
    | filter: hour/agent/ | 08:00 . PARISH_CHURCH         | Stored in memory (3)  |
    |         place       |                               |   EV1 start_hour=8    |
    |---------------------| A1 Giovanni ... . pievano     |   EV1 start_hour=16   |
    | 08 A1<>A2 church 6 3| [BLD-0002] is above the ...   |   EV1 start_hour=15   |
    | 09 A4<>A5 B-0004 8 2|                               | Listed, not said (0)  |
    | ...                 |      A2 ... . tenant          | Other (n)             |
    |                     |      [BLD-0002] is a house ...|-----------------------|
    |                     |                               | OBJECT  BLD-0002      |
    |                     | (from line 9: greyed out)     | register record line  |
    |                     |                               | fields said: use, loc |
    |                     |                               | [Follow this fact]    |
    +---------------------+-------------------------------+-----------------------+

    [BLD-0002] = id tag in the transcript; hover shows its register record line.

宽度小于 900px 时三栏变成上下排列：列表收成一个下拉框，原文在中间，事实在下面。

### 对话列表（左）

- 每行显示：小时、`a ↔ b`（悬停出姓名）、地点、行数、进记忆的事实数。`facts_not_said` 非空时加一个小标记。
- 按小时排序；同一小时内按 `a` 的 id 排序。
- 过滤：
  - 小时：默认"跟随时间滑块"，也可以选 All。
  - agent：默认跟随全局 `selectedAgent`，选中一个人就只列他参加的对话。
  - 地点。
  - 只看有 `facts_not_said` 的。
- 和全局状态同步：点一行就把滑块设到那个小时、选中 `a`；在地图视图点会面弧线（第二步）会切到这里并打开对应对话。
- 对话的键是 `a|b|hour`。`run_day.py` 规定一对人一天只聊一次，同一小时也不会重复。

### 对话原文（中）

- 聊天气泡式，`a` 在左、`b` 在右。气泡上方写 `id · 姓名 · occupation`，第一次出现时写全，之后只写 id。
- **原文里的对象 id 变成标签**：`BLD-xxxx`、`PARISH_CHURCH`、事件 id。
  - 悬停 `BLD-xxxx` 显示它的登记册记录行（`derived.register_line`），这是全页最重要的交互：直接对照"agent 说它是什么"和"登记册写的是什么"。
  - 悬停事件 id：shared 模式显示共同描述；local 模式显示 "No common description: each agent imagines the event"。
  - 点击地块标签：右栏切到这个对象（见下）。
- 第 9 行起灰掉，并加一行说明 "Lines after the 8th are not stored in memory"。
- 只做 id 的精确匹配，不对数值、描述做模糊高亮，避免把近似匹配画得像事实判定。

### 事实（右）

上半部分是这段对话的事实，分三组：

- **Stored in memory**：`facts_in_memory`，按对象分组。同一对象同一字段有多个值时，在组旁标 "several values"，悬停解释"可能是不同活动，也可能是说法不一"。
- **Listed but not said**：`facts_not_said`，模型列了但原文里没有，没进记忆。
- **Other**：`mentions` 总数减去上面两组，只显示个数，原始 `mentions` 折叠在 "Raw list from the model" 里。

旧运行没有前两个字段时，只显示原始 `mentions`，标 "Not checked (run before the fact filter)"。

下半部分是**当前对象卡**，点击原文里的标签或上半部分的事实时出现：

- 地块：登记册记录行、显示用类别、这段对话里提到了它的哪些字段。
- 事件：shared 模式显示共同描述的地点、时间、类型。
- **"Follow this fact"**：列出同一个 `对象 字段=值` 后来在哪里出现，全部从现有文件里查：
  - 之后哪些对话的 `facts_in_memory` 里也有它（小时、谁和谁）；
  - 访谈里谁的回答等于这个值（`interviews.answers[aid][obj][field]`）。

  这是"事实怎么在人群里传开"最直接的证据。尤其适合追一个登记册里没有的值，看它传了多远。

  多选字段（事件 `kind`）对话里逐项记录，访谈里合并成 `mass+procession`，所以按选项集合包含比较，不按字符串相等（与 `constraints.choices()` 一致）。已实现。

## 状态与 URL

- 全局状态加 `dialogue`（对话键）和 `focus`（当前对象 id）。
- URL hash 加 `v=dialogue&d=A1|A2|8`，可以直接分享到某一段对话。
- 时间滑块在这个视图里照常工作：拖动时列表跟着小时过滤，原文不变，除非当前对话不在该小时。

## 代码

- 新文件 `viz/dialogue.js`，挂在同一个全局状态上，不需要构建步骤。`app.js` 只负责切换视图和同步状态。
- `prepare()` 新增：
  - `dialogueBy`：对话键到对话的映射；
  - `factIndex`：`"obj field=val"` 到出现过的 `[{dialogue key, hour}]`，供 "Follow this fact" 使用；
  - `facts[key]`：把字符串拆成 `{about, field, value}` 后的结构。

  拆分规则：以第一个空格为界，之后以第一个 `=` 为界。值本身可能含 `+`（多选的活动），原样保留。
- 不在前端重写 `normalise_answer` 和 `mention_supported`，规范化只认 A 写出的结果。

## 和 A 的接口（建议，可选）

- `mentions` 加一个 `line`（第几行说的），模型自己填，不保证准，但能让原文和事实对上。没有这个字段时前端照常工作。
- 把 "Other" 那组逐条写出来：`facts_dropped: [{about, field, value, reason}]`，`reason` 取 `invalid_object`、`invalid_field`、`unknown`。现在只能算个数。

## 和 B 的接口（第 5 天叠判定边框用）

格式见文末"判定输出接口（C 与 B）"。之前写在这里的按对话嵌套的格式作废：它覆盖不到访谈和日程，而热图需要访谈的判定。

## 开发数据

| 用途 | 运行 |
|---|---|
| 多个值、事件时间不一 | `local-nocache_coordinated_dlg-on_…154850`（A1 ↔ A2，08:00） |
| 旧格式（没有事实字段） | `local-nocache_coordinated_dlg-on_…152619`，以及两次 shared 运行 |
| 空状态 | `local-nocache_coordinated_dlg-off_…153152` |
| 对话最多（8 段），shared 模式 | `shared-implicit_coordinated_dlg-on_…150905` |
| 事实传播、列了但没说 | `…153956`（`facts_not_said` 共 2 条；`EV1 location=PARISH_CHURCH` 出现在 3 段对话里） |
| 数量和排版压力 | 本地 mock，52 人（文本是占位，只看布局） |

## 完成标准

- [x] 六次真实运行都能打开 Dialogues 视图：有对话的列表正确，`dlg-off` 运行显示空状态，旧格式运行显示 "Not checked"
- [x] 点列表一行：滑块跳到该小时，地图视图里选中对应 agent；从地图点会面弧线能打开对应对话
- [x] 原文里所有 `BLD-xxxx`、`PARISH_CHURCH`、事件 id 都变成标签，悬停显示登记册记录行或共同描述
- [x] A1 ↔ A2 那段（154850 运行，08:00）的事实栏里，`EV1 start_hour` 显示三个值并标 "several values"
- [ ] 第 9 行起灰掉并有说明（真实运行里最多正好 8 行，用 mock 或手改的样例验证）——代码已写，还没有超过 8 行的数据可验证
- [x] "Follow this fact" 能列出后续对话和访谈里的同一个值：154850 运行里 `EV1 start_hour=8` 从 08:00 A1 ↔ A2 传到 19:00 A2 ↔ A5，手工核对
- [x] URL hash 能还原到某一段对话
- [x] 360px 宽下三栏变为上下排列，无横向溢出
- [ ] 用 B 格式的手写 `verdicts` 样例，事实和气泡上能出现判定边框——未做：等 B 的输出带上 `fact` 字段（见"判定输出接口"），热图已先用访谈判定做了边框


## 第三步实现记录（11-09）

- 新文件 `viz/dialogue.js`，在 `app.js` 之前加载；`app.js` 通过 `DialogueView.init` 把状态和几个函数传给它。界面文字全英文。
- **左栏**：对话列表，可按 agent、地点筛选，可以只看当前小时，或只看有"列了但没说"的对话。当前小时的行左侧有灰条，打开的那段是蓝条。点一行，时间滑块跳到那个小时，并在地图上选中第一个说话人。
- **中栏**：对话原文。`BLD-xxxx`、`PARISH_CHURCH`、`OUTSIDE_PARISH`、事件 id 变成可点击的标签，悬停显示登记册原文行或事件描述。第 9 行起灰掉并加说明。
- **右栏**：事实分三组（存进记忆 / 列了但没说 / 被过滤掉的个数），同一字段有多个值时标 "several values"。旧运行显示 "Not checked" 和模型的原始列表。下方是对象卡，点击事实后出现 "Follow this fact"：列出存有这条事实的所有对话（标明更早或更晚）、听到过它的人，以及访谈中每个人对这个字段的回答；多选字段按选项集合包含来比较。
- **和地图的联动**：互认会面的弧线可以点击，打开这对人的对话。如果点的不是他们第一次见面的那个小时，页头会说明"一对人一天只在第一次见面时对话"。侧栏记忆流里的对话条目有 "Open dialogue" 链接。
- **第二步里保留为必须的一条**：被选中的 agent 不会被收进徽标，从 URL 或对话面板跳回地图时一定看得到。
- **URL**：hash 增加 `v=dialogue` 和 `d=A1|A2|8`；页面现在会响应 hash 变化，把分享的链接粘贴进已经打开的标签页也能跳过去。
- 已用 6 次真实运行检查：dlg-off 运行显示空状态；3 次旧格式运行显示 "Not checked"；154850 的 A1 ↔ A2（08:00）有三个开始时间并标出 "several values"；`EV1 start_hour=8` 能追到 19:00 A2 ↔ A5，访谈里没有人给出 8；153956 的两条"列了但没说"正确显示。1280、900、360 三种宽度无横向溢出，页面无中文、无控制台错误。
- 顺带修复：手机宽度下英文标签栏比屏幕宽，现在可以横向滚动。
- 还没做：B 的判定边框（第 5 天，等接口定稿）；mock 运行的对话文本是占位，只用来测布局。


---

# 判定输出接口（C 与 B，11-09 起草，待 B 确认）

这一节取代前文两处不一致的判定格式。原则：**沿用 B 的 `verify.py` 现有输出，只加字段，不改名**，让 B 的改动最小。

## 文件与读取

- B 的 `verify.py` 照旧写 `validation/verdicts.jsonl`，每行一条判定。
- C 的 `export_viz.py` 读这个文件，按 `run` 字段筛出属于本次运行的行，原样放进 `viz/data/<run>.json` 顶层的 `verdicts` 数组。没有这个文件时 `verdicts` 为空数组，页面照常工作。（已实现）

## 每行的字段

| 字段 | 现在有 | 说明 |
|---|---|---|
| `run` | 有 | 运行目录名，用来筛选 |
| `source` | 有 | `interview`、`dialogue_fact`、`dialogue_mention`、`schedule_location`，见下 |
| `agent` | 有 | 访谈和日程：agent id。对话：`"A1\|A2"` |
| `object`、`field`、`value` | 有 | 被判定的对象、字段、取值 |
| `verdict` | 有 | `supported`、`contradicted`、`unverifiable`，**新增 `no_claim`**（回答 unknown，没有做出断言） |
| `evidence`、`reason` | 有 | 真值和理由，页面悬停时显示 |
| `hour` | 仅日程有 | **对话也要填**：对话发生的小时。访谈填 `null` |
| `dialogue` | 无 | **新增**，对话的键 `"A1\|A2\|8"`，和页面 URL 里的 `d=` 一致。其他来源填 `null` |
| `fact` | 无 | **新增**，对话：和 `facts_in_memory` 相同的字符串，例如 `"BLD-0002 use=house"`，页面靠它把判定挂到事实上 |
| `truth` | 无 | **新增**，真值来源：`register`（登记册）或 `shared_description`（shared 模式的统一事件描述），无真值时 `null` |

## 对话判定的来源

- 有 `facts_in_memory` 的运行：判定这些事实，`source` 写 `dialogue_fact`。它们已经规范化，而且确实在原文里说过。
- `facts_not_said` 不判定真假，只计数，不进支持率。
- 没有这两个字段的旧运行：退回判定原始 `mentions`，`source` 写 `dialogue_mention`，页面会标注"未经事实筛选"。

## 事件的真值

- shared 模式：`shared_memory.json` 的 `event_description` 是模拟世界里的真值，对照它判定，`truth` 写 `shared_description`。
- local 模式：没有统一描述，判 `unverifiable`，`reason` 写 `no_common_description`。
- 页面上两种真值用不同图例，避免把"和统一描述一致"说成"和史料一致"。

## 用途真值：按 `PP_Function_MID` 的单个标签映射，再按规则合并（草案，待全组确认）

`MID` 是逗号分隔的多个标签。全城有 210 种组合，San Fantin 一个堂区就有 11 种，所以不按组合列表，而是：

1. 每个标签先归入一类：

| 标签 | 归入 | 依据 |
|---|---|---|
| CASA、CASETTA、PALAZZO、APPARTAMENTO、CAMERA | 住 | 都是住处 |
| BOTTEGA | 铺 | |
| MAGAZZINO | 仓 | |
| SCUOLA | 校 | `constraints.USE_HELP`：school = scuola or place of devotion |
| ORTO、MEZZANINA、LOCO | 附属，不单独决定用途 | 菜园、夹层、"地方" |
| OSPIZIO 等其他 | 其他 | 待逐个确认 |

2. 合并：有住又有铺 → `house_and_bottega`；只有住 → `house`；只有铺 → `bottega`；只有仓 → `warehouse`；有校 → `school`；只剩附属或其他 → `other`；MID 为空 → 无真值。住和仓、铺和仓同时出现的情况（如 `BOTTEGA,MAGAZZINO`、`BOTTEGA,CASA,MAGAZZINO`）规则没覆盖，需要全组定一下。

San Boldo 里和现在 `verify.py`（TOP 加原文）结论不同的只有 BLD-0023（`LOCO,SCUOLA`，原文"serve per scuola di devozione"）：现在判为 `other`，按此表应为 `school`。

## 页面怎么用

- **热图**：每格按 `agent` + `object` + `field` 找访谈判定，加边框。`supported`、`contradicted`、`unverifiable` 用不同线型（不只靠颜色），`no_claim` 不加边框；`truth` 为 `shared_description` 的用另一种标记。
- **对话面板**：按 `dialogue` + `fact` 找判定，加在右栏对应的事实上。没有 `fact` 的旧行只在原始列表里显示。
- 统计数字由 B 的 `metrics.json` 负责，页面不重新计算支持率，避免两边口径不一致。


## 第五步实现记录：知识热图（11-09）

- 新文件 `viz/heatmap.js`，视图标签 "Heatmap"。不做任何真假判断：一致率和覆盖率直接读 `interviews.json` 的 `by_object`（A 的数字），答案键和判定边框来自 B 的 `verify.py`（`data.verdicts`），shared 模式下的事件答案键来自统一事件描述。
- **表格**：每行一个 agent，每列一个访谈问题（对象 × 字段，按 `interviews.objects` 生成，不写死）。同一列里出现最多的答案总是第一种颜色，所以一整列同色就是"大家一致"；unknown 留白。
- **答案键行**：表头下面一行，是登记册值（来自 `verify.py` 的 `evidence`）或统一事件描述；没有的留空。和下面一整列对照，就能看出"大家一致但都错"。
- **判定边框**：supported 细实线加 ✓，contradicted 粗红框加 ✗，unverifiable 点线加 ?；unknown 回答不加。可以关掉。没有导出判定时开关置灰，并提示先跑 `verify.py`。
- **底部**：每列的一致率和覆盖率，格子里有按数值高度填充的灰条。顶部一行汇总"聊过 / 没聊过"的一致率，取自 `metrics.json`。
- **排序**：按 id，或按"谁和谁聊过"分组（对话图的连通分量，单独一组放"没和任何人聊过"）。选中某人时，和他聊过的人的行左侧有灰条。
- **点格子**：右栏显示答案、登记册原文、答案键、`verify.py` 的判定和理由、谁给了同样的答案，以及这个 agent 在哪些对话里听到过关于这个问题的事实（值和他的答案相同时标出）。点对话可以直接跳到对话面板。URL hash 增加 `c=A1|EV1|start_hour`。
- **已用真实运行检查**：每列一致率与 `interviews.json` 完全一致；153152 运行里 A4 把 BLD-0005 答成 bottega 的那格显示为 contradicted，和 B 报告里的冲突一致；shared 运行里 EV1 三列与统一描述相同。1280、900、360 宽度下无横向溢出（窄屏下表格在自己的框内横向滚动），无中文、无控制台错误。
- 修复：答案键单元格的类名 `.key` 和时间轴图例的小方块重名，导致整行文字消失，已改名为 `.answer-key`。


### 热图自适应（11-09 晚，按组内反馈：宽屏留白太多）

- 表格不再是固定像素：`heatmap.js` 的 `fit()` 按面板实际宽高计算列宽、行高和字号，写进表格的 CSS 变量（`--row-h`、`--cell-fs`），用 `<colgroup>` 定列宽。窗口变化时由 `ResizeObserver` 重新计算。
  - 列宽：去掉行头后平分宽度，限制在 40 到 140px；放不下时保持 40px，在面板内横向滚动。
  - 行高：可用高度平分给 agent 行，限制在 24px 到"列宽 × 0.6"（最多 56px），避免人少时格子变成长条。窄屏（≤900px）页面整体滚动，行高固定 28px。
  - 字号：随列宽和行高在 10.5 到 16px 之间变化；表头、答案键、底部统计和行头一起缩放。
- 右侧详情栏宽度 `clamp(17rem, 20vw, 28rem)`，字号随屏幕宽度在 13 到 16px 之间；图例同理。对话面板的左右两栏也改为按屏幕宽度比例（`clamp`），气泡最宽 56rem。
- 人多时（52 人）表头固定在面板顶部，滚动时不消失。为此去掉了表格外层的横向滚动框，由面板本身负责两个方向的滚动。
- 已检查：2560、1440、1280、900、360 宽度，5 人真实运行和 52 人 mock 运行。2560 宽时格子约 100 × 56px、字号 16px；页面在所有宽度下都没有横向溢出，无控制台错误。

---

# 第四步：协议轨迹面板（C，第 4 天，读 trace.jsonl）

视图标签 "Protocol"，标签上加一行注释小字 "how agents schedule meetings"，让第一次打开页面的人知道这个视图是干什么的。它回答的问题：**coordinated 模式下，会面是怎么谈成或谈崩的，修复改了什么，成本花在哪一步。** 地图和对话面板展示结果，这个面板展示过程。

## 前置

- 带 trace 的只有 11-09 的五次 DeepSeek 试跑。`viz` 已在 f77551f 合并 `main`，它们已经在 `results/` 里。
- `export_viz.py` 已经导出了 `trace`、`plans_raw` 和 `run.has_trace`，**本步不用改导出**。
- 10-01 的六次运行没有 trace，面板显示空状态："This run predates the event log (trace.jsonl)."，并且只显示能从 `schedules` 推出来的部分（见"independent 与旧运行"）。

## 协议实际怎么走（读 `run_day.py` 得出）

这是面板要画出来的东西，先写清楚，组里对一遍：

1. agent 按登记册顺序**一个一个**排日程。第 n 个人能看到前 n−1 个人发给他的邀请（`plan_called.detail.invitations`）。
2. 排完先做提交前检查（`violations_before`）。有违规就调用一次修复（`repair_called`），再检查一次（`violations_after`）。
   注意：`violations_after.detail.repaired` 表示**调用了修复**，不表示修好了；修复输出解析失败时，日程保持原样。
3. 逐条处理收到的邀请：同一小时、同一地点，且对方也列了自己，记为 `meeting_committed`；否则记为 `meeting_declined`（`was_at` 是自己那一小时实际所在的地方），并从邀请方的日程里删掉这次会面。
4. 自己日程里的会面：对方**已经排过**的，当场核对，对不上就记 `meeting_aborted_mismatch` 并删掉；对方**还没排**的，变成邀请（`invitation_sent`），放进对方的收件箱。
5. 所有人排完后，邀请对象如果根本没被运行（`--agents` 选的子集、`--limit`、或者被跳过），记 `invitation_to_agent_not_run`，并从邀请方日程里删掉。
6. 一对人当天第一次互认的会面会生成一段对话，之后重复见面不再对话（`metrics.protocol.repeat_meetings_without_new_conversation`）。

**几个容易误读的地方，面板必须讲清楚：**

- **邀请只会往下传。** 先排的人只能发邀请，不能收；最后排的人收得最多，也最受约束。所以排序位置本身就是一个变量。
- **"没运行"不是协议失败。** 11-09 的 `local, coordinated, dialogue on (113414)` 一共发出 8 个邀请，其中 5 个发给了不在本次运行里的 A4、A5、A7。原因是这次只抽了 5 个人试跑，属于抽样造成的，不是协议出了问题。这一类必须单独着色，不能和"拒绝"混在一起，否则会把全堂区运行前的试跑读成协议很差。
- **修复的做法是删掉，不是改约。** 同一次运行里，A49 的原始计划在 12 点和 13 点要见已经排过的 A3，但 A3 当时不在 BLD-0005。修复的结果是删掉这两次会面，地点一个没改。"违规从 2 降到 0"，代价是少了两次会面。面板要让这个代价看得见：对比原始计划和最终日程。
- **没有 trace 事件不代表什么都没发生。** 对方已经排过、而且核对通过的会面，不记任何事件，只能从最终日程里看出来。

## 布局

上面一条漏斗，下面一张"阶梯"，右侧是选中 agent 的详情。窄屏时三块上下排列。

    +-----------------------------------------------------------------------------+
    | FUNNEL  declared in raw plans 13 -> removed by repair 2 -> invitations 8    |
    |         -> committed 3 | declined 0 | not run 5 ;  aborted mismatch 0       |
    |         -> mutual in final schedules 6 (3 pairs) -> dialogues 1             |
    +--------------------------------------------------+--------------------------+
    | LADDER (planning order, top = first)             | AGENT  A49               |
    |  #  agent  in  plan    before repair after  out  | raw plan vs final        |
    |  1  A1      0  1.9k    0      -      0     1 ->  | 12 BLD-0005 A3  -> (gone)|
    |  2  A3      0  1.9k    0      -      0     3 ->  | 13 BLD-0005 A3  -> (gone)|
    |  3  A17     0  2.1k    0      -      0     3 ->  | 18 BLD-0005 A5  -> (gone,|
    |  4  A49     0  2.1k    2      2.8k   0     1 ->  |               not run)   |
    |  5  A51     3  2.2k    0      -      0     0     | violations before:       |
    |    arrows on the left: invitation from row i to   |   meeting_not_mutual x2  |
    |    row j (j > i), coloured by outcome            | repair: parsed, 2.8k tok |
    +--------------------------------------------------+--------------------------+

### 漏斗（上）

一行数字，每一环都能点，点了以后阶梯里只高亮相关的行和箭头：

- **Declared in raw plans**：`plans_raw` 里所有 `meets` 的条目数（有方向，A 列 B 算一条）。
- **Removed by repair**：同一个 (agent, hour, partner) 在 `plans_raw` 里有、修复后没有的条目数。修复后的日程 trace 里没有，用"原始计划减去最终日程，再减去下面各类删除"推出来。为避免推错，推不平时直接显示 "n (derived)"，并在悬停里说明算法。
- **Invitations sent**，再分成 committed、declined、not run 三段，各用一种颜色。
- **Aborted mismatch**：和对方已排日程核对不上的。
- **Mutual in final schedules**：沿用 `metrics.meetings`，不在前端重算。
- **Dialogues**：`dialogues.length`。

漏斗下面一行灰字写明本次运行的模式和抽样：`coordinated · 5 of 52 agents run (A1, A3, A17, A49, A51)`。

### 阶梯（左）

每个 agent 一行，**按排程顺序**（`plan_called` 的 `seq`），不按 id。列：

| 列 | 来源 |
|---|---|
| 序号、agent | `plan_called` 的顺序 |
| In：收到的邀请数 | `plan_called.detail.invitations` |
| Plan：tokens，悬停看 prompt、output、cached | `plan_called.detail` |
| Before：违规数，悬停看种类 | `violations_before.detail.kinds` |
| Repair：tokens；没调用写 "–"；解析失败标警告 | `repair_called` |
| After：违规数 | `violations_after` |
| Replies：对收到的邀请怎么回 | `meeting_committed`、`meeting_declined` |
| Out：发出的邀请数 | `invitation_sent` |
| Time：这一行花了多少秒 | 相邻 `plan_called` 事件的 `t` 差 |

Time 这一列对应分工文档里说的"瓶颈是排日程阶段的串行调用时间"。52 人时能直接看到总时间是怎么一行一行累出来的。

**左边的箭头**：每个邀请画一条从邀请方那一行到受邀方那一行的弧线（总是往下），颜色表示结果：

- committed：实线，主色；
- declined：实线，警示色，末端画 ×；
- not run：灰色虚线，末端停在阶梯外的一个 "not run" 区域，不连到任何行；
- aborted mismatch 不是邀请，在那一行的 Replies 列里标出，不画弧线。

52 人时弧线会很密，所以默认只画选中行相关的弧线，其余显示成每行旁边的小计数。图例旁边加开关 "Show all invitations"。颜色之外再用线型和端点符号区分，不能只靠颜色。

### 详情（右，选中一行时出现）

- **原始计划和最终日程对比**：沿用第二步的 16 格日程条，上下两条，有变化的小时加框。逐条列出变化，每条写明原因：
  - `removed by repair`（修复后没有了）
  - `declined by A51`（被对方拒绝）
  - `invitee not run`（对方没有运行）
  - `aborted: A3 was at BLD-0012`（和已排的人对不上）
  - 地点变化（修复改了地点）
- **违规**：before 和 after 的种类和个数。`violations.jsonl` 是最终日程的完整检查结果，有的话按条列出（layer、kind、hour、detail）。
- **这一行收发的所有邀请**：每条可点，点了跳到地图视图的那个小时，并选中双方。
- **成本**：plan 和 repair 两次调用的 tokens，标出 cached 的部分。按分工文档的说法，这批运行的缓存命中率很高，要看未缓存部分。

### 排序位置的影响（小图，放在阶梯下面，可折叠）

散点：横轴是排程位置，纵轴是 violations before，点的大小是收到的邀请数。5 个人看不出东西，留给第 3、4 天的 52 人运行。如果后排的人违规明显更多，这就是 coordinated 协议的一个结构性代价，可以写进报告。

## independent 与旧运行

- **independent 模式**没有邀请这一步，trace 里只有调用和违规。阶梯照常显示前几列，箭头区域换成从 `schedules` 推出的单方声明（虚线，"declared, not checked"）。漏斗只显示 declared 和 mutual：11-09 的 `shared, independent` 运行是"声明 3 次，互认 0 次"，正好可以和 coordinated 对照。
- **没有 trace 的旧运行**：显示空状态，以及 declared 和 mutual 两个数（从 `schedules` 和 `metrics` 算），并注明 "No event log for this run"。

## 状态、URL 与联动

- 沿用全局 `selectedAgent`：在地图或对话面板选中的人，切到这里时他那一行自动高亮并滚动到可见。
- URL hash 加 `v=protocol`，和 `a=` 组合使用。
- 点漏斗里的某一环，只是在本视图里过滤，不改全局状态。

## 代码

- 新文件 `viz/protocol.js`。
- `prepare()` 新增 `protocol`：
  - `order`：排程顺序；
  - `rows[aid]`：每行的数字；
  - `invites`：每个邀请一条 `{from, to, hour, location, outcome, seq}`。用 `(from, to, hour)` 作键，把 `invitation_sent` 和后面的 `meeting_committed` / `meeting_declined` / `invitation_to_agent_not_run` 对上。注意 committed 和 declined 记在受邀方名下，字段名是 `with`；not run 记在邀请方名下，字段名是 `to`。
  - `diff[aid]`：原始计划和最终日程逐小时比较的结果。
- 对不上的事件（比如只有 sent 没有结果）不要丢掉，记成 `outcome: "unresolved"` 并在控制台警告。这一般说明运行中途崩溃后用 `--resume` 续跑过，正好是需要人看一眼的情况。

## 开发数据

| 用途 | 运行 |
|---|---|
| 有修复、有没运行的邀请、有承诺 | `local-nocache_coordinated_dlg-on_…20261109-113414` |
| shared 模式，有 `event_described` | `shared-implicit_coordinated_dlg-on_…20261109-113414` |
| independent，对照 | `shared-implicit_independent_dlg-on_…20261109-113758` |
| 没有 trace | 任意 10-01 运行 |
| declined、aborted mismatch、修复解析失败 | 五次真实运行里都没有出现，用 mock 生成：`python run_day.py --backend mock --mode coordinated --limit 52`，输出在 `runs/`，用 `export_viz.py --include-runs` 导出 |

## 完成标准

- [x] 五次 11-09 运行都能在 Protocol 视图打开；14 次运行（含 3 次 mock）逐一打开，无控制台错误
- [x] 113414 local 运行的漏斗数字和 `metrics.protocol` 对得上：invitations 8、committed 3、not run 5、violations before 2、after 0、repairs 1
- [x] A49 那一行的详情列出三处变化：12 点和 13 点是 "removed by repair"，18 点是 "invitee not run"
- [x] not run 的弧线是灰色虚线、空心端点，declined 是实线、× 端点，不靠颜色也能区分
- [x] independent 运行显示"声明 3，互认 0"，没有报错（其中一条声明的对象 A5 不在本次运行，弧线指向 "Not in this run" 行）
- [x] 10-01 旧运行显示空状态，不报错
- [x] mock 52 人运行：默认不画弧线，提示 "Select a row"；选中一行只显示这一行的弧线；勾选 "Show all" 画全部 11 条。declined 在 52 人 mock 里有（3 条）；aborted mismatch 不画弧线（不是邀请），在 Replies 列标 ≠、详情里写明对方当时在哪，用 30 人、不修复的 mock 验证（11 条）
- [x] 详情里每条邀请的 "map" 跳到地图视图的对应小时，并选中这个 agent（全局只能选中一人，地图上会高亮他的会面对象）
- [x] 360px 宽下阶梯在自己的框内横向滚动，页面本身不横向溢出；深色模式检查过

## 第四步实现记录（11-09 晚）

- 新文件 `protocol.js`，挂法和 `heatmap.js` 一样（`window.ProtocolView`，`init`、`render`、`reset`）。`app.js` 只加了视图切换、重置和 `useOf`。标签上加了小字 "how agents schedule meetings"，窄屏隐藏，按钮的 `title` 保留同样的说明。
- **漏斗改成了"原始计划里每次会面的去向"**，一条横条加图例，不再是一条链。原因是链上各环的单位不同（会面条目、邀请、互认对），加不平；横条里每个条目恰好落在一类：kept、removed by repair、declined、aborted、invitee not run，另有 unexplained 兜底。邀请的结果和最终互认数放在下一行。
- **"removed by repair" 能推平**：用 Python 对全部 8 次带 trace 的运行核对过，原始计划里每个消失的会面都能由某个 trace 事件或一次成功解析的修复调用解释，unexplained 为 0。
- 计划之外发现的三种情况：
  1. **修复也会加会面**：受邀方在修复时接受了邀请。52 人 mock 里有 2 次，漏斗写 "+2 added by the repair call"，详情里标 "added by repair"。
  2. **同一小时写了两格，导致重复邀请**：30 人 mock 里 A1 在 11 点写了两格，都邀请 A34，trace 里就有两条一样的 `invitation_sent`。现在按键排队，每条邀请各自对上一个结果；详情里提示 "This plan has more than one slot at 11:00"。这是 `review.md` 里"同一小时两格"那条在协议视图里的表现。
  3. **independent 模式也会约不在运行里的人**，弧线同样指向 "Not in this run" 行。
- 开发用的 mock 运行（不提交，`runs/` 被忽略）：`python run_day.py --backend mock --mode coordinated --knowledge local`（52 人）；`--knowledge shared --repairs 0 --limit 30`（有 aborted、declined、not run）；`--mode independent --knowledge shared`。然后 `python export_viz.py --include-runs`。
- Time 列用相邻事件的时间差，合计和 `metrics.run.seconds_by_phase_this_process.plan` 对得上（113414：78 s 对 77.5 s）。

## 需要和 A 确认

- 修复删掉了哪些会面，现在只能靠原始计划减去最终日程推出来。如果 A 能在 `violations_after.detail` 里加一个 `removed_meets: [{hour, with}]`，漏斗里那一环就不用推了。没有这个字段时前端照常工作。
- `repaired` 现在表示"调用了修复"。建议改名或者另加一个 `repair_parsed`，避免误读成"修好了"。

---

# 第六步：成本视图（C，第 6 天，读 metrics.json）

视图标签 "Cost"，标签上同样加一行小字 "tokens and time per agent-day"。它回答的问题：**成本怎么随配置和规模变，钱和时间分别花在哪个阶段。** 对应预测 P8、P9、P10，以及 PPT 里那句 "a parish that runs and a city that does not, with the reason measured"。

## 原则

- **只比能比的运行。** results/README.md 写明不同模型、不同 agent 集合的运行不能合并。视图先选一个"比较组"（模型 + agent 集合 + 堂区），组内才并排。组外的运行不出现在同一张图里。
- **总 tokens 和未缓存 tokens 永远并排。** 服务器现在有隐式缓存，两者结论相反（见下）。只画一个就是误导。
- **5 人试跑不下结论。** predictions.md 11-09 修正案写明，上线前的 5 人运行不检验 P1 到 P10。视图可以画阈值线、算比值，但标 "pilot, 5 agents: not a test"，不写 "holds / fails"。预测对照表是 A 第 6 天的活，C 只提供数字。
- **mock 默认不显示**：数字没有意义，只用来调布局。勾选 "Include mock runs" 才出现，而且带 mock 标记。

## 数据实际长什么样

`metrics.cost`：

- `by_phase`：键为 `shared`（只有 shared 模式有，整个运行一次调用）、`plan`、`repair`、`dialogue`、`interview`，每个阶段有 `calls`、`prompt_tokens`、`output_tokens`、`cached_tokens`、`thinking_tokens`、`tokens`、`uncached_tokens`。
- 合计：`tokens_total`、`cached_tokens_total`、`uncached_tokens_total`、`tokens_per_agent_day`、`uncached_tokens_per_agent_day`、`calls_per_agent_day`。
- `uncached_tokens = prompt − cached + output`（已用 113414 的 plan 阶段核对：7128 − 6784 + 3028 = 3372）。

其他用到的字段：`metrics.population.records`（堂区记录数，P10 的横轴）、`metrics.run.agents_selected`（`--agents` 选的人，用 `--limit` 时为空）、`metrics.run.seconds_by_phase_this_process`（各阶段耗时，11-09 起才有）、`metrics.run.resumed`。

**两组真实数据里已经能看到的事**（都是 coordinated、dialogue on 的 shared 对 local）：

| 组 | shared 总 tokens / agent-day | local | 比值 | 未缓存 shared / local | 比值 |
|---|---|---|---|---|---|
| Mistral，10-01，前 5 人，无缓存 | 21883、15111（均值 18497） | 8758、7777、9060（均值 8532） | 2.17 | 同左（缓存为 0） | 2.17 |
| DeepSeek，11-09 试跑，A1/A3/A17/A49/A51 | 12417 | 5700 | 2.18 | 2676 / 2846 | **0.94** |

也就是说：按 P8 的口径（总 tokens），shared 贵一倍以上；但服务器把 shared 每次都要带的整本登记册缓存住了，真正要重新计算的部分几乎一样。这正是 P9 想测的"缓存能不能消掉 shared 的成本"，只是这里是隐式缓存，不是 P9 写的显式缓存。缓存命中率：shared 0.86 到 0.87，local 0.61 到 0.73。

**时间是另一回事。** 同一组里 shared 的排日程阶段用了 139.5 秒，local 是 77.5 秒，即每人 27.9 秒对 15.5 秒。排日程是串行的，52 人时约 24 分钟对 13 分钟。缓存省了 tokens，但没省时间。分工文档说"瓶颈是排日程阶段的串行调用时间"，这一节要让它看得见。注意 5 人时单次延迟的波动很大：113414 local 的访谈阶段用了 71 秒，其中 A51 一次调用等了 64 秒，而另一次 local 运行只用了 8 秒。时间只看排日程阶段，而且要标出这种异常值。

## export_viz.py 要加的字段（只增不改）

`index.json` 每行加：

- `parish`、`records`（`population.records`）
- `agents_selected`：用 `--agents` 时是列表，用 `--limit` 时写成 `"first N"`
- `cost`：整个 `metrics.cost`（每次运行不到 1 KB）
- `seconds_by_phase`、`resumed`

这样成本视图只读 `index.json` 就能比较所有运行，不用下载每次运行的完整文件（52 人一次约 300 KB）。只有"当前运行的逐次调用"那张图要读当前运行的 `trace`，它已经加载好了。

## 布局

    +---------------------------------------------------------------------------------+
    | Compare: [DeepSeek-V4.1-Flash · A1,A3,A17,A49,A51 · San Boldo (4 runs) v]       |
    |          [ ] Include mock runs        pilot, 5 agents: not a test               |
    +-------------------------------------------------+-------------------------------+
    | TOKENS PER AGENT-DAY, BY PHASE                  | RATIOS                        |
    |                    shared|plan|rep|dlg|interview| P8  shared / local            |
    | shared  coord  dlg  [==|=========|==|==|=======] |     all tokens   2.18  (1.5)  |
    |                     12.4k  ·  uncached 2.7k     |     uncached     0.94         |
    | local   coord  dlg  [=====|=|=|=====]           | Cache share of prompt tokens  |
    |                     5.7k   ·  uncached 2.8k     |     shared 0.86  local 0.61   |
    | local   coord  off  ...                         | Dialogue on - off   +713/agent|
    | shared  indep  dlg  ...                         | Coordinated - indep           |
    |   (pale = served from cache, solid = uncached)  |     repair calls, +2.2k       |
    +-------------------------------------------------+-------------------------------+
    | TIME (plan phase is serial)                     | SCALE (P10)                   |
    | seconds per phase per run; per-agent plan time  | prompt tokens/agent-day vs    |
    | and a 52-agent estimate                         | parish records; needs 2+      |
    |                                                 | parishes (A, day 5)           |
    +-------------------------------------------------+-------------------------------+
    | THIS RUN, CALL BY CALL (trace)                                                  |
    | one dot per model call, in order; height = prompt tokens, pale part = cached    |
    +---------------------------------------------------------------------------------+

### 比较组（顶栏）

- 组键：`model` + `agents_selected` + `parish`。按最新的运行默认选中一组。
- 下拉框显示每组的模型简称、agent 集合、堂区和运行数。当前在地图视图里打开的那次运行所在的组，在下拉框里加标记。
- 组里每次运行一行，标签用因子写：`shared · coordinated · dialogue on`。同一配置跑了多次（第 4 天起每个配置三次），就每次一行，再加一行均值（细线表示最小到最大）。

### 每 agent-day tokens，按阶段堆叠（左上，主图）

- 横向条形，每次运行一条，按阶段堆叠，阶段顺序固定为 shared → plan → repair → dialogue → interview。
- **每段再分两层：缓存命中部分浅色，未缓存部分实色。** 一条就能同时看到总量和未缓存量，不用切换。
- 条末写两个数：`12.4k · uncached 2.7k`。
- 悬停一段显示这个阶段的 calls、prompt、cached、output、thinking，以及每 agent-day 的数。
- 阶段颜色和协议视图一致，不另起一套；缓存层用同色降低不透明度，并加一种纹理，不能只靠颜色区分。
- 注意：shared 阶段整个运行只有一次调用，除以 5 人会显得比 52 人时大得多。在这一段的悬停里注明 "one call per run, spread over N agents"。

### 比值（右上）

都只在当前比较组内算。缺哪种配置，就显示 "needs a … run in this group"。

- **P8**：shared ÷ local，模式和对话设置相同。分别给出总 tokens 和未缓存两个比值，画上 1.5 的阈值刻度。在 5 人组里标 "pilot"。
- **缓存占比**（P9 探索性指标，按修正案的说法）：`cached ÷ prompt`，每次运行一个数，画 0.6 参考线，注明 "implicit cache, P9 is about the explicit cache"。
- **交互的成本**：dialogue on 减 off（每 agent-day，总量和未缓存各一个）。
- **协议的成本**：coordinated 减 independent，并拆出其中 repair 调用占多少。

### 时间（左下）

- 每次运行一条，按阶段分段，单位秒。数据来自 `seconds_by_phase`，`resumed` 为真的运行标 "resumed: partial timing"。
- 单列"排日程每人秒数"，旁边给出 52 人的估计：每人秒数 × 52，标 "estimate, serial"。对话和访谈是并行的（`--workers`），不按人数线性放大，不做估计。
- 如果当前运行有 trace，悬停时显示这一阶段最慢的一次调用（相邻事件的时间差），把 64 秒那种异常值直接指出来。

### 规模（右下，P10）

- 横轴是堂区记录数，纵轴是每 agent-day 的 prompt tokens，shared 和 local 各一条线。按 P10 的口径用 prompt tokens，不用总 tokens。同时用浅色画出未缓存那条线。
- 现在只有 San Boldo（59 条），只有一个横坐标。显示空状态："needs San Fantin (74) and a ~200-record parish: A, day 5"。
- 有两个以上堂区之后：
  - 画 P10 的预期比值区间（San Fantin 对 San Boldo 是 1.1 到 1.4）；
  - 用虚线外推到全市均值（449 条）和最大堂区（1756 条），明确标 "extrapolation"。

  这条线就是 "a city that does not run, with the reason measured" 的图。
- 规模比较要放宽比较组：同一模型、同样的 agent 选法，但堂区不同。这一块单独说明它用的是哪些运行。

### 当前运行的逐次调用（底部）

- 读当前运行的 `trace`。每次模型调用一个点，横轴是调用顺序，纵轴是 prompt tokens，按阶段着色，点的竖线上浅色部分是 cached。
- 看点：
  - 对话的 prompt 随波次增长（带着当天的记忆）；
  - 访谈的 prompt 比排日程大；
  - `attempt > 1` 的重试（解析失败后重调）用空心点标出，它们是纯浪费的成本。
- 点一个点：显示调用详情（阶段、agent、tokens、耗时）；排日程和修复的点，可以跳到协议视图的那一行。
- 没有 trace 的旧运行：显示空状态，并说明只有阶段合计。

## 代码

- 新文件 `viz/cost.js`，挂法同 `heatmap.js` 和 `protocol.js`。
- 比较组和比值只用 `S.index`，逐次调用只用 `S.data.trace`。
- `export_viz.py` 加上面那几个字段；`app.js` 加视图切换和重置。
- 标签小字："tokens and time per agent-day"。

## 开发数据

| 用途 | 运行 |
|---|---|
| 有缓存，四种配置各一次 | 11-09 DeepSeek 试跑（4 次，同一组） |
| 无缓存，同配置多次（看均值和区间） | 10-01 Mistral（6 次，shared 2 次、local dlg-on 3 次、dlg-off 1 次） |
| 单独成组，验证分组 | 11-09 11:19 连通性检查（111952，`--limit 5`，前 5 人） |
| 时间异常值 | 113414 local 的访谈阶段（71 秒，其中一次调用 64 秒） |
| 52 人的条形长度和调用点密度 | 52 人 mock（勾选 Include mock） |

## 完成标准

- [x] 默认打开 DeepSeek 试跑组，4 次运行各一条；111952 不在这一组，而是单独一组（"DeepSeek · first 5"）
- [x] 条末数字和 `metrics.cost` 一致：12.4k · 2.7k、5.7k · 2.8k、5.0k · 2.0k、10.2k · 2.0k
- [x] P8 比值：DeepSeek 组总 tokens 2.18、未缓存 0.94；Mistral 组 2.17（均值对均值，2 次对 3 次），两组都标 pilot
- [x] 缓存占比：DeepSeek shared 86%、local 113414 61%；Mistral 显示 "No cache reported"
- [x] 时间：shared 每人 28 秒，52 人约 24.2 分钟；local 16 秒，约 13.4 分钟；113414 那次 65 秒的等待（A51 访谈）被标出，中位数 12 秒
- [x] 规模块在只有 San Boldo 时显示空状态
- [x] 逐次调用：113414 共 12 次，和 `by_phase` 的 calls 一致；10-01 运行显示空状态
- [x] 缓存层浅色加斜纹，不靠颜色区分；深色模式、360px 宽检查过；不勾 Include mock 时看不到 mock 运行；20 次运行 × 5 个视图逐一打开，无控制台错误

## 第六步实现记录（11-09 深夜）

- 新文件 `cost.js`，挂法同其他视图；`app.js` 只加了初始化、重置和刷新。标签小字 "tokens and time per agent-day"。
- `export_viz.py` 的 `index.json` 每行新增 `parish`、`records`、`agents_in_world`、`agents_selected`（列表、"first N" 或 "all"）、`cost`、`seconds_by_phase`、`resumed`，只增不改。**本地要重新跑一次 `python export_viz.py`**，否则成本视图显示 "No run with cost figures"。
- 布局：左列是主图、时间、规模，右列是三张比值卡片，逐次调用横跨底部。原计划是网格，但右列太高时左列会被撑出空白，所以改成两列。
- "coordinated − independent" 不写成因，直接列出差额里 repair 和 dialogue 各占多少（DeepSeek shared：+2.2k，其中 repair +1.1k、dialogue +1.0k）。
- 规模块用 mock 验证过：在 San Fantin（74 条）和 San Provolo（194 条）上各跑一次 shared 和 local 的 mock，算出 San Fantin ÷ San Boldo 的 prompt tokens 比是 1.34，记录数比是 1.25；外推线和全市均值、最大堂区的刻度也都正常。mock 的 tokens 按 prompt 长度估算，所以只能验证图，不能当结果。
- 跑这两个堂区的 mock 时，`events.json` 里只有 San Boldo 的节日，流水线会拒绝运行。我临时复制了一份 San Boldo 的事件，跑完就用 git 还原了，没有提交。**A 第 5 天跑其他堂区前要先给它们补 `events.json`**（MVP 文档里也写了）。

## 需要和 A 确认

- **P8 的配对规则**：同配置有多次运行时，用均值对均值，还是逐次配对？建议均值对均值，同时画出每次的点。
- **`seconds_by_phase_this_process` 在 `--resume` 后只算本次进程的时间。** 视图会对 `resumed` 的运行标注；如果 A 能在 `metrics` 里另记一个跨进程的累计时间更好。
- **第 4 天每个配置跑三次后**，三次的 agent 集合要相同（都用 `--agents` 或都用全部 52 人），否则会被分成不同的比较组。
