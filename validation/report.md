# B：数据核验与结果比较

## 已完成的核验

用途真值表按官方 `1740_Catastici_2026-05-12.tsv` 的 `uid`、`PP_Function_MID` 和 `PP_Function_PROPERTY` 重建，共 133 个地块：San Boldo 59 个、San Fantin 74 个。用途分类导入 `world.py` 的 `DWELL_MID`、`WORK_MID`；空置真值按属性中是否含 `VUOTA` 判断。

全组已确认的分类已落实：FAN-0043=`house`（备注 `ospizio`）；FAN-0054d=`composite`（`bottega|warehouse`）；FAN-0061=`house_and_bottega`（`house|bottega|warehouse`）；FAN-0048 按原文 override 为 `house`。答案集不增加 `composite`，说明保留 `warehouse = magazzino`，不加入 `magazen`。因此真值表分布为：

| 堂区 | house | house_and_bottega | bottega | warehouse | school | composite | 无用途真值 |
|---|---:|---:|---:|---:|---:|---:|---:|
| San Boldo（59） | 50 | 1 | 1 | 4 | 1 | 1 | 1 |
| San Fantin（74） | 49 | 18 | 3 | 3 | 0 | 1 | 0 |

BLD-0044 按 MID 规则列为 `composite`（居住类 + 仓库），并保留人工复核标记；BLD-0046 的 MID 为空，标为无用途真值，并保留人工复核标记。

验证器处理了 ZIP 中全部 **15 次运行**：原有 11 次运行，加上 2026-11-10 的 4 次 DeepSeek 选定 15 人运行。不同模型、agent 集合和实验配置分开统计；旧运行缺少 `agents_selected` 时标记为 `first5`。本次生成 4,243 条逐条判定，其中 1,840 条日程地点单独统计，不进入事实支持率。

## 2026 核验结果

对所有运行合并后作描述性统计。由于模型和配置不同，合并值只表示这批归档输出的总体情况，不是跨模型排名：

- 登记册真值判定 1,954 条：支持 1,017、矛盾 26、部分或不可判 36、`no_claim` 875。支持/矛盾的可判定项中，1,017/1,043（97.5%）支持；把不可判项也计入已作答断言，则为 1,017/1,079（94.3%）。`no_claim` 不进支持率分母。
- 36 条 `unverifiable` 中包含混合用途地块的部分答案；按组内规则列为待人工复核，不作为事实矛盾。
- 访谈回答覆盖率为 1,308/2,185（59.9%）。跨运行总值只作描述，配置比较应看各配置。
- 共享事件描述另计 194 条：179 条支持、14 条矛盾、1 条 `no_claim`；可判定支持率为 92.7%。`truth=shared_description` 没有混入登记册支持率。本地模式事件陈述没有外部真值，列为 `unverifiable`。
- 日程地点另计 1,840 条：1,721 个地点 ID 存在于模拟世界、119 条地点 ID 无法在模拟世界中核实，没有地点 ID 冲突。该检查只核对地点 ID，不说明人物历史上是否会去那里。
- `facts_not_said` 共 21 条，只计数，不判对错，也不计入支持率。

### 2026-11-10 选定 15 人 pilot

四组均为 DeepSeek 同一批 15 名 agent，每个配置一次运行。支持率列使用“支持 /（支持 + 矛盾）”；部分答案单列为 `unverifiable`。访谈覆盖率按每组 285 个问题计算。

| 配置 | 支持 | 矛盾 | 待人工判定 | no_claim | 可判定支持率 | 访谈覆盖率 |
|---|---:|---:|---:|---:|---:|---:|
| local，coordinated，无对话 | 39 | 6 | 5 | 190 | 86.7% | 33.3% |
| local，coordinated，有对话 | 45 | 4 | 2 | 199 | 91.8% | 30.2% |
| shared，coordinated，有对话 | 227 | 4 | 0 | 15 | 98.3% | 94.7% |
| shared，independent，有对话 | 218 | 3 | 0 | 19 | 98.6% | 93.0% |

这四个配置各只有一次运行。此 pilot 中，shared 两组登记册回答覆盖率明显高于 local 两组；结果支持“本轮 shared 配置回答得更多”，但不足以证明稳定的因果效果或模型优劣。

### 访谈来源核验

`verdicts.jsonl` 的访谈行现已原样携带 `interviews.json` 的 `provenance`；对话和日程行的 `provenance` 为 `null`。旧运行中来源字段缺失的访谈行也保留为 `null`，没有推测补填。`metrics.json` 的每个配置块新增 `register_by_provenance`，分别统计 `first_hand`、`heard`、`guess` 的登记册判定。

15 人 pilot 中，local/coordinated/有对话的 `heard` 样本只有 3 条，其中 2 条支持、1 条矛盾；样本太少，不能据此断言知识传播准确。该配置 `guess` 共 8 条（6 支持、0 矛盾、2 待判），`first_hand` 共 30 条（28 支持、2 矛盾）。另外三组几乎全是 `first_hand`，这是因为共享模式下这些访谈事实都来自 agent 自己的登记册行；详见各配置 `metrics.json`。

## 有用的具体发现

- BLD-0005 登记为 `MAGAZZINO`（原文 `Magazen da Salumi`），真值是 `warehouse`。选定五人的四个 DeepSeek pilot 中，A49 有三次答 `bottega`，一次答 `warehouse`（shared/coordinated）。这保留了“warehouse 说明未加入威尼斯方言拼写”的真实矛盾；样本不能证明拼写差异是唯一原因。
- 回归反例仍能复现：local/no-dialogue 运行中，A17 和 A51 将 BLD-0020 答为 `house_and_bottega`，而其 `CASA,ORTO` 真值是 `house`；另外也保留了 BLD-0005 `bottega` 对 `warehouse` 的明确矛盾。
- 目前 15 个运行都来自 San Boldo。FAN-0054d、FAN-0061 等 San Fantin 组合虽有最终真值，但这批运行没有对应 agent 答题，因此不能评价 agent 对这些组合地块的表现。

## 与 2025 的比较

2025 的四项文本评估材料已在旧交接报告中定位到公开 FDHSimVenice 归档：[`Venice_Chronos_2025-12-10 Eval_Consistancy.json`](https://github.com/NervzZ/FDHSimVenice/blob/main/json%20archive/1.%20Evaluator%20consistancy/Venice_Chronos_2025-12-10%20Eval_Consistancy.json)。该报告记录的一个 2025 样本四项分数为 **55 / 85 / 60 / 95**（尊重原文、叙事质量、历史连贯性、时空连贯性），使用 Gemini 2.5 Flash；这是单条样本，不是 2025 总体均分。

| 2025 评估准则 | 2025 归档样本 | 2026 本次验证 |
|---|---:|---|
| 尊重原文 | 55/100 | 未按该准则评分 |
| 叙事质量 | 85/100 | 未按该准则评分 |
| 历史连贯性 | 60/100 | 未按该准则评分 |
| 时空连贯性 | 95/100 | 未按该准则评分 |

2026 ZIP 中提供的是 agent 日程、访谈回答、对话事实及模拟约束；本次核验用的是登记册支持、事实矛盾、覆盖率和地点 ID。它们不是同一个评估对象，也不是同一套四项分数。因此已完成有意义的**可比性结论**：不能把 2026 的 98.2% 登记册支持率与 2025 的 55/85/60/95 作差，也不能据此声称文本质量提高或下降。当前 ZIP 没有对 2026 生成文本按 2025 四准则评分的结果。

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
