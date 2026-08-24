# 阿清机器人 · 阿里云 Alibaba Cloud Linux 3 部署指南（Docker 版）

**环境**：阿里云 + Alibaba Cloud Linux 3.2104（64位）+ Docker
**目标**：QQ（NapCat in Docker）+ 微信（iLink Python）+ 两个 bot 进程全部 24h 在线，本机关机不影响。

---

## 第 0 步：准备工作

- 服务器公网 IP、root 密码
- GitHub 仓库代码（已推送到 `psshu1986-cell/Jiqiren` 的 main 分支）
- 服务器防火墙/安全组：**入方向只开 22**（SSH）；3001/6099 **不要开公网**

---

## 第 1 步：登录服务器

Windows PowerShell：

```bash
ssh root@你的服务器IP
```

输入密码登录。看到 `root@...:~#` 就成功了。

**先确认环境**（把输出发我核对）：
```bash
cat /etc/os-release | head -3
python3 --version
```

---

## 第 2 步：更新系统 + 装基础工具

```bash
dnf update -y
dnf install -y git python3-pip  # 若提示 python3-pip 不存在则改用 python3 -m pip
```

检查 Python 3 版本（Alibaba Cloud Linux 3 自带 3.6，够用；想用更新的可用 dnf 装 python3.11 或自行编译）：

```bash
python3 --version
```

---

## 第 3 步：装 Docker（跑 NapCat 用）

```bash
dnf install -y docker
systemctl start docker
systemctl enable docker   # 开机自启
docker --version          # 验证
```

---

## 第 4 步：拉取项目代码

```bash
mkdir -p /opt/aqing && cd /opt/aqing
git clone https://github.com/psshu1986-cell/Jiqiren.git aqing-bot
cd aqing-bot
```

> ⚠️ 仓库是 Private，需要认证。两种方式：
> - 用 **Personal Access Token**：`git clone https://<你的token>@github.com/psshu1986-cell/Jiqiren.git`
> - 或先配好本机 git 凭据（`gh auth login` 或 SSH key）

**拉取微信依赖库**（deps 不进仓库）：
```bash
cd /opt/aqing/aqing-bot
git clone https://github.com/SiverKing/weixin-ClawBot-API deps/weixin-clawbot
```

---

## 第 5 步：配 .env

```bash
cp .env.example .env
vi .env   # 填入真实值
```

内容：
```env
DEEPSEEK_API_KEY=sk-你的key
NAPCAT_WS_URL=ws://127.0.0.1:3001
ROLE_NAME=阿清
QQ_UIN=2583158500
KB_KEYWORDS=价格,多少钱,运费,外送,营业,菜单,预约,配送,自提,哪里,产品,功能
```

> 微信 iLink 的凭据不用填——它首次启动扫码后自动存本地（weixin_state.json，已在 .gitignore）。

---

## 第 6 步：装 Python 依赖

```bash
cd /opt/aqing/aqing-bot
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
pip install aiohttp requests qrcode[pil]   # 微信 iLink 需要
```

---

## 第 7 步：部署 QQ（NapCat in Docker）

NapCat 官方提供 Docker 镜像。在服务器上：

```bash
# 拉镜像（国内源或 GitHub 都可能需要代理，若拉不动试试配置国内镜像加速）
docker pull mlikiowa/napcat-docker:latest
```

创建并启动 NapCat 容器（映射 OneBot WS 3001 和 WebUI 6099，只用本机回环）：

```bash
docker run -d --name napcat \
  --restart=always \
  -p 127.0.0.1:3001:3001 \
  -p 127.0.0.1:6099:6099 \
  -e NAPCAT_UID=$(id -u) -e NAPCAT_GID=$(id -g) \
  mlikiowa/napcat-docker:latest
```

> 说明：
> - `-p 127.0.0.1:3001:3001` 只绑本机回环，外部不可达（安全）
> - `--restart=always` 容器崩溃/重启服务器自动拉起
> - 新版镜像登录后需要在容器内或 WebUI 配置 OneBot 正向 WS 3001 + token

**扫码登录 QQ**：NapCat 容器首次启动会在日志里给二维码，或用 WebUI（`curl http://127.0.0.1:6099` 本机访问）引导登录。用手机 QQ 扫（**小号**）。

查看容器日志找二维码：
```bash
docker logs napcat --tail 50
```

**验证 OneBot WS 端口**：
```bash
ss -tlnp | grep 3001
```

---

## 第 8 步：启动 QQ 机器人

```bash
cd /opt/aqing/aqing-bot
source venv/bin/activate
python main_qq.py
```

看到 `NapCat WebSocket 连接成功` 即成功。用另一 QQ 发消息测试。

> 若连不上：`.env` 里 `NAPCAT_WS_URL` 试 `ws://[::1]:3001`（IPv6 坑，Windows 遇到过）；或确认容器端口映射。

---

## 第 9 步：启动微信机器人

```bash
cd /opt/aqing/aqing-bot
source venv/bin/activate
python main_weixin.py
```

首次启动会显示二维码链接 + 终端二维码，**用手机微信扫**（**小号**）。扫码+配对码后登录成功，开始监听。

从另一微信发消息测试。

---

## 第 10 步：配置 systemd 保活（关键：一直在线）

### QQ bot 服务

创建 `/etc/systemd/system/aqing-qq.service`：

```ini
[Unit]
Description=Aqing QQ Bot
After=network.target

[Service]
Type=simple
WorkingDirectory=/opt/aqing/aqing-bot
ExecStart=/opt/aqing/aqing-bot/venv/bin/python main_qq.py
Restart=always
RestartSec=5
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
```

### 微信 bot 服务

创建 `/etc/systemd/system/aqing-weixin.service`：

```ini
[Unit]
Description=Aqing Weixin Bot
After=network.target

[Service]
Type=simple
WorkingDirectory=/opt/aqing/aqing-bot
ExecStart=/opt/aqing/aqing-bot/venv/bin/python main_weixin.py
Restart=always
RestartSec=5
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
```

### 启用

```bash
systemctl daemon-reload
systemctl enable aqing-qq aqing-weixin
systemctl start aqing-qq aqing-weixin
```

### 管理

```bash
systemctl status aqing-qq          # 状态
journalctl -u aqing-qq -f          # 实时日志
systemctl restart aqing-qq         # 重启
```

NapCat 容器已有 `--restart=always`，天然保活。

---

## 第 11 步：验证整体

1. `docker ps` 看 napcat 容器 running
2. `systemctl status aqing-qq aqing-weixin` 都 active
3. 另一 QQ / 微信发消息 → 都回
4. **重启服务器** → 自动拉起 → 再测仍正常

---

## 常见问题

| 问题 | 排查 |
|---|---|
| `docker pull` 拉不动 | 配置国内镜像加速（阿里云容器镜像服务 → 镜像加速器），或试 `docker pull docker.m.daocloud.io/mlikiowa/napcat-docker` |
| QQ bot 连不上 NapCat | `ss -tlnp | grep 3001` 确认监听；`.env` 用 `127.0.0.1` 或 `[::1]` 试；容器 `docker logs napcat` 看报错 |
| 微信登录不上 | `deps/weixin-clawbot` 存在？`git clone` 那步做了没；网络通不通 `ilinkai.weixin.qq.com` |
| 服务老重启 | `journalctl -u aqing-qq -f` 看日志；多半 .env / 依赖没配好 |
| Python 3.6 太老装不了某些依赖 | 用 `dnf install -y python3.11` 装新版，重建 venv |
