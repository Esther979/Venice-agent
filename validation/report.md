# B：数据核验与结果比较

## 已完成的核验

用途真值表按官方 `1740_Catastici_2026-05-12.tsv` 的 `uid`、`PP_Function_MID` 和 `PP_Function_PROPERTY` 重建，共 133 个地块：San Boldo 59 个、San Fantin 74 个。用途分类导入 `world.py` 的 `DWELL_MID`、`WORK_MID`；空置真值按属性中是否含 `VUOTA` 判断。

全组已确认的分类已落实：FAN-0043=`house`（备注 `ospizio`）；FAN-0054d=`composite`（`bottega|warehouse`）；FAN-0061=`house_and_bottega`（`house|bottega|warehouse`）；FAN-0048 按原文 override 为 `house`。答案集不增加 `composite`，说明保留 `warehouse = magazzino`，不加入 `magazen`。因此真值表分布为：

| 堂区 | house | house_and_bottega | bottega | warehouse | school | composite | 无用途真值 |
|---|---:|---:|---:|---:|---:|---:|---:|
| San Boldo（59） | 50 | 1 | 1 | 4 | 1 | 1 | 1 |
| San Fantin（74） | 49 | 18 | 3 | 3 | 0 | 1 | 0 |

BLD-0044 按 MID 规则列为 `composite`（居住类 + 仓库），并保留人工复核标记；BLD-0046 的 MID 为空，标为无用途真值，并保留人工复核标记。

验证器处理了仓库 `results/` 中全部 **23 次运行**：原有 15 次运行，加上 2026-11-10 新增的 8 次 DeepSeek 选定 15 人运行。四种 15 人配置现在各有 3 次运行。不同模型、agent 集合和实验配置分开统计；旧运行缺少 `agents_selected` 时标记为 `first5`。本次生成 8,620 条逐条判定，其中 3,760 条日程地点单独统计，不进入事实支持率。

## 2026 核验结果

对所有运行合并后作描述性统计。由于模型和配置不同，合并值只表示这批归档输出的总体情况，不是跨模型排名：

- 登记册真值判定 3,945 条：支持 2,079、矛盾 64、部分或不可判 53、`no_claim` 1,749。支持/矛盾的可判定项中，2,079/2,143（97.0%）支持；把不可判项也计入已作答断言，则为 2,079/2,196（94.7%）。`no_claim` 不进支持率分母。
- 53 条 `unverifiable` 中包含混合用途地块的部分答案；按组内规则列为待人工复核，不作为事实矛盾。
- 访谈回答覆盖率为 2,711/4,465（60.7%）。跨运行总值只作描述，配置比较应看分配置结果。
- 共享事件描述另计 413 条：372 条支持、40 条矛盾、1 条 `no_claim`；可判定支持率为 90.3%。`truth=shared_description` 没有混入登记册支持率。本地模式事件陈述没有外部真值，列为 `unverifiable`。
- 日程地点另计 3,760 条：3,503 条使用模拟世界允许的地点 ID、254 条使用 `OUTSIDE_PARISH`，无法由本表核实；另有 3 条把 `Corte di Ca' da Mula` 这个地名直接当成地点值。该名称确实出现在登记册地块的 `place` 字段中，但日程接口要求地块 UID（如 `BLD-0028`）、`PARISH_CHURCH` 或 `OUTSIDE_PARISH`，所以这 3 条是模型输出的地点 ID 格式/约束错误，验证器按 `unknown_location` 标记为 `contradicted`。日程地点单独统计，不计入登记册支持率。
- `facts_not_said` 共 46 条，只计数，不判对错，也不计入支持率。

### 2026-11-10 选定 15 人 pilot

四组均为 DeepSeek 同一批 15 名 agent，每个配置有 3 次运行，共 855 个访谈问题。支持率列使用“支持 /（支持 + 矛盾）”；部分答案单列为 `unverifiable`。覆盖率按该配置 3 次运行的汇总问题数计算。

| 配置 | 支持 | 矛盾 | 待人工判定 | no_claim | 可判定支持率 | 访谈覆盖率 |
|---|---:|---:|---:|---:|---:|---:|
| local，coordinated，无对话 | 115 | 18 | 16 | 571 | 86.5% | 32.9% |
| local，coordinated，有对话 | 146 | 15 | 8 | 593 | 90.7% | 30.6% |
| shared，coordinated，有对话 | 669 | 11 | 0 | 83 | 98.4% | 90.3% |
| shared，independent，有对话 | 661 | 11 | 0 | 50 | 98.4% | 94.2% |

每个配置有 3 次重复运行。三次结果中，shared 两组登记册回答覆盖率仍高于 local 两组；这描述了本批运行的差异，尚不能单独证明稳定的因果效果或模型优劣。

### 访谈来源核验

`verdicts.jsonl` 的访谈行现已原样携带 `interviews.json` 的 `provenance`；对话和日程行的 `provenance` 为 `null`。旧运行中来源字段缺失的访谈行也保留为 `null`，没有推测补填。`metrics.json` 的每个配置块新增 `register_by_provenance`，分别统计 `first_hand`、`heard`、`guess` 的登记册判定。

15 人 pilot 的三次运行合并后，local/coordinated/有对话配置有 7 条 `heard`（5 支持、2 矛盾），支持率 71.4%；样本仍少，不能据此断言知识传播准确。这与 [`results/spread.md`](../results/spread.md) 中的保真度 7/7 不冲突：保真度衡量听者是否复述了对方说的内容，支持率衡量该内容是否符合登记册；两条矛盾都是 A3 吸收了 BLD-0005 `use=bottega` 这一错误信息。该配置 `guess` 有 31 条（23 支持、0 矛盾、8 待判），`first_hand` 有 89 条（78 支持、11 矛盾）。共享模式下的登记册判定几乎全为 `first_hand`；详见各配置 `metrics.json`。

## 有用的具体发现

- BLD-0005 登记为 `MAGAZZINO`（原文 `Magazen da Salumi`），真值是 `warehouse`。新增的 15 人运行中，A49 在 12 次配置运行里有 9 次答 `bottega`、3 次答 `warehouse`。这保留了方言拼写可能造成误判的现象，但样本不能证明拼写差异是唯一原因。
- 回归反例仍能复现：local/no-dialogue 运行中，A17 和 A51 将 BLD-0020 答为 `house_and_bottega`，而其 `CASA,ORTO` 真值是 `house`；另外也保留了 BLD-0005 `bottega` 对 `warehouse` 的明确矛盾。
- 目前 23 个运行都来自 San Boldo。FAN-0054d、FAN-0061 等 San Fantin 组合虽有最终真值，但这批运行没有对应 agent 答题，因此不能评价 agent 对这些组合地块的表现。

## 与 2025 的比较

2025 的四项文本评估材料已在旧交接报告中定位到公开 FDHSimVenice 归档：[`Venice_Chronos_2025-12-10 Eval_Consistancy.json`](https://github.com/NervzZ/FDHSimVenice/blob/main/json%20archive/1.%20Evaluator%20consistancy/Venice_Chronos_2025-12-10%20Eval_Consistancy.json)。该报告记录的一个 2025 样本四项分数为 **55 / 85 / 60 / 95**（尊重原文、叙事质量、历史连贯性、时空连贯性），使用 Gemini 2.5 Flash；这是单条样本，不是 2025 总体均分。

| 2025 评估准则 | 2025 归档样本 | 2026 本次验证 |
|---|---:|---|
| 尊重原文 | 55/100 | 未按该准则评分 |
| 叙事质量 | 85/100 | 未按该准则评分 |
| 历史连贯性 | 60/100 | 未按该准则评分 |
| 时空连贯性 | 95/100 | 未按该准则评分 |

仓库 `results/` 中提供的是 agent 日程、访谈回答、对话事实及模拟约束；本次核验用的是登记册支持、事实矛盾、覆盖率和地点 ID。它们不是同一个评估对象，也不是同一套四项分数。因此不能把 2026 的 97.0% 登记册支持率与 2025 的 55/85/60/95 作差，也不能据此声称文本质量提高或下降。当前 `results/` 没有对 2026 生成文本按 2025 四准则评分的结果。

## 交付文件

- `verify.py`：完整可复跑核验器。
- `build_truth_table.py`：从官方 TSV 可复跑生成最终真值表。
- `truth_table.csv`：最终真值及组成部分、组内决定和人工复核注记。
- `metrics.json`：按 truth/source/field/config/run 汇总。
- `verdicts.jsonl`：逐条判定，含 `hour`、`dialogue`、`fact`、`truth`。
- `atlas.jsonl`：可视化导出，对话和日程使用具体小时的 ISO 日期时间。
- Atlas 每行附 `generated: true`，明确标出内容来自模型模拟。
- `test_verify.py`：覆盖四条真值映射、三种判定结果和 Atlas generated 标记的最小断言测试。

从项目根目录重跑：

```bash
python build_truth_table.py --tsv venice-1740-landregister/1740_Catastici_2026-05-12.tsv
python verify.py --results results --truth-table validation/truth_table.csv --out validation
python test_verify.py
```
