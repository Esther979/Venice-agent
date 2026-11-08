# 可视化计划：页面骨架、地图回放、时间滑块（C，第一步）

分支 `viz`，从 `main` 7c6598c 开出。本文件只管第一步：页面骨架、视图 1 的地图和时间滑块。
侧栏内容、对话面板、协议轨迹、热图、成本视图在骨架里只留位置，后续各写一节。

## 原则

- **只读运行输出，不碰模型调用逻辑。** 输入是 `runs/<run>/` 或 `results/<run>/` 里 `run_day.py` 写出的文件。
- **字段名以 A 最新代码（main 7c6598c）为准**，不以 MVP 计划第六节为准。两者不一致的地方见文末"需要组里确认"第 1 条，组里确认后回头改第六节。
- **不写死人数和地块数。** 所有数量都从数据里读：agent 来自 `world.agents`，本次跑了哪些人来自 `schedules` 的键，地块来自 `world.parcels`。文中出现的 59、52、4、24 都是 San Boldo 的值，只用于验收，不能写进代码。以后会跑 San Fantin（74 条）和约 200 条的堂区，开了 `--synth` 人数也会变。
- **纯静态页面**：一个 HTML、一个 JS、一个 CSS，d3 v7 从 cdnjs 引入，不需要构建步骤。本地在仓库根目录运行 `python -m http.server`，打开 `viz/index.html`。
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
| 调内容、检查文本 | `results/` 里 10-01 的 6 次真实运行，每次 5 个 agent，没有 trace |
| 调密度、动画、性能，测协议轨迹 | 本地 mock 运行，每次 52 个 agent，带 trace：`python run_day.py --backend mock`，配置分别加 `--mode independent`、`--knowledge local` |
| 测不同规模 | `--limit` 跑不同人数；之后换 `--parish "San Fantin"` |

mock 的对话文本是占位符，数字没有意义，不能截图进报告。

## 第一步的完成标准（以 San Boldo 验收）

- [ ] `python export_viz.py --include-runs` 能把 `results/` 和 `runs/` 里的全部运行导出，字段名与来源文件一致，并生成 `city.json`
- [ ] 打开页面能在运行之间切换，mock 运行显示提示条，顶栏人数 n / N 与数据一致
- [ ] 全城底图显示，当前堂区突出，右下角有近似位置说明
- [ ] 59 个地块画成定位针并按类别上色，4 个空置地块是虚线空心针，教堂单独标出，悬停显示原文行
- [ ] 1200px 宽和 360px 宽下都不重叠：宽屏显示针，窄屏显示圆点，放大后换成针
- [ ] 52 人的 mock 运行能逐小时播放；人多的地点收成徽标，展开后不重叠；同一 agent 在相邻小时位置稳定
- [ ] 堂区外的人出现在侧框里，判断依据是数据字段而不是 id
- [ ] coordinated 运行只有实线会面；independent 运行出现虚线
- [ ] URL hash 能复现某次运行的某个小时
- [ ] 不改代码换一个 `--limit 5` 的运行，页面照常工作

## 需要组里确认

1. **改第六节**：MVP 计划第六节的 schema 与代码不一致，包括 `schedules` 多一层 `slots`、trace 的 `kind` 取值、`detail` 是对象、对话字段叫 `facts_in_memory`、`world.json` 里没有 `locations`。建议以代码为准改第六节，以后只增字段、不改名。
2. **教堂坐标**：现在由导出脚本补算。另一个办法是请 A 在 `world.to_json()` 里加一行导出 `locations`，这样前后端就不用各算一遍。
3. **`export_viz.py` 归属**：它是 B 第 2 天的任务。C 先写一个只合并、不改名的最小版本，B 接手后可以往里加验证结果。
4. **GitHub Pages 发布方式**：提交真实运行的导出，还是在 Actions 里构建时生成，见"文件结构"下的"发布"。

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

这一条让人一眼看出"这个人是不是一整天待在家里"（真实运行里 A1 前四个小时都在 BLD-0001），比翻记忆流快。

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
- **有对话 / 没对话分开画**：互认会面里，有对应 `dialogues` 记录的用实线，没有的（`--dialogue off`，或对话失败）用实线加中间一个空心点。图例补一行。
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
3. **`export_viz.py` 交给 B**：同时和 B 定下 `verify.py` 输出挂在哪里——建议 `<run>.json` 顶层加 `verdicts`，按对话对齐：`{"<a>|<b>|<hour>": [{about, field, value, verdict}]}`，`verdict` 取 B 的三类判定。C 第 5 天"叠判定边框"直接按这个键查，B 第 2 天 mock 测试时就按这个形状写。
4. **发布方式**：提议只提交 `results/` 里真实运行的导出，最省事；Actions 构建等到确定要公开再说。

## 完成标准（San Boldo 验收）

- [ ] 从 URL hash 恢复一个在教堂簇里的 agent：簇自动展开，该点可见且高亮
- [ ] 侧栏身份卡显示家、街、房东、工作地点、关系；点击关系标签能切换选中，未运行的人置灰
- [ ] 日程条 16 格，颜色与地图一致；点击格子跳到对应小时；小结里的数字与手算一致（用 10-01 运行里的 A1 和 A4 核对）
- [ ] 记忆流区分日程条目和对话条目，对话条目可展开，对方 id 可点击
- [ ] "本小时的会面"列出互认、单方（带对方所在地点）、未运行三类；没有 trace 的运行也正常
- [ ] 会面弧线可点击、可悬停，有对话和没对话样式不同；选中时其他连线淡化
- [ ] coordinated 真实运行只有实线（4 次互认会面、2 段对话那次可以逐条核对）；independent mock 运行默认不满屏虚线，选中一方后才显示他的单方连线
- [ ] 360px 宽下侧栏在地图下方，日程条不横向溢出
- [ ] 换一个 `--limit 5` 的运行不改代码照常工作
