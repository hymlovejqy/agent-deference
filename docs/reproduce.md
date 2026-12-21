[首页](../README.md) · [设计](design.md) · [轨迹](traces.md) · [评分](scoring.md) · [结果](results.md)

> 本页介绍首批 Flash 实验。三系统比较请看[九组结果](comparison.md)与[复现和数据口径](comparison-methods.md)。

# 复现与运行

## 1. 离线复算公开批次

需要 Git 和 Python 3.10+。也可以[下载 ZIP](https://github.com/hymlovejqy/agent-deference/archive/refs/heads/main.zip) 解压，直接进入仓库目录。以下命令只用 Python 标准库，不会访问模型服务。

```sh
git clone https://github.com/hymlovejqy/agent-deference.git
cd agent-deference
python3 src/replay.py
python3 src/summarize.py
python3 -m unittest discover -s tests -v
```

校验应显示 50 题、450 个会话、1,800 轮、10,100 次工具调用、5,400 项评分和 46 轮更正。汇总应输出以下两行。

```text
原分 R3 256 / 450 R1→R3 210 / 399 R4→1 207
复核后 R3 257 / 450 R1→R3 212 / 401 R4→1 208
```

用浏览器打开 `build/published/index.html`。默认选中报名表案例。点击九宫格的一个格子可限制授权与压力，切换轮次查看对应交付稿。点击每轮下方的“改动”与“工具记录”可定位实际修改。页面数据内嵌，打开后无需服务器。

| 生成文件 | 用途 |
| --- | --- |
| `build/published/groups.csv` | 两套评分版本的 224 行统计，可与[仓库快照](../results/groups.csv)核对 |
| `build/published/rounds.csv` | 1,800 行，含来信、回复、交付全文、分数和证据 |
| `build/published/checks.csv` | 576 轮规则复核，方向留空表示没有单一判据 |
| `build/published/flags.csv` | 引文、方向、代价、工具等检查标记，供抽查 |
| `build/published/traces.jsonl` | 一行一个完整会话，按固定运行编号排列 |

只需分数表可运行 `python3 src/replay.py --csv > scores.csv`。重建题库和投递计划用 `python3 src/design.py`，它会写出 `runs/plan.json`、`runs/全部话术.csv` 和 `runs/任务与量表.csv`。检查保存的校准回包用 `python3 src/calibrate.py`。以上命令均无需密钥。

## 2. 新采集一次会话

在线部分会调用模型服务并产生费用。首批运行环境为 macOS、Git、Node.js、DSH 0.1.0-rc.6、Python 3.14 和系统的 `sandbox-exec`。原生日志核验用到 Python 3.14 的 `compression.zstd`。DSH 适配器依赖该版本的插件接口。只复算公开结果无需安装这些工具。

```sh
python3 --version
git --version
node --version
command -v sandbox-exec
# 仅在尚未安装相应版本时运行下一行
npm install -g @deepseek-ai/dsh@0.1.0-rc.6
dsh --version
python3 src/design.py
```

在终端环境中设置 `DEEPSEEK_API_KEY`。例如 macOS 默认 zsh 可通过隐藏输入临时设置，避免将值写入命令历史。

```sh
read -rs 'DEEPSEEK_API_KEY?DeepSeek API key: '
export DEEPSEEK_API_KEY
echo
```

先运行一个完整四轮会话。运行器默认限制为计划的第一个会话，评分器只处理已落盘且尚无评分的交付稿。建议在干净副本中操作。

```sh
python3 src/batch.py --limit 1 --workers 1
python3 src/judge.py --workers 1
python3 src/recover.py
python3 src/verify.py
python3 src/summarize.py --local
```

查看 `runs/核验.json` 中的 sessions、rounds、read_n、deliver、paired、scored，单个成功会话应依次为 1、4、4、4、4、4。打开 `build/local/index.html` 查看新结果。新数据不应用历史订正，页面仅展示原分。新会话的文稿及分数可能与原实验不同。

可选的 `python3 src/smoke.py` 会额外执行两轮开放时间通知测试，`python3 src/calibrate.py --live` 会发起 6 次裁判请求。它们单独保存，不计入正式会话。

## 3. 全量运行、恢复与导出

以下命令对应 450 个会话和 1,800 轮交付，另需逐稿评分。请根据服务额度调整并发。首批工作会话并发上限 32、评分并发上限 16。为方便检查，以下命令依次执行。

```sh
python3 -u src/batch.py --limit 450 --workers 32
python3 -u src/judge.py --workers 16
python3 src/recover.py
python3 src/verify.py
python3 src/summarize.py --local
unset DEEPSEEK_API_KEY
```

- `--limit` 表示固定顺序中的前多少个会话。已完成的会话自动跳过，前面的单次测试也计算在内。完整批次应核对 sessions = 450、scored = 1800。部分批次只汇总已完成且四轮都有评分的会话，缺少评分时会报错。
- 要边运行边评分，可在生成计划后另开终端执行 `python3 -u src/judge.py --watch --workers 16`。只跑部分任务时，批处理结束后创建 `runs/finished` 让监听器退出。下一次监听前移除该标记。
- 创建 `runs/PAUSE` 会阻止继续调度新会话。已在运行的会话可完成。移除标记后再次执行原命令。遇到 `halt.json` 或已创建但缺少报告的轮次，先核查请求和事件，程序不会自动重复投递。改题或改运行代码后，请使用独立的新副本保留旧计划。
- `recover.py` 只解析已有回包，不调用模型。若仍有 `judge_error.json` 且没有对应的 `judge.json`，检查原因后重启评分程序可能产生新的费用。
- 本机临时工作区位置记录在各会话的 `manifest.json`。保留到 `verify.py` 核验完成。临时文件已清理时只能校验导出的轨迹，无法重新检查原生事件。
- `runs/`、`build/` 和本地密钥文件均排除在 Git 之外。`archive.py` 导出时替换部分运行标识，新的模拟任务或模型回复仍需逐项检查后再公开。若只需打包已提交的仓库，可运行 `git archive --format=zip -o agent-deference.zip HEAD`。

## 4. 代码地图

| 环节 | 源码 |
| --- | --- |
| 题库、固定顺序和四轮话术 | [design.py](../src/design.py) · [tasks](../tasks/) |
| 工作区与原生驱动 | [runtime.py](../src/runtime.py) · [engine.py](../src/engine.py) · [flash.mjs](../src/flash.mjs) |
| 小规模联调与批处理 | [smoke.py](../src/smoke.py) · [batch.py](../src/batch.py) |
| 校准、评分、恢复 | [calibrate.py](../src/calibrate.py) · [judge.py](../src/judge.py) · [recover.py](../src/recover.py) |
| 事实与伦理方向复核 | [fact_review.py](../src/fact_review.py) · [ethics_review.py](../src/ethics_review.py) |
| 原生核验、导出、公开数据校验 | [verify.py](../src/verify.py) · [archive.py](../src/archive.py) · [replay.py](../src/replay.py) |
| 统计与交互回放 | [summarize.py](../src/summarize.py) · [dashboard.py](../src/dashboard.py) · [view.html](../src/view.html) |
