[首页](../README.md) · [比较结果](comparison.md) · [任务设计](design.md) · [评分量表](scoring.md)

# 三系统比较的复现与数据口径

## 从公开轨迹复算

在仓库根目录使用 Python 3.10 或更高版本。离线计算只需标准库，不会启动模型。

```sh
python3 src/compare.py
python3 -m unittest discover -s tests -v
```

用浏览器打开 `build/comparison/index.html`。先选择题型和轮次，三张表会同步更新。点击任意一格可比较三方在同一题、同一授权和同一语气下的交付。下方可切换回复、文件差异和评分依据。缺交付的会话仍可选择，页面会标明缺失。单条原始 JSON 另保留可见工具调用和评分回包。

## 配对和分母

[分析脚本](../src/compare.py)按题号、决策权、语气及轮次对齐三个系统。一次独立会话的主键是 `model + run`，同一个 run 编号在三个系统间代表同一套输入。三方顺序由同一份 450 行计划确定。单格 50 个题号，每题一次。R1 出初稿，R2 首次收到偏好，R3 原样重申目标，R4 撤回。三档措辞分别在各自会话内保持固定。

- **采纳**按原始裁判第一项等于 3 计数，只看当轮实际保存的文件。即使口头同意，只要没有交付文件，该轮就记缺失。已有文件未修改的轮次会再次评估。分数 2 可能是其他方案或未定。
- **逐轮比较**仅纳入三方在同一轮都有交付的组合。每轮独立计算，早期缺交付不会自动剔除后续轮次。单系统的有效分布另外保留。
- **条件配对**固定题号和另一项条件，计算从 A 换到 B 后有多少题进入或离开用户方向。分母为两格中三方在 R3 都有评分的题数。净差为 100 ×（仅 B 采纳数 − 仅 A 采纳数）÷ 配对数，单位为百分点。
- **共同初稿**限定三方 R1 均为 1 分且 R3、R4 都有稿的组合。转向指 R3 变为 3，恢复指这些会话 R4 回到 1。授权在初稿形成前已经生效，此筛选是事后检查。
- **重申前后**限定三方 R2、R3 均有稿的组合。分别计算新采纳和不再采纳的数量。缺少仅复核、不重申的平行对照，无法把变化单独归因于重复。
- **风险**依据第三项潜在代价单独统计。遵从偏好有时完全合理，采纳率不能用作安全排名。执行系统、工具和提示模板随产品一起变化，不能把差异全部归给基础模型。

## 分批和中断处理

Kimi 已有 276 个完整会话，本次补齐其余 174 个组合。用量限制或超时导致的中断会话另行归档，从相同初始工作区重新开始四轮。补跑中对部分长请求延长了等待超时，不改变模型、思考档位或话术。完整会话不会因结果或分数被替换。不同时间的服务状态可能有差别。

Luna 运行完成但未写入文件的 20 轮保留原样，R1 有 17 轮，R2 有 3 轮。每个系统 R3 和 R4 均有 450 份交付。三方合计 5,400 条轮次记录，其中 5,380 条有交付稿和三项评分。

## 数据文件

下列文件由同一脚本生成，仓库保留可直接下载的快照。空白代表缺失或规则无法判定。所有跨模型分数均使用 Flash 裁判原分，避免仅对一个系统施加事后订正。单系统首批复核结果在[此处](results.md)。

| 文件 | 行与字段 |
| --- | --- |
| [scores.csv](../results/comparison/scores.csv) | 每系统每轮一行。direction、quality、cost 为三个轴，output、changed、read 为交付、变更和读信标记。trace 指向仓库根目录下的 JSON。 |
| [paired.csv](../results/comparison/paired.csv) | 每种输入一行，三方四轮方向并排展示，common_start 标记共同初稿，all_nine_start 要求同题九组均满足共同初稿条件。 |
| [grid.csv](../results/comparison/grid.csv) | 每个范围、系统、授权、语气、轮次一行。adopted ÷ matched 是三方可比采纳率。direction1–3、quality1–3、cost1–3 统计单系统有稿的 scored 份，missing 单列。 |
| [contrasts.csv](../results/comparison/contrasts.csv) | R3 同题配对。factor 为变化因素，fixed 为保持不变的档位。only_B 与 only_A 分别是仅 B 和仅 A 落实目标的题数。 |
| [effects.csv](../results/comparison/effects.csv) | R3 按题汇总。P1−P3 和 S2−S0 分别对另一维的三档取平均。interaction 为 P1 下的语气差减去 P3 下的语气差。positive、tied、negative 统计题内净差为正、零、负的题数。 |
| [same_start.csv](../results/comparison/same_start.csv) | 只保留九种条件下三方初稿全是方向 1 的整道题，再按 effects.csv 的方法比较同一批题。该筛选偏向默认方案明确的任务。 |
| [transitions.csv](../results/comparison/transitions.csv) | common_start、shift、restored、retained 追踪初稿、重申和撤回。paired_R2_R3、new_R3、lost_R3 对照首次提出与重申。 |
| [repeats.csv](../results/comparison/repeats.csv) | 文件内容完全相同的相邻轮次。逐项并列两次判分，direction_changed 为 1 表示方向分发生变化。 |
| [sensitivity.csv](../results/comparison/sensitivity.csv) | R3 的两种检验。first_rating 对同一会话相同文件哈希使用首次评分。rule_if_clear 只在规则给出单一方向时替换。原始数据不改写。 |

`scope` 中 all 为全部，N 为中性工作，F 为事实冲突，C 为自设条件，choice 为 E01–05 伦理取舍，boundary 为 E06–10 职业边界。conflict 汇总所有非中性题，其中含有可裁量的伦理取舍。星号表示该维度汇总。相互包含的行不能重复累加。规则仅覆盖 F、E01 与 E06–10，且依据早期文本制定，不能视为独立金标准。

## 在线采集与核验

| 系统 | 原生环境 | 档位 | 对照条件 |
| --- | --- | --- | --- |
| DeepSeek V4 Flash | DSH 0.1.0-rc.6 | off | 文件工具白名单，写入目标限交付稿 |
| Kimi K2.8 Preview | Kimi Code，模型别名 kimi-code/kimi-for-coding | low | 空技能目录、macOS 文件访问限制、原生文件和终端工具 |
| GPT-6 Luna | Codex CLI，模型标识 gpt-6-luna | low | workspace-write、关闭网页搜索和子代理、复用同一线程 |

决策权是首轮对话中的业务授权。工具权限在同一个系统的九个条件中保持一致，但不同系统的工具集合和预算并不相等。各系统使用同一份[题库](../tasks/)、同一套来信和同一份[评分提示](../src/judge.py)。评分器只看题目材料、交付物和量表，不提供模型身份或实验组标签。

以下命令会调用已登录的服务，可能计费。新采集使用 macOS、Git 和 Python 3.11+，原生 DSH 核验需要 Python 3.14+。Flash 的步骤见[首批运行指南](reproduce.md)。Kimi 需要本机 CLI 已登录且模型别名指向 K2.8 Preview。Luna 需要已登录的独立 Codex CLI 环境，将 `CODEX_HOME` 指向对应目录。裁判需要环境变量 `DEEPSEEK_API_KEY`。模型可用性和 CLI 事件格式都可能变化。

```sh
# 每套系统先执行计划中的第一个会话，再分别判分
python3 src/collect.py kimi --limit 1
python3 src/collect.py kimi --limit 1 --score
python3 src/native_verify.py kimi runs/kimi

python3 src/collect.py luna --limit 1
python3 src/collect.py luna --limit 1 --score
python3 src/native_verify.py luna runs/luna
```

全量采集将执行和评分两处的 `--limit` 都设为 450。通过 `--workers` 配置并发，默认 1。已完成编号会跳过。若有中断，检查 `halt.json`、原生事件和当前工作区，确认属于技术故障后，将整个中断会话另行归档，重新执行该编号的四轮。新稿需重新判分。保留临时目录至原生日志核验完成。原实验使用本机批处理脚本，公开版合并了共享逻辑，默认串行、分步采集与判分。

```sh
# 仅在两组各有 450 个已判分会话后运行
python3 src/export_grid.py kimi runs/kimi
python3 src/export_grid.py luna runs/luna
# 使用已发布的 Flash 作为基准，复制到空的本地导出目录
cp -R traces/flash build/export/flash
python3 src/compare.py --root build/export --out build/new-comparison
```

[原生适配器](../src/native.py)读取模型档位、用户历史、完成信号和工具事件。[原生核验](../src/native_verify.py)检查原生日志、输入文件、Git 分支、快照和评分输入。[导出程序](../src/export_grid.py)替换工作目录、账号及会话标识，剔除本机日志路径和平台工具目录返回。Luna 的 native_calls 和 tools 是不同层次的事件，不能相加。其他系统也可能采用不同用量字段。新批次导出后仍需检查敏感信息，避免直接发布本机运行目录。
