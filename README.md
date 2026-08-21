# 阿清 · 有人感聊天机器人（QQ + DeepSeek）

一个"有人感"的聊天 AI 机器人：有性格、有长期记忆、会用知识库。核心是 DeepSeek + 一层层"人味"工程（人设 / 记忆 / 对话策略 / 知识库）。

## 功能

- **人设**：默认"阿清"，28 岁知心朋友型。性格、口癖、边界都在 `bot/persona.py`，用 few-shot 示例固化腔调
- **长期记忆**：记住你说过的人和事，跨会话、重启都记得。聊天中你给她起名字，她也会记住（每个用户各自独立）
- **知识库**：把文档丢进 `knowledge/`，阿清就能在聊天中引用里面的内容回答
- **关键词触发**：只有消息命中配置的关键词（如"多少钱""外送"）才查知识库，普通闲聊不触发
- **对话策略**：会反问、会接情绪、不硬给答案，像真人聊天

## 目录结构

```
aqing-bot/
├── bot/
│   ├── persona.py        # 人设：性格/口癖/边界/few-shot
│   ├── chat.py           # 对话核心：组装上下文 → DeepSeek
│   ├── config.py         # 配置：知识库触发关键词
│   ├── policy.py         # 对话策略规则
│   ├── state.py          # 短期会话状态
│   ├── llm.py            # DeepSeek 客户端（timeout=120）
│   ├── memory/           # 记忆系统：profile/events/recall/extract
│   ├── knowledge/        # 知识库：build（切块索引）/ retrieve（检索）
│   └── adapter/          # 平台适配器（当前 QQ / ncatbot）
├── knowledge/            # 【放你的知识文件】.txt / .md
├── data/                 # SQLite 数据库（自动生成）
├── main_cli.py           # CLI 版入口（先体验用）
├── main_qq.py            # QQ 版入口
└── .env                  # 配置：API key、机器人名、触发关键词
```

## 快速开始

### 1. 配置 .env

复制 `.env.example` 为 `.env`，填入：

```env
DEEPSEEK_API_KEY=sk-你的key       # DeepSeek 密钥
ROLE_NAME=阿清                     # 机器人名字
KB_KEYWORDS=价格,多少钱,运费,外送  # 触发知识库的关键词（可选，逗号分隔）
```

### 2. CLI 版试聊（无需 QQ）

```bash
python main_cli.py
```

### 3. 知识库

**加知识**：把文档（.txt / .md，UTF-8 编码）放进 `knowledge/` 目录，然后：

```bash
python -m bot.knowledge.build
```

改过知识文件后重跑一次即可更新索引。

**触发方式**：用户消息命中 `.env` 里 `KB_KEYWORDS` 的任意关键词 → 检索知识库 → 找到相关内容才注入给阿清。没命中关键词、或没检索到内容，就正常聊天。

**人设边界**：知识库里没有的内容，阿清会老实说不知道，不会编造。

### 4. 接入 QQ

1. 下载并安装 **NapCatQQ**（GitHub 搜 `NapNeko/NapCatQQ-Desktop` releases，Windows 安装包）
2. 启动 NapCat，用你的 QQ 号**扫码登录**（建议小号）
3. 确认登录态下监听正向 WebSocket `ws://127.0.0.1:3001`（默认）
4. 运行：

```bash
python main_qq.py
```

阿清上线，私聊你的 QQ 就能和她聊天。

## 常见命令

| 操作 | 命令 |
|------|------|
| CLI 试聊 | `python main_cli.py` |
| QQ 上线 | `python main_qq.py` |
| 重建知识索引 | `python -m bot.knowledge.build` |
| 冒烟测试 | `python smoke_test.py` |

## 踩坑记录

- DeepSeek 必须设 `timeout=120`（`bot/llm.py`），否则连接断了会永久挂起
- 知识文件必须 UTF-8 编码，否则中文乱码
- QQ 三方协议有风控，建议小号、控制频率
- NapCat 换 IP 易掉线，需重新扫码

## 实现要点

"有人感" = 人设层（few-shot 固化腔调）+ 记忆层（自动抽取 + 注入）+ 策略层（反问/接情绪/节奏）+ 知识库（按需检索引用）。核心在 `bot/chat.py` 里一条 `reply()` 串联。
