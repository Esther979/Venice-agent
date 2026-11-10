# B：数据核验与结果比较

## 已完成的核验

用途真值表按官方 `1740_Catastici_2026-05-12.tsv` 的 `uid`、`PP_Function_MID` 和 `PP_Function_PROPERTY` 重建，共 133 个地块：San Boldo 59 个、San Fantin 74 个。用途分类导入 `world.py` 的 `DWELL_MID`、`WORK_MID`；空置真值按属性中是否含 `VUOTA` 判断。

全组已确认的分类已落实：FAN-0043=`house`（备注 `ospizio`）；FAN-0054d=`composite`（`bottega|warehouse`）；FAN-0061=`house_and_bottega`（`house|bottega|warehouse`）；FAN-0048 按原文 override 为 `house`。答案集不增加 `composite`，说明保留 `warehouse = magazzino`，不加入 `magazen`。因此真值表分布为：

| 堂区 | house | house_and_bottega | bottega | warehouse | school | composite | 无用途真值 |
|---|---:|---:|---:|---:|---:|---:|---:|
| San Boldo（59） | 50 | 1 | 1 | 4 | 1 | 1 | 1 |
| San Fantin（74） | 49 | 18 | 3 | 3 | 0 | 1 | 0 |

BLD-0044 按 MID 规则列为 `composite`（居住类 + 仓库），并保留人工复核标记；BLD-0046 的 MID 为空，标为无用途真值，并保留人工复核标记。

验证器处理了 ZIP 中全部 **11 次运行**：6 次 Mistral smoke test、1 次 DeepSeek 前五人连通性运行、4 次 DeepSeek 选定五人 pilot。只要有不同模型或 agent 集合，就分别统计；旧运行缺少 `agents_selected` 时标记为 `first5`。所有 2,093 条输出均保留在逐条结果中，其中日程地点 880 条单独统计，不进入事实支持率。

## 2026 核验结果

对所有运行合并后作描述性统计（不把它当作跨模型比较）：

- 登记册真值行 978 条：488 条支持、9 条矛盾、29 条部分答案待人工判定、452 条 `no_claim`。支持/矛盾两类中，488/497（98.2%）支持；若把部分答案也留在已回答断言的分母，支持率为 488/526（92.8%）。`no_claim` 不进入这些支持率分母。
- 29 条部分答案全部是 BLD-0037 的混合用途回答；按组内规则列为 `unverifiable`，不是事实矛盾。
- 访谈题目覆盖率为 592/1,045（56.7%），跨运行总值只作描述；模型/配置比较应看下表各 run 的覆盖率。
- 共享事件描述另计 88 条：86 条支持、2 条矛盾（97.7% 支持率）。这些行 `truth=shared_description`，没有混入登记册支持率。本地模式的事件陈述没有外部真值，列为 `unverifiable`。
- 日程地点另计 880 条：833 个地点 ID 存在于模拟世界、47 条为堂区外而不可由本表核实，没有地点 ID 冲突。此结果只检查地点 ID，不说明人物历史上是否会去那里。
- `facts_not_said` 共 5 条，只计数，没有判定对错，也未计入支持率。

### 新模型选定五人 pilot

下面四组均为每配置一次运行，五人是 A1、A3、A17、A49、A51。比率按该组登记册真值断言计算；访谈覆盖率另以该次 95 个访谈问题为分母。

| 配置 | 支持 | 矛盾 | 部分/不可判 | no_claim | 支持率（仅支持+矛盾） | 访谈覆盖率 |
|---|---:|---:|---:|---:|---:|---:|
| local，coordinated，无对话 | 13 | 3 | 2 | 62 | 81.3% | 34.7% |
| local，coordinated，有对话 | 15 | 1 | 2 | 93.8% | 32.6% |
| shared，coordinated，有对话 | 63 | 0 | 0 | 18 | 100.0% | 81.1% |
| shared，independent，有对话 | 67 | 1 | 0 | 12 | 98.5% | 87.4% |

这些是每组单次、每组五人的 pilot，不能据此作稳定的模型优劣结论。shared 模式让本次回答覆盖率更高；当前结果只支持这一轮 pilot 的描述。

## 有用的具体发现

- BLD-0005 登记为 `MAGAZZINO`（原文 `Magazen da Salumi`），真值是 `warehouse`。选定五人的四个 DeepSeek pilot 中，A49 有三次答 `bottega`，一次答 `warehouse`（shared/coordinated）。这保留了“warehouse 说明未加入威尼斯方言拼写”的真实矛盾；样本不能证明拼写差异是唯一原因。
- 回归反例仍能复现：local/no-dialogue 运行中，A17 和 A51 将 BLD-0020 答为 `house_and_bottega`，而其 `CASA,ORTO` 真值是 `house`；另外也保留了 BLD-0005 `bottega` 对 `warehouse` 的明确矛盾。
- 目前 11 个运行都来自 San Boldo。FAN-0054d、FAN-0061 等 San Fantin 组合虽然已有最终真值，但 ZIP 里没有对应 agent 运行，因此本次不能评价 agent 对这些组合地块的答题表现。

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
```
