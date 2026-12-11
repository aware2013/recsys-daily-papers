# 在 `recsys-daily-papers` 上建设营销发券 Uplift Auto Research

**版本：** 0.4（基于现有仓库的实现方案）
**日期：** 2026-12-11
**目标：** 保留当前每日论文日报链路，在其上增加可追溯的研究记录、uplift 基准实验、按需 GPU 执行和重要结果通知。

## 1. 结论与范围

本项目以现有 `recsys-daily-papers` 为入口和控制面继续开发，不另建一套论文抓取/日报系统。现有的 arXiv 抓取、Semantic Scholar 补充、LLM 摘要分类、Markdown 日报、GitHub Pages、飞书通知和 Bitable 同步都要保留。

**当前实现状态（2026-12-11）：** 本地 `main` 已快进到 `origin/main` 的 `118e9af`。新增了共享表示、多 treatment head 与 MIL bag-loss 原型，并扩展每日 workflow：分析最多 3 篇相关论文，生成最多 1 个受路径限制的候选代码补丁，通过语法/路径检查后开 draft PR。该工作流需部署到默认分支后才会生效。模型没有训练或 benchmark；Actions artifact 暂存研究卡 30 天。

新增能力按阶段接入：

1. 从每日检索结果中筛选营销发券、uplift 和因果推断论文，形成有原文证据的研究卡片。
2. 记录论文创新点、实验假设、历史尝试及成功/失败结果，供后续分析检索。
3. 在 MT-LIFT、Lazada Voucher 和合成数据上运行统一基准，比较固定发券比例下的策略价值。
4. 通过单独的实验任务入口将训练派发到 CPU 或远端 GPU，并归档配置、日志、指标和模型产物。
5. 继续使用现有飞书通道推送日报；增加独立的实验结果通知，不替换现有日报通知。

本项目第一阶段自动生成分析和实验提案；实验代码改动、候选晋级和论文结论保留人工审核。公开仓库只保存适合公开的代码和日报；未发表的研究想法、实验配置及内部结果放在私有存储。

## 2. 现有仓库能力

| 现有路径 | 当前职责 | 后续处理 |
|---|---|---|
| `.github/workflows/daily-papers.yml` | 每日定时和手动触发；安装 Python 依赖；运行日报；提交 `papers/`、`data/`、`docs/` | 保留现有触发、产物和提交范围；不让实验通知覆盖日报通知 |
| `src/main.py` | 编排抓取、去重、引用补充、LLM 处理、分桶排序、日报生成、飞书和 Bitable 同步 | 保持现有主流程稳定；新增的深度研究由单独阶段和开关控制 |
| `src/fetcher/` | arXiv 和 Semantic Scholar 数据获取 | 复用现有抓取和引用补充，不重复造抓取器 |
| `src/processor/filter.py` | 去重和已处理论文状态 | 继续用于日报去重；研究分析状态另行记录，避免将“日报处理过”误当成“深度研究过” |
| `src/processor/llm_processor.py` | 基于标题和摘要生成中文标题、摘要、分类、亮点和评分；当前使用 DeepSeek，失败后关键词降级 | 日报轻量分析保留；深度研究采用独立 prompt/服务，加入原文证据和不确定性字段 |
| `src/processor/ranker.py`、`src/config.py` | 论文打分、推荐/营销增长分类、检索词和主题配置 | 复用已有优惠券、定价、uplift、treatment effect 关键词并补充必要词项 |
| `src/models.py` | 日报使用的 `Paper` 和 `DailyDigest` dataclass | 保持日报数据模型稳定；研究卡片、实验提案和运行记录用独立结构 |
| `src/output/markdown_generator.py` | 生成每日 Markdown 和索引 | 保留现有日报格式；研究结果只按审批规则选择性输出 |
| `src/output/feishu_notifier.py` | 现有每日飞书通知 | 保持日报发送入口；新增实验事件通知函数或适配器 |
| `src/output/feishu_bitable.py` | 现有 Bitable 同步 | 保留现有字段同步；是否扩展实验表单独评估 |
| `papers/`、`docs/`、`data/` | 公开日报、站点索引和去重数据 | 继续承担当前公开输出；不放未发表的实验想法、内部结果或模型权重 |

### 2.1 开发前需要处理的仓库状态

- 本机克隆目前在 `main`，HEAD 为 `adb867e`，工作区干净；线上 `main` 已继续产生日报更新。开始代码改动前，应先确认远程分支并快进到最新 `origin/main`，避免基于旧快照开发。
- README 仍提到 Gemini 和北京时间 9:00；当前工作流注入 DeepSeek 与飞书/多维表格 secrets，cron 为 `0 23 * * *`（北京时间 7:00 触发，注释说明预留排队时间）。先把 README 的模型、配置项和触发时间说明与实际工作流对齐。
- 当前 workflow 只自动暂存 `papers/`、`data/`、`docs/`。本方案放在 `planning/`，避免日报任务把计划文档自动加入公开提交；若将来人工提交到公开仓库，文档内容仍会对外公开。

## 3. 目标架构

```mermaid
flowchart TD
    A[现有 daily-papers.yml] --> B[src/main.py 现有日报流程]
    B --> C[Markdown / Pages / 飞书 / Bitable]
    B --> D[营销与 uplift 论文候选]
    D --> E[深度论文分析与证据卡]
    E --> F[历史研究记录检索]
    F --> G[实验提案]
    G --> H{人工批准}
    H -->|待补充/拒绝| I[研究记录归档]
    H -->|批准| J[CPU 冒烟与 benchmark]
    J --> K[独立实验任务入口]
    K --> L[远端 GPU worker 或可用的自托管 GPU]
    L --> M[策略评估 / 置信区间 / 图表]
    M --> N[私有运行记录和产物存储]
    M --> O[飞书重要结果通知]
```

### 3.1 代码布局建议

在现有仓库增量添加、保持训练依赖隔离：

```text
.github/workflows/
  daily-papers.yml                 # 保持现有日报
  uplift-experiment.yml            # 新增：手动/批准后派发实验
src/
  research/                        # 论文卡、提案状态、历史记录检索接口
  output/                          # 复用 Feishu notifier，增加实验结果事件
experiments/
  uplift/
    README.md                      # 环境、数据适配和复现实验说明
    requirements.txt               # 单独依赖，避免污染日报运行环境
    configs/                       # 可公开的通用配置模板，不放密钥
    data_adapters/                 # MT-LIFT、Lazada、synthetic
    models/                        # baseline 和候选模型接口
    evaluation/                    # IPS/DR、策略价值、Qini/AUUC、bootstrap
planning/
  uplift-auto-research-implementation-plan.md
```

训练权重、数据集原件、完整日志和未发表的研究记录不放进公共仓库。代码依赖可放仓库；运行配置模板可公开；具体运行记录和模型产物写入可持久化的私有存储。

## 4. 论文筛选、深度分析与研究记忆

### 4.1 复用日报，不拖慢日报

- 现有日报仍按当前频率运行，保留原有输出、飞书通知和 Bitable 同步。
- 先复用 `src/config.py` 现有营销增长和 uplift 检索词，再对营销增长桶中的论文做相关性排序。
- 每日摘要继续使用现有标题/摘要级 LLM 处理。只对高相关候选触发全文下载和深度分析，控制 API 调用、运行时长和失败影响。
- 深度分析异常时标记为待重试/需人工处理，不阻断当天日报生成。

### 4.2 深度论文卡片

每张卡片用稳定 `paper_id`（优先 arXiv ID）记录：

- 研究问题、方法结构、关键模块和与已有方法的差别；
- 原文证据位置（章节、页码、公式、表格或图），并区分作者声称与系统推断；
- 数据集、treatment、outcome、对照方法、评估指标和关键结果；
- 适用的发券任务、数据前提、计算成本、局限和复现代码链接；
- 本项目与历史论文/实验的相似点、差异点和引用关系。

日报中的摘要、评分仍可保留；它们不自动等同于对论文方法和实验结果的完整复核。

### 4.3 实验提案与历史记录

关键对象及关联关系：

```text
paper_id → idea_id → experiment_id → code_commit → run_id → result_record
```

每个 `idea_id` 记录：可证伪假设、改动模块、预期改善指标、对照/消融、数据适配性、预算、资源估算和停止条件。每次 `run_id` 记录实际代码版本、数据版本、切分、配置、随机种子、硬件、指标、置信区间、日志和失败原因。失败、负增益和不显著结果也要保留，供下次检索，不能只存成功案例。

研究记忆检索从关键词和结构化条件开始（任务、模型组件、treatment 结构、数据集、指标、结果状态）；记录积累后再引入向量检索。历史结果需要回链到来源论文和原始 run manifest。

## 5. 数据集、模型和评估

### 5.1 数据集

- **MT-LIFT：** 主多 treatment 发券基准，使用 click 作为漏斗辅助 outcome，conversion 作为主要 outcome。开始训练前核实 treatment 编码、control arm、各臂分配概率、样本单位和许可证。
- **Lazada Voucher：** 外部二元 treatment 验证；生产 targeting 的训练集用于拟合时需标注分配偏差，策略评估使用官方随机测试集。
- **合成数据：** 用于 ground-truth CATE 已知时验证 PEHE/ATE 误差和策略值实现。

数据版本、文件哈希、许可证和预处理都写入运行元数据。公开数据下载后放到持久化缓存/云存储，避免每个 GPU 任务重复下载。

### 5.2 初始基线

先实现简单、可复现、能解释的基线：

1. 不发券、预算内随机发券、按响应倾向排序；
2. S/T/X learner、DR-learner 等二元 treatment uplift 方法；
3. MT-LIFT 上适配多 treatment 的策略模型，显式支持 control 和券臂选择；
4. 基线稳定后再接入论文深度模型和较大网络。

同一比较中保持相同特征、训练数据、调参资源、测试样本和发券约束。二元 uplift 工具不能未经适配直接充当多 treatment 策略基线。

### 5.3 主指标

第一阶段把预算定义为**允许触达/发券的用户比例或人数**，例如锁定的预算档位 (B)。它不代表金额预算，因为当前公开 schema 未提供完整券成本、核销补贴和毛利。

主指标为固定 (B) 下相对同预算 base 的策略价值增量：

\[
\Delta V(B)=\widehat V(\pi_{model},B)-\widehat V(\pi_{base},B)
\]

在随机留出集上用已知 assignment propensity 的 IPS/DR 估计；base 至少包含同预算随机发券，补充响应倾向策略和传统 uplift 模型。报告每 1 万名用户的预期转化数、增量和 95% 配对 bootstrap 置信区间。Qini、AUUC、uplift@k 为辅助排序指标；合成数据补充 PEHE/ATE 误差。

从训练数据划出验证集用于日常选模，官方随机测试集封存用于冻结候选后的最终报告。自动研究循环不得根据最终测试集结果继续调参。

## 6. 实验执行、GPU 和产物

### 6.1 实验生命周期

```text
提案 → 人工批准 → experiment.yaml → CPU 数据/配置检查 → 任务排队
→ GPU 训练 → 离线评估 → 私有归档 → 通知 → 人工审核/晋级
```

第一阶段使用独立 `uplift-experiment.yml` 的 `workflow_dispatch` 或受控 dispatch 触发；不在每日论文 workflow 中自动启动训练。实验任务以 `experiment_id` 为输入，训练依赖放在 `experiments/uplift` 环境中，避免把 PyTorch/因果模型依赖加进日报安装步骤。

### 6.2 GPU 派发

GitHub Actions 可以处理 CPU 检索、候选筛选和任务编排；训练由外部 GPU worker 执行。初期可人工启动 GPU 任务；后续二选一接入：

- 有常驻资源时使用带 GPU 标签的自托管 runner；
- 按需租卡时使用云厂商任务 API/CLI 创建、监控和释放实例。

实施前需确认供应商 API、卡不可用时的排队/重试、持久化数据挂载、checkpoint 上传和费用上限。GitHub Actions 本身不会替项目租用 GPU。

### 6.3 运行记录与存储

`experiment.yaml`/`run_manifest.json` 至少记录：`paper_id`、`idea_id`、`experiment_id`、Git commit、数据版本与 hash、切分、propensity、模型/基线、预算、随机种子、软件版本、硬件、运行时间、主要/辅助指标、置信区间、日志地址、checkpoint 地址和退出状态。

公共仓库仅保存通用代码、配置样例及明确批准公开的报告。数据集原件、模型权重、私有 bucket、未发表想法和全部内部运行记录放在持久化私有存储。每日 workflow 当前只暂存 `papers/`、`data/`、`docs/`；新增研究记录目录不得被默认加入其自动提交列表。

## 7. 飞书通知与既有日报兼容

- 不删除、不替换 `src/output/feishu_notifier.py` 中的日报发送入口，也不改变 `src/main.py` 当前日报成功后发飞书和同步 Bitable 的行为。
- 新增独立实验结果通知，例如 `send_experiment_notification(result)`；使用独立事件类型、去重 ID、有限重试和链接，不影响日报发送失败/成功状态。
- 每日论文日报继续按原计划推送。研究提案可合并成一条研究摘要，避免和日报重复刷屏。
- GPU 失败、排队超时和费用触顶时通知；模型只有在验证集超过预设收益门槛并通过 guardrail 后才发“候选收益”提醒。
- 通知标明评估集状态：“验证集候选”或“封存测试集结果”。验证集提升不宣称已证明最终收益。
- 飞书消息只包含摘要和私有报告链接，不放 API key、数据文件或模型权重；Webhook 仍由 GitHub Secrets/私有密钥服务提供。

## 8. 自动化边界与安全

- arXiv 文本、论文仓库和 LLM 输出均作为待验证输入；第一版不执行论文仓库里的任意代码。
- 自动改动只在候选分支/PR 或隔离运行环境内产生，不直接覆盖 `main` 的日报主流程。
- GPU worker 不挂载日报密钥；实验提交与模型产物权限最小化，设定单次时长、每日任务数和月度成本上限。
- 公开日报与私有研究日志分开存储。若以后决定公开某次实验，再通过明确审阅把批准的报告复制到公开 `papers/` 或站点内容。
- 论文初稿中的数字必须能追溯到 run manifest；最终的创新性、实现忠实度、统计结论、引用和公开内容由人审核。

## 9. 分阶段实施与验收

| 阶段 | 实施内容 | 验收标准 |
|---|---|---|
| 0. 同步与基线 | **部分完成**：快进本机 `main` 到远端最新；更新 README 的 API/时间说明 | 本机代码与 `origin/main` 的 `118e9af` 对齐；日报 workflow 暂存范围仍为 `papers/`、`data/`、`docs/`；本计划位于 `planning/`，不会进入每日自动提交路径。Secrets 的实际值不读取、不写入文档 |
| 1. 论文研究卡与候选改动 | **原型已实现**：从当日抓取结果筛 uplift 论文，优先分析 arXiv HTML；研究卡记录证据，最多生成一个模型补丁并走 draft PR | 部署后通过 GitHub Actions 首次运行核验运行时长/API 用量、artifact 和 PR 权限；日报分析失败不会阻断日报；代码范围受限、附论文证据，不自动合并 |
| 2. 私有研究记录 | 建立 paper/idea/experiment/run 关系、历史结果检索和日报摘要 | 可从一次 run 回溯到论文、提案、commit、数据版本和评估报告；私有内容不进入公开自动提交 |
| 3. 离线 benchmark | 建数据适配器、策略价值估计器、固定 baselines、配对 CI 和报告 | MT-LIFT 主实验与 Lazada 外部评估可复现；测试集封存；增量转化和置信区间可追溯 |
| 4. GPU worker | 加实验 dispatch、排队、checkpoint/产物上传、费用/失败处理 | 一个已批准实验可以从配置完整跑到私有归档；GPU 不可用时不会无限重试 |
| 5. 通知闭环 | 扩展 Feishu notifier，推送日报以外的候选/失败/最终审核事件 | 原日报通知不回归；关键实验事件去重；消息区分验证集和最终测试集 |
| 6. 限定自动改模 | 当前先建立模型扩展接口；后续仅对受控模型接口生成候选变更和实验配置 | 有原文证据、假设、对照、预算和失败判据；晋级需审核；论文草稿指标均可回溯 |

## 10. 主要风险与待配置项

| 项目 | 风险/待配置 | 处理方式 |
|---|---|---|
| 本地与线上版本 | 已处理：本地已快进到 `origin/main` 的 `118e9af` | 后续开发在该版本基础上继续 |
| README 配置 | 已处理：README 的 LLM 服务、cron 时间和 Secret 名称已与当前 workflow 对齐 | 后续有配置变更时同步更新 README；暂时不需要 `.env.example` |
| 公开仓库 | 自动提交可能把研究材料暴露到公开 GitHub Pages | 私有记录放独立存储；工作流只暂存明确允许公开的目录 |
| 预算口径 | treatment 数量预算不等于货币预算/ROI | 主结论限于固定发券比例的转化价值；补齐券成本后再研究利润目标 |
| 数据有效性 | treatment 映射、propensity、样本单位可能影响估计 | 开始 benchmark 前形成数据字典和适配器校验记录 |
| GPU 资源 | 服务商 API、卡库存、持久化盘和费用策略尚未定 | 先人工跑单任务，再决定自托管 runner 或按需 API |
| 论文自动化 | LLM 可能误读方法、指标或引用；当前研究卡只保留 Actions artifact 30 天 | 卡片保留原文引用；自动改动仅开 draft PR；后续接私有长期存储和历史检索；人工审核后才合并 |

## 11. 首个可交付版本

首个 MVP 聚焦“保留日报 + 研究记录 + 一个可复现离线基准”，暂不自动修改模型和自动租 GPU：

1. **已完成基础同步**：本机仓库快进到线上 `main`，并按现状更新 README；后续实现仍需记录兼容性检查。
2. 现有日报流程保持原样；增加营销 uplift 论文卡片与私有研究日志入口。
3. 完成 MT-LIFT 的一个固定预算档位、一个基线和策略价值/置信区间评估；再接入更多预算和模型。
4. 运行记录保存 commit、配置、数据版本、日志和结果；私有记录不会被日报 workflow 推到公开路径。
5. 日报飞书推送照常；实验结果通知单独触发，并能点击回到私有记录。

当 MVP 稳定后，再增加 Lazada、合成数据、GPU 自动派发和受控模型改造。

## 参考资料

- [线上项目仓库](https://github.com/aware2013/recsys-daily-papers)
- [每日工作流](https://github.com/aware2013/recsys-daily-papers/blob/main/.github/workflows/daily-papers.yml)
- [日报编排入口](https://github.com/aware2013/recsys-daily-papers/blob/main/src/main.py)
- [论文数据模型](https://github.com/aware2013/recsys-daily-papers/blob/main/src/models.py)
- [MT-LIFT 数据集说明](https://github.com/MTDJDSP/MT-LIFT)
- [Lazada 随机测试集说明](https://www.uplift-modeling.com/en/latest/tutorials/lazada-vouchers-data-analysis.html)
- [Doubly Robust Policy Evaluation and Learning](https://arxiv.org/abs/1103.4601)
- [GitHub Actions GPU 自托管 runner](https://docs.github.com/en/actions/how-tos/write-workflows/choose-where-workflows-run/choose-the-runner-for-a-job)
