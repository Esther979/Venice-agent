# 可视化 review：不影响核心功能的修改清单

来源：11-08 对 `viz` 分支（截至 71a6a0d）的代码 review。这里只放**不影响地图回放、时间滑块、侧栏主流程**的问题：小 bug、显示和交互打磨、代码整洁。影响核心功能的修改写在 `PLAN.md` 第二步，不重复列。

每条格式：位置 → 现象 → 建议。做完一条就把 `[ ]` 改成 `[x]`，写上提交号。

11-09 清理：删掉三条不再适用的。空心、实心那条（`attested` 由 `world.py` 从出处计算，导出时每个 agent 都有，第四节对应的问题一并删掉）；运行选择器截取堂区名（MVP 只做 San Boldo）；缩放时重建地块（只在比 San Boldo 大得多的堂区才会卡，MVP 不涉及）。

## 一、小 bug

- [ ] **教堂标记被展开簇挡住**（`render()`，`layer-expanded` 在 `layer-church` 之上）
  教堂簇展开时，背景圆盖住教堂标记，看不出这一簇在教堂。
  建议：展开簇背景圆改成半透明；或者在展开层上再画一个缩小的教堂角标。

- [ ] **事件光晕少显示一小时**（`render()`，`h < ev.end_hour`）
  真实运行里有一次事件是 `start_hour: 11, end_hour: 12`。按现在的写法，光晕只在 11 点出现。如果 `end_hour` 是包含的，就少画了一小时；如果 `start_hour == end_hour`，光晕永远不出现。`agents.py` 的 prompt 只写了 `<6-21>`，没有说是否包含结束小时。
  建议：先和 A 确认语义（见第四节），再改成 `<=` 或保持 `<`，并在注释里写明。

- [ ] **运行文件加载失败没有处理**（`loadRun()`）
  `index.json` 读不到时有提示，但某个 `<run>.json` 读不到（导出一半、文件被删）时，Promise 报错没人接，页面停在上一次的状态，用户不知道发生了什么。
  建议：`loadRun` 里加 try/catch，失败时在顶栏提示条显示 "Could not load <run>"，并保留上一次运行。

- [ ] **找不到数据时提示的命令不完整**（`init()` 的错误提示）
  提示写的是 `python export_viz.py`，只会导出 `results/`。本地 mock 运行在 `runs/` 里，需要加 `--include-runs`。
  建议：提示里写全两种用法。

- [ ] **同一小时两格日程被静默丢掉**（`prepare()`，`slotAt` 只取第一格）
  模型偶尔会给同一小时写两格，现在只取第一格，第二格的地点和 `meets` 不显示也不提示。
  建议：保持取第一格，但在 `prepare()` 里统计重复数；大于 0 时在侧栏或控制台给一行提示。这也是给 B 的数据质量线索。

## 二、显示与交互打磨

- [ ] **换小时会收起用户展开的簇**（`setHour()` 里的 `S.expanded.clear()`）
  展开教堂簇后点播放，下一小时就收回去了，没法跟着看弥撒期间的人。
  建议：换小时时只移除"这一小时已经不拥挤或已经没人"的地点，其余保留。

- [ ] **切换运行时丢掉选中的 agent**（`run-picker` 的 `onchange` 只传了 `h`）
  比较同一个人在 shared 和 local 两次运行里的日程，是最常见的用法；现在每次切换都要重新点。
  建议：切换时把 `S.selected` 也传进 `loadRun`，新运行里有这个人就保留。

- [ ] **触屏看不到地块浮层**（地块只绑了 `mouseenter`）
  手机和平板上没有悬停，原文行和"此刻在这里的人数"看不到。
  建议：加 `click`（或 `pointerup` 且 `pointerType === "touch"`）时显示浮层，点地图空白处关闭。

- [ ] **"合成"的叫法不统一**
  图例写 "Synthesised"，侧栏标签写 "Has synthesised attributes"。
  建议：统一成一个说法，图例和侧栏共用同一个常量。

- [ ] **侧栏的"悬停地块"和浮层内容重复**
  两处都显示原文行。侧栏那块在有浮层时没有新信息。
  建议：侧栏这块改成显示浮层放不下的东西，例如住户姓名、租金、业主、`props` 原文；或者在宽屏上去掉浮层，只用侧栏。

- [ ] **地图上的 agent 不能用键盘选中**
  堂区外的框用的是 `<button>`，可以 Tab 到；地图上的圆点不行。
  建议：给 `g.agent` 加 `tabindex="0"`、`role="button"`、`aria-label`，回车或空格选中。优先级低。

## 三、代码整洁与性能

- [ ] **时间轴的柱子和刻度用了写死的 `-16`**（`renderTimebar()`）
  `x(hh) - 16` 是在补 `.timebar` 的内边距。改 CSS 内边距时柱子会和滑块错位。
  建议：在 `sliderGeometry()` 里直接用滑块相对 `#density` 的位置计算，不再减常数。

- [ ] **窗口变化时时间轴重画两次**（`ResizeObserver` 和 `window.resize` 都调用 `renderTimebar()`）
  建议：只留 `ResizeObserver`，同时观察 `.timebar`。

- [ ] **版本号要手动同时改四处**（`index.html` 里 `style.css`、`dialogue.js`、`heatmap.js`、`app.js` 的 `?v=`）
  容易漏改一个，又出现新 HTML 配旧 JS。
  建议：`export_viz.py` 顺手写一个 `viz/data/build.json`，页面按它加版本号；或者在本地开发时用带 `Cache-Control: no-store` 的简单服务脚本代替 `python -m http.server`。

- [ ] **顶栏模型名的兜底写重了**（`renderTopbar()`，`m.model || D.metrics?.backend`）
  `m` 就是 `D.metrics || {}`，写成 `m.model || m.backend || ""` 即可。

## 四、需要和 A、B 对一下的语义（不改代码，先问）

- [ ] **`end_hour` 是否包含结束那一小时**：决定第一节的光晕怎么画，也影响 B 判断"弥撒时 agent 在不在教堂"。建议在 `agents.py` 的 prompt 和 MVP 计划第六节里都写明。
- [ ] **会面能不能发生在 `OUTSIDE_PARISH`**：双方都在堂区外时地图上没有位置画线。如果规则上本来就不允许，前端就不用处理；如果允许，侧框要能显示。
