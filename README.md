# AI 自动代码审查 Agent

当开发者向 GitLab 或 GitHub 提交 Merge Request / Pull Request 时，本服务自动：

1. 接收 Webhook 事件
2. 通过 API 获取代码 diff
3. 调用 AI 模型进行代码审查
4. 将审查评论发布到 MR/PR 对应代码行
5. 通过飞书机器人推送 MR 通知（创建、审查开始、审查完成）

## 架构流程

```
开发者提交 MR
    ↓
GitLab/GitHub Webhook
    ↓
Agent 服务接收事件
    ↓
获取 diff → AI 审查 → 解析结果
    ↓                    ↓
发布行级评论到 MR      飞书通知
```

## 文档

- [部署文档](docs/DEPLOY.md) — 本地、Docker、Nginx + HTTPS、systemd 完整部署指南

## 快速开始

### 1. 安装依赖

```bash
cd code-review
python -m venv .venv

# Windows
.venv\Scripts\activate

# Linux/macOS
source .venv/bin/activate

pip install -r requirements.txt
```

### 2. 配置环境变量

```bash
cp .env.example .env
# 编辑 .env 填入你的配置
```

| 变量 | 说明 |
|------|------|
| `GITLAB_URL` | GitLab 地址，自建实例填内网地址 |
| `GITLAB_TOKEN` | GitLab Personal Access Token，需 `api` 权限 |
| `GITHUB_TOKEN` | GitHub PAT，需 `repo` 权限 |
| `AI_API_KEY` | DeepSeek API Key（[平台获取](https://platform.deepseek.com/)） |
| `AI_API_BASE` | 默认 `https://api.deepseek.com/v1` |
| `AI_MODEL` | `deepseek-chat`（默认）或 `deepseek-reasoner` |
| `FEISHU_WEBHOOK_URL` | 飞书群机器人 Webhook 地址 |
| `WEBHOOK_SECRET` | Webhook 验证密钥（可选但建议配置） |

### 3. 启动服务

```bash
python run.py
```

服务默认运行在 `http://0.0.0.0:8000`。

健康检查：`GET /health`

### 4. 配置 Webhook

#### GitLab

1. 进入项目 → **Settings** → **Webhooks**
2. URL: `https://你的域名/webhook/gitlab`
3. Secret token: 与 `.env` 中 `WEBHOOK_SECRET` 一致
4. 勾选 **Merge request events**
5. 保存

#### GitHub

1. 进入仓库 → **Settings** → **Webhooks** → **Add webhook**
2. Payload URL: `https://你的域名/webhook/github`
3. Content type: `application/json`
4. Secret: 与 `.env` 中 `WEBHOOK_SECRET` 一致
5. 勾选 **Pull requests**
6. 保存

### 5. 配置飞书机器人

1. 在飞书群中添加「自定义机器人」
2. 复制 Webhook 地址到 `FEISHU_WEBHOOK_URL`
3. 机器人会收到：MR 创建、审查开始、审查完成 三条通知

## 部署

详见 **[部署文档](docs/DEPLOY.md)**，支持以下方式：

| 方式 | 适用场景 |
|------|----------|
| 本地运行 + ngrok | 开发调试 |
| Docker | 测试 / 生产 |
| Nginx + HTTPS | 正式生产 |
| systemd | 无 Docker 的 Linux 服务器 |

快速 Docker 启动：

```bash
docker build -t ai-code-review .
docker run -d --name code-review --restart unless-stopped -p 8000:8000 --env-file .env ai-code-review
```

## API 端点

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/health` | 健康检查 |
| POST | `/webhook/gitlab` | GitLab MR Webhook |
| POST | `/webhook/github` | GitHub PR Webhook |

## 触发条件

- **GitLab**: MR 的 `open` / `update` / `reopen` 且状态为 `opened`
- **GitHub**: PR 的 `opened` / `synchronize` / `reopened` 且状态为 `open`

MR 每次 push 更新也会重新触发审查。

## 项目结构

```
code-review/
├── app/
│   ├── main.py              # FastAPI 入口
│   ├── config.py            # 配置
│   ├── models.py            # 数据模型与 AI 提示词
│   ├── routes/
│   │   └── webhook.py       # Webhook 路由
│   └── services/
│       ├── ai_reviewer.py   # AI 审查
│       ├── feishu.py        # 飞书通知
│       ├── gitlab.py        # GitLab API
│       ├── github.py        # GitHub API
│       └── review.py        # 审查编排
├── docs/
│   └── DEPLOY.md            # 部署文档
├── requirements.txt
├── .env.example
├── Dockerfile
└── run.py
```

## Token 权限说明

### GitLab Token
- `api` - 读写 MR、发布评论

### GitHub Token
- `repo` - 读取 PR diff、发布 Review

## 注意事项

- 大型 diff 会自动截断（默认 80000 字符），可在 `MAX_DIFF_CHARS` 调整
- AI 行号可能与实际 diff 不完全匹配，不匹配时会降级为 MR 普通评论
- 建议使用支持 JSON 输出的模型以获得更稳定的解析结果
