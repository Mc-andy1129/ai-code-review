# 部署文档

本文档说明如何将 AI 自动代码审查服务部署到开发、测试及生产环境。

## 目录

- [部署架构](#部署架构)
- [前置条件](#前置条件)
- [环境变量配置](#环境变量配置)
- [方式一：本地开发部署](#方式一本地开发部署)
- [方式二：Docker 部署](#方式二docker-部署)
- [方式三：生产环境（Nginx + HTTPS）](#方式三生产环境nginx--https)
- [方式四：systemd 开机自启](#方式四systemd-开机自启)
- [配置 Webhook](#配置-webhook)
- [配置飞书机器人](#配置飞书机器人)
- [验证部署](#验证部署)
- [常见问题](#常见问题)

---

## 部署架构

```
开发者提交 MR/PR
        ↓
GitLab / GitHub Webhook (HTTPS)
        ↓
Nginx 反向代理 (可选，生产推荐)
        ↓
AI Code Review Agent (:8000)
        ↓
    ┌───┴───┐
    ↓       ↓
GitLab/   DeepSeek
GitHub    API
API       ↓
    ↓   飞书通知
发布行级评论
```

**关键要求**：GitLab / GitHub Webhook 必须能通过 **HTTPS** 公网访问你的服务地址。

---

## 前置条件

| 组件 | 要求 |
|------|------|
| 服务器 | Linux（推荐）或 Windows，1 核 1G 内存即可 |
| Python | 3.10+（非 Docker 部署时） |
| Docker | 20.10+（Docker 部署时） |
| 域名 + SSL | 生产环境推荐，可用 Let's Encrypt 免费证书 |
| 网络 | 服务器能访问 GitLab/GitHub API、DeepSeek API、飞书 API |

### 需要提前申请的凭证

1. **GitLab Personal Access Token**（使用 GitLab 时）
   - 权限：`api`
   - 路径：GitLab → User Settings → Access Tokens

2. **GitHub Personal Access Token**（使用 GitHub 时）
   - 权限：`repo`
   - 路径：GitHub → Settings → Developer settings → Personal access tokens

3. **DeepSeek API Key**
   - 获取地址：https://platform.deepseek.com/

4. **飞书群机器人 Webhook**
   - 路径：飞书群 → 设置 → 群机器人 → 添加机器人 → 自定义机器人

---

## 环境变量配置

复制示例配置并编辑：

```bash
cp .env.example .env
```

### 必填项

```env
# Webhook 校验密钥（自定义，需与 GitLab/GitHub 配置一致）
WEBHOOK_SECRET=your-random-secret-string

# DeepSeek
AI_API_KEY=sk-xxxxxxxxxxxxxxxx
AI_API_BASE=https://api.deepseek.com/v1
AI_MODEL=deepseek-chat

# 飞书
FEISHU_WEBHOOK_URL=https://open.feishu.cn/open-apis/bot/v2/hook/xxxxxxxx
```

### 按平台选填

```env
# GitLab
GITLAB_URL=https://gitlab.com          # 自建 GitLab 填内网地址
GITLAB_TOKEN=glpat-xxxxxxxx

# GitHub
GITHUB_TOKEN=ghp_xxxxxxxx
```

### 可选项

```env
HOST=0.0.0.0
PORT=8000
MAX_DIFF_CHARS=80000    # diff 最大字符数，超出会截断
REVIEW_LANGUAGE=zh      # 审查报告语言：zh | en
```

### 环境变量说明

| 变量 | 必填 | 说明 |
|------|------|------|
| `WEBHOOK_SECRET` | 建议 | Webhook 签名验证密钥 |
| `GITLAB_URL` | GitLab 时 | GitLab 实例地址 |
| `GITLAB_TOKEN` | GitLab 时 | 需 `api` 权限 |
| `GITHUB_TOKEN` | GitHub 时 | 需 `repo` 权限 |
| `AI_API_KEY` | 是 | DeepSeek API Key |
| `AI_API_BASE` | 否 | 默认 `https://api.deepseek.com/v1` |
| `AI_MODEL` | 否 | 默认 `deepseek-chat`，可选 `deepseek-reasoner` |
| `FEISHU_WEBHOOK_URL` | 建议 | 飞书机器人 Webhook |
| `MAX_DIFF_CHARS` | 否 | 默认 80000 |
| `REVIEW_LANGUAGE` | 否 | 默认 `zh` |

---

## 方式一：本地开发部署

适用于本地调试，需配合 ngrok 等工具暴露公网地址。

### Windows

```powershell
cd code-review
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
# 编辑 .env 填入配置
python run.py
```

### Linux / macOS

```bash
cd code-review
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# 编辑 .env 填入配置
python run.py
```

### 验证

```bash
curl http://localhost:8000/health
# 期望返回: {"status":"ok","platform":"gitlab"}
```

### 暴露到公网（本地调试）

GitLab/GitHub Webhook 无法访问 `localhost`，需用隧道工具：

**ngrok：**

```bash
ngrok http 8000
```

将输出的 `https://xxxx.ngrok-free.app` 用于 Webhook 配置：

- GitLab：`https://xxxx.ngrok-free.app/webhook/gitlab`
- GitHub：`https://xxxx.ngrok-free.app/webhook/github`

**cloudflared：**

```bash
cloudflared tunnel --url http://localhost:8000
```

---

## 方式二：Docker 部署

推荐用于测试及生产环境。

### 构建并启动

```bash
cd code-review

# 构建镜像
docker build -t ai-code-review .

# 启动容器
docker run -d \
  --name code-review \
  --restart unless-stopped \
  -p 8000:8000 \
  --env-file .env \
  ai-code-review
```

### Windows PowerShell

```powershell
docker build -t ai-code-review .
docker run -d --name code-review --restart unless-stopped -p 8000:8000 --env-file .env ai-code-review
```

### 常用运维命令

```bash
# 查看日志
docker logs -f code-review

# 重启
docker restart code-review

# 停止并删除
docker stop code-review && docker rm code-review

# 更新部署（代码变更后）
docker build -t ai-code-review .
docker stop code-review && docker rm code-review
docker run -d --name code-review --restart unless-stopped -p 8000:8000 --env-file .env ai-code-review
```

### 验证

```bash
curl http://localhost:8000/health
```

---

## 方式三：生产环境（Nginx + HTTPS）

生产环境推荐架构：

```
Internet → Nginx (443/HTTPS) → Docker (127.0.0.1:8000)
```

### 1. 启动 Docker 容器

```bash
docker run -d \
  --name code-review \
  --restart unless-stopped \
  -p 127.0.0.1:8000:8000 \
  --env-file /opt/code-review/.env \
  ai-code-review
```

> 绑定 `127.0.0.1:8000`，仅允许本机 Nginx 访问，不直接暴露 8000 端口。

### 2. 安装 Nginx

```bash
# Ubuntu/Debian
sudo apt update && sudo apt install -y nginx

# CentOS/RHEL
sudo yum install -y nginx
```

### 3. Nginx 配置

创建 `/etc/nginx/sites-available/code-review`（或 `/etc/nginx/conf.d/code-review.conf`）：

```nginx
server {
    listen 80;
    server_name review.yourdomain.com;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl http2;
    server_name review.yourdomain.com;

    ssl_certificate     /etc/letsencrypt/live/review.yourdomain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/review.yourdomain.com/privkey.pem;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        # AI 审查可能耗时较长
        proxy_connect_timeout 60s;
        proxy_send_timeout 300s;
        proxy_read_timeout 300s;
    }
}
```

启用配置并重载：

```bash
sudo ln -s /etc/nginx/sites-available/code-review /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

### 4. 申请 SSL 证书（Let's Encrypt）

```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d review.yourdomain.com
```

证书会自动续期。Webhook 地址为：

- GitLab：`https://review.yourdomain.com/webhook/gitlab`
- GitHub：`https://review.yourdomain.com/webhook/github`

### 5. 防火墙

```bash
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw enable
```

---

## 方式四：systemd 开机自启

不使用 Docker、直接在服务器跑 Python 时，可配置 systemd 服务。

创建 `/etc/systemd/system/code-review.service`：

```ini
[Unit]
Description=AI Code Review Agent
After=network.target

[Service]
Type=simple
User=www-data
WorkingDirectory=/opt/code-review
EnvironmentFile=/opt/code-review/.env
ExecStart=/opt/code-review/.venv/bin/python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

启用服务：

```bash
sudo systemctl daemon-reload
sudo systemctl enable code-review
sudo systemctl start code-review
sudo systemctl status code-review
```

查看日志：

```bash
sudo journalctl -u code-review -f
```

---

## 配置 Webhook

### GitLab

1. 进入目标项目 → **Settings** → **Webhooks**
2. 填写配置：

| 字段 | 值 |
|------|-----|
| URL | `https://review.yourdomain.com/webhook/gitlab` |
| Secret token | 与 `.env` 中 `WEBHOOK_SECRET` 一致 |
| Trigger | 勾选 **Merge request events** |
| SSL verification | 生产环境保持启用 |

3. 点击 **Add webhook**
4. 点击 **Test** → **Merge request events** 测试连通性

### GitHub

1. 进入仓库 → **Settings** → **Webhooks** → **Add webhook**
2. 填写配置：

| 字段 | 值 |
|------|-----|
| Payload URL | `https://review.yourdomain.com/webhook/github` |
| Content type | `application/json` |
| Secret | 与 `.env` 中 `WEBHOOK_SECRET` 一致 |
| Events | 选择 **Let me select individual events** → 勾选 **Pull requests** |

3. 点击 **Add webhook**
4. 在 Recent Deliveries 中查看是否返回 `200`

### 触发条件

| 平台 | 触发动作 | 状态要求 |
|------|----------|----------|
| GitLab | `open` / `update` / `reopen` | `opened` |
| GitHub | `opened` / `synchronize` / `reopened` | `open` |

MR/PR 每次 push 更新也会重新触发审查。

---

## 配置飞书机器人

1. 打开飞书群 → **设置** → **群机器人** → **添加机器人**
2. 选择 **自定义机器人**，设置名称（如「代码审查」）
3. 复制 Webhook 地址，填入 `.env` 的 `FEISHU_WEBHOOK_URL`
4. 保存并重启服务

### 通知时机

| 时机 | 说明 |
|------|------|
| MR 创建/更新 | 开发者提交或更新 MR 时 |
| 审查开始 | 服务开始调用 AI 审查 |
| 审查完成 | 审查结束，含摘要和是否建议合并 |
| 审查失败 | AI 或 API 调用异常时 |

---

## 验证部署

按以下顺序逐项检查：

### 1. 健康检查

```bash
curl https://review.yourdomain.com/health
```

期望响应：

```json
{"status":"ok","platform":"gitlab"}
```

### 2. Webhook 测试

在 GitLab/GitHub Webhook 页面发送测试请求，确认 HTTP 状态码为 `200`，响应体含 `"status":"accepted"` 或 `"status":"ignored"`。

### 3. 端到端测试

1. 在配置了 Webhook 的仓库中创建一个 MR/PR
2. 检查飞书群是否收到通知（创建 → 审查开始 → 审查完成）
3. 打开 MR/PR 页面，确认出现 AI 审查摘要和行级评论

### 4. 查看服务日志

```bash
# Docker
docker logs -f code-review

# systemd
sudo journalctl -u code-review -f
```

---

## 常见问题

### Webhook 返回 403 Forbidden

**原因**：`WEBHOOK_SECRET` 与 GitLab/GitHub 配置的 Secret 不一致。

**处理**：核对 `.env` 与 Webhook 配置，修改后重启服务。

### Webhook 返回 502 Bad Gateway

**原因**：Nginx 无法连接后端，或 AI 审查超时。

**处理**：
- 确认 Docker 容器正在运行：`docker ps`
- 增大 Nginx `proxy_read_timeout`（建议 300s）
- 查看容器日志：`docker logs code-review`

### 飞书没有收到通知

**原因**：`FEISHU_WEBHOOK_URL` 未配置或地址错误。

**处理**：检查 `.env` 配置，确认机器人未被移出群聊。

### MR 页面没有 AI 评论

**原因**：GitLab/GitHub Token 权限不足或已过期。

**处理**：
- GitLab Token 需 `api` 权限
- GitHub Token 需 `repo` 权限
- 确认 Token 对目标项目/仓库有访问权限

### AI 审查失败

**原因**：DeepSeek API Key 无效、余额不足或网络不通。

**处理**：
- 在 DeepSeek 平台检查 Key 和余额
- 确认服务器能访问 `https://api.deepseek.com`
- 查看日志中的具体错误信息

### 审查结果行号不准确

**原因**：AI 返回的行号与 diff 实际行号有偏差。

**处理**：服务已内置降级逻辑，行号不匹配时会发布为 MR 普通评论，不影响审查内容阅读。

### diff 过大被截断

**原因**：变更超过 `MAX_DIFF_CHARS`（默认 80000 字符）。

**处理**：在 `.env` 中调大 `MAX_DIFF_CHARS`，或拆分 MR 减小单次变更量。

---

## 部署方案选型

| 场景 | 推荐方案 |
|------|----------|
| 本地开发调试 | `python run.py` + ngrok |
| 团队内网测试 | Docker + 内网域名 |
| 正式生产 | Docker + Nginx + Let's Encrypt |
| 无 Docker 环境 | systemd + Python venv + Nginx |

---

## 相关文档

- [README.md](../README.md) — 项目介绍与快速开始
- [.env.example](../.env.example) — 环境变量模板
