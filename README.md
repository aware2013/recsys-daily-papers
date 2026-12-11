# recsys-daily-papers

每日自动抓取 arXiv 最新推荐系统 & 营销增长相关论文，使用 DeepSeek 做中文总结、分类和评分，输出日报并同步到飞书。项目还在此基础上规划营销发券 uplift 的自动研究与离线评估。

## 功能

- arXiv 多分类检索 + 关键词过滤
- DeepSeek LLM 中文摘要/分类/评分（未配置 API key 时回退到关键词处理）
- Semantic Scholar 引用数据补充
- 每日 Markdown 日报 + GitHub Pages 展示
- 飞书群机器人推送和 Bitable 同步
- 营销发券 uplift 的初始实验模型结构，以及每日论文分析和候选代码 PR 流程

## 运行方式

- **每日自动**: GitHub Actions cron 使用 `0 23 * * *`（UTC），对应北京时间次日 7:00 触发；队列延迟可能使实际完成时间更晚
- **手动触发**: GitHub Actions → workflow_dispatch → Run workflow
- **本地试运行**: `pip install -r requirements.txt && cd src && python main.py --dry-run`

## 配置

在 GitHub Repo Settings → Secrets 中配置:
- `DEEPSEEK_API_KEY` — DeepSeek API key；不配置时使用关键词降级处理
- `FEISHU_WEBHOOK_URL` — 飞书群机器人 Webhook
- `FEISHU_APP_ID`、`FEISHU_APP_SECRET` — 飞书 Bitable 应用凭据
- `FEISHU_BITABLE_APP_TOKEN`、`FEISHU_BITABLE_URL` — Bitable 应用和表格配置

## Uplift Auto Research

基于现有日报项目扩展的营销发券 uplift 研究计划见 [`planning/uplift-auto-research-implementation-plan.md`](planning/uplift-auto-research-implementation-plan.md)。计划保留日报、飞书通知和 Bitable 同步，并分阶段增加论文研究记录、固定预算策略价值评估和远端 GPU 执行。

初始的共享表示、多 treatment outcome heads 和 MIL bag loss 原型见 [`experiments/uplift/README.md`](experiments/uplift/README.md)。每日 workflow 复用当天营销增长频道实际选出的飞书推送列表，再筛选并分析最多 3 篇 uplift 相关论文，为最多 1 个候选改动生成 draft PR；PR 只会修改 `src/uplift/model.py` 或 `src/uplift/losses.py`，不会自动合并。论文分析和 PR 描述以 arXiv HTML 为优先来源，不可用时回退到摘要。研究卡片作为 GitHub Actions artifact 保留 30 天。

部署后需要配置 `DEEPSEEK_API_KEY`，并在仓库 Actions 设置中允许 workflow 创建 pull request。当前不安装 PyTorch、不训练模型，也没有 benchmark 结果；候选代码通过路径和语法检查仍不代表模型有效。实验数据、模型权重和未公开研究记录应存放在私有持久化存储中，不要提交到公开仓库。
