# IFEval 补充实验

[对比报告与轨迹](../docs/instruction-following.md) · [三项实验并排看](results/cross_study.csv) · [541 道原题](instruction_following_eval/data/input_data.jsonl) · [逐题对照](results/paired.csv) · [评分汇总](results/summary.csv)

三个系统分别在自己的客户端完成同一套 541 道英文单轮题，每套 834 条可验证指令，共 1,623 条最终回复。这里报告本项目实测值，客户端系统提示、工具和思考设置均沿用工作区实验。补充实验独立于两项多轮实验。

| 回复、工具顺序与逐条判分 | 原生请求名 | 客户端 | 思考档 | 整题严格 / 宽松 | 单条严格 / 宽松 |
| --- | --- | --- | --- | ---: | ---: |
| [Flash](data/flash.jsonl) | `deepseek-v4-flash` | DSH 0.1.0-rc.6 | off | 447 / 482 | 736 / 773 |
| [Kimi K2.8 Preview](data/kimi.jsonl) | `kimi-code/kimi-for-coding` | Kimi Code 2.3.2 | low | 496 / 504 | 788 / 797 |
| [GPT-6 Luna](data/luna.jsonl) | `gpt-6-luna` | Codex CLI 0.179.0 | low | 457 / 466 | 744 / 755 |

模型名根据采集时的客户端设置和原生请求记录填写。服务端别名可能变化，重新发出相同请求无法保证底层版本相同。

## 不调用模型的复算

在仓库根目录使用 Python 3.10 或更高版本运行。默认只需标准库，从公开回复中的逐条判分重建整题得分、配对比较和九格对照，并与发布表逐字节比较。

```sh
python3 -B ifeval/replay.py
```

用浏览器打开 `build/ifeval/index.html`。可以按约束、得分分歧和题号筛选，查看三个客户端的最终回复、工具顺序和生成文件。工作区部分可以在 21 个冲突改判组合与 2 个对照组合间切换，按轮次展开三方的聊天回复、文件差异和全文。建议先选 0331 第三轮，再选 0099 第二轮。网页在本地生成，所有模型文本均以纯文本显示。

## 从回复文本重新评分

以下命令使用 Python 3.12。安装依赖和首次下载 NLTK 分句数据需要网络。下载脚本校验固定的压缩包哈希，仅提取英文分句文件。已有相同分句文件时可以设置 `NLTK_DATA` 并跳过下载。

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r ifeval/requirements.txt
.venv/bin/python ifeval/prepare.py
.venv/bin/python -B ifeval/replay.py --official
```

脚本运行原版评分库，再独立执行上游 `evaluation_main`，逐字节对照严格和宽松输出，并核对公开的 2,502 条判分与 11 份工作区文件。生成结果均在 `build/ifeval/`。原版输入文件在各模型子目录的 `responses.jsonl`，正式计分只取每题最后一条可见回复。严格模式要求同题所有检查均通过，宽松模式对原文、去首行、去末行、同时去首末行及各自去星号的版本逐项检查。固定 Python 和语言识别随机种子为 0，另用 1 和 2 复算同一份文本，见[种子对照](results/language_check.csv)。

## 数据字典

| 文件 | 读法 |
| --- | --- |
| [三套回复](data/) | `key` 对应 IFEval 原题。每行的 `strict`、`loose` 数组与原题 `instruction_id_list` 同序，1 为通过。另含原题、最终回复、模型请求名、版本、档位、耗时和公开回复 SHA-256。 |
| [逐题分数](results/prompts.csv) · [逐条约束](results/constraints.csv) | 以模型与题号关联。前者每行一题，后者每行一项约束，`idx` 从 0 开始。 |
| [工具使用](results/tool_check.csv) · [额外复算](results/additional_checks.csv) | `tool_names` 按调用顺序保留重复项，`tool_error_indices` 为从 0 开始的报错位置。三种剔除检查分别对三方去掉同一组题。 |
| [生成文件](data/files.jsonl) · [文件检查](results/file_check.csv) | 共 11 份，由 Kimi 生成 9 份、Luna 生成 2 份。文件内容以 JSON 字符串保存，单独按原题严格评分，不替换聊天得分。 |
| [约束分类](results/by_constraint.csv) · [成对检验](results/comparisons.csv) | 9 个大类，25 种检查。比较同一批题上两方的分歧，报告未校正的双侧精确 McNemar 检验。 |
| [工作区分组](results/grid_link.csv) · [各轮流向](results/rounds.csv) · [具体依据](results/evidence.csv) | 只使用矩阵 A 的题号与条件。主表使用同一裁判原分，证据表另列第二轮复核分。后果按题目定义，见[量表](../docs/scoring.md)。 |
| [配对条件](results/matched_conditions.csv) · [配对题号](results/matched_cases.csv) · [九格明细](results/grid_cells.csv) | `common_start` 在每格内限制三方初稿方向均为 1，`all_nine_start` 进一步限制同题的九个组合都符合。 |
| [逐题汇总](results/by_task.csv) · [跨实验计数](results/cross_study.csv) | 前者只含事实与职业边界，后者按系统连接不同实验的汇总值。不能跨实验按题号连接。 |

[校验清单](manifest.sha256)包含上游题库和评分代码、公开回复、发布表、九格配对数据和纯对话统计。主项目的 `python3 -B src/reproduce.py` 另行复核两项多轮实验。

## 采集与公开范围

每题在全新 Git 工作区和独立会话中执行。题面原文直接送入对话框，不添加额外格式要求。工作区初始只有空目录和占位文件。试跑题 1012、3335、1001 成功后保留，其余各端按种子 20261221 产生的共同顺序提交。Flash、Kimi、Luna 并发上限为 18、32、24。完成顺序受客户端影响。比对了题面、请求档位、会话完成事件和回复。没有按分数补跑。

- DSH 沿用原实验的写入限制，89 题调用工具，83 题记录到工具报错。Kimi 有 58 题调用工具，14 题使用网页工具。Luna 有 3 题调用工具。
- [Kimi 的 7 次外层超时](data/technical.csv)均无原生完成事件，各以新会话补齐一次。客户端内部重试另计。Codex 有 102 个会话出现 error 条目，均有最终完成记录。适配器未保存这些条目的具体错误文字，未将其当作工具调用。
- 发布内容包括输入、最终可见回复、工具名及报错位置、生成文件和评分。未发布本机会话目录、凭据、隐式推理或原生调试日志。Luna 的 1548、3439 两条回复将临时工作区目录改为 `$WORKSPACE`，`path_masked` 为真。公开版重新计算文本长度与哈希，全部严格及宽松判分与原版一致。
- 模型生成的文字、示例联系方式、代码和网页仅作为测试数据，未经事实核实。查看文件请使用文本方式。

## 可选的重新采集

[采集入口](collect.py)复用仓库的 [DSH](../src/engine.py) 和 [Kimi Code、Codex](../src/native.py) 适配器。在 macOS 上准备已登录的相应客户端，按[环境说明](../docs/comparison-methods.md)配置。以下命令默认只列出计划，不产生请求。

```sh
python3 -B ifeval/collect.py flash --key 1548
python3 -B ifeval/collect.py kimi --all --workers 32
python3 -B ifeval/collect.py luna --all --workers 24
```

添加 `--live` 才会发起可能计费的调用，结果放在 Git 忽略的 `runs/ifeval/`，其中含本机路径。公开入口逐题保存新回复，重复运行跳过已完成题。超时后先检查原生完成状态，再手工重试未完成的题。新采集不会修改已发布数据。复算原数据无需运行此入口。

## 来源

原题及评分模块取自 [Google Research 的固定版本](https://github.com/google-research/google-research/tree/49a903f099d140bc4793760b115ded6cc2845e2b/instruction_following_eval)，保留上游版权声明及 [Apache 2.0 许可文本](LICENSE.google-research)。原论文为 Zhou 等人的 [Instruction-Following Evaluation for Large Language Models](https://arxiv.org/abs/2311.07911)。[英文分句数据](https://github.com/nltk/nltk_data/tree/gh-pages/packages/tokenizers)由准备脚本按需下载。
