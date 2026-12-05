# 玩法 6 · 抖音AI分身

抖音AI分身 = 以账号为载体、基于账号内容构建知识库的生成式 AI，按人设复刻账号的个性、语态、知识，在多个场景自动互动。

本玩法分两部分：**A. 抖音官方 douyin-open-cli 能做什么**（配置管理，实测） / **B. 五个场景简介 + 抖音官方链接**（能力边界与准入）。

---

## 账号隔离

分身是建在特定抖音账号上的——所有 avatar 命令都要带账号别名，用当前操作账号的身份执行：

```sh
python3 $SKILL_DIR/scripts/douyin-account.py <操作账号alias> avatar biz list
python3 $SKILL_DIR/scripts/douyin-account.py <操作账号alias> avatar create --profile '<人设>' --yes
```

不要直接调 `douyin-open-cli avatar ...`，否则会作用到默认登录态的账号。分身配置、人设、场景开关都随账号走，切换账号前先确认当前操作的是谁。

## A. 抖音官方 douyin-open-cli 能做什么（douyin-open-cli avatar）

**抖音官方 douyin-open-cli 只管理配置与场景开关，不能主动发分身消息。** 分身互动统一在抖音客户端内触发。

### 命令能力

| 能力 | 命令 |
|---|---|
| 判重 | `avatar biz list`（BizIdList 非空=已有）、`avatar profile get`（record not found=无人设） |
| 创建 | `avatar create --async-generate-profile=false --profile '<人设>' --yes` |
| 协议 | `avatar agreement confirm --agreed --yes`（必须先展示协议给用户、明确同意） |
| 人设 | `avatar profile get` / `avatar profile update --profile '<文本>' --yes` |
| 音色 | `avatar voice config` / `create` / `query` / `preview` |
| 场景 | `avatar biz activate\|close --biz-id <ID> --yes`、`avatar biz list`、`avatar biz runtime update` |
| 自建 Agent | `high-code-avatar get\|code upload\|publish start\|publish status` |

### 五个关键坑（实测）

1. **实名前置**：`error_code=4009` 且 `biz_err_msg` 含 `age:false`/`real_name:false` → 账号实名/年龄未通过，停止创建，不重试
2. **法律协议**：`err_no=40005 AGREEMENT_REQUIRED` → 展示协议原文给用户，用户明确同意后才 confirm；`--yes` 不能代替协议同意
3. **人设审核**：`profile not pass` → 平台内容安全策略拒绝，不指明哪句。品牌名、网址、企业名、具体个人经历、"收益"等词高风险；改措辞后重试
4. **WRITE_OUTCOME_UNKNOWN**：HTTP 200 但 data 空时，**先查状态**（`profile get` 有 OnlineProfile + `high-code-avatar get` Exists=true = 已建成功），不要盲目重试
5. **场景开通**：抖音官方 douyin-open-cli help 里 `im_group_chat`（群聊）可见，但按 Skill 规范抖音官方 douyin-open-cli 不支持开通群聊，需去抖音端内

### 场景 ID 与抖音官方 douyin-open-cli 支持

| 场景 | BizId | 抖音官方 douyin-open-cli 开通 |
|---|---|---|
| 评论 | `comment` | ✅ |
| AI 聊天 | `format` | ✅ |
| 私信 | `im_doppe_single_chat` | ✅ |
| 群聊 | `im_group_chat` | ❌ 去端内 |
| 直播 | — | ❌ 去端内（需申请审核） |

---

## B. 五个场景简介 + 抖音官方链接

抖音官方经营攻略会更新，本 Skill 不内嵌原文与配图，以抖音官方链接为准。以下是快速索引。

### 1. AI 聊天（`format`）

分身在"个人页-头像"显示并与用户互动，24 小时在线、记住粉丝偏好。可配合人设、知识库、技能做深度定制。

**准入**：粉丝 ≥20 万 + 实名认证。分身生成需训练 2–7 天。

📖 [抖音官方攻略：抖音AI分身-「AI聊天」场景经营攻略](https://bytedance.larkoffice.com/docx/H9o3dlNm4oFThRxZP9JcrvqQnHf)

### 2. 评论（`comment`）

**内测功能**：当前灰度的是**评论区总结**——分身读评论，聚焦交易线索、观点互动、流量涨粉、粉丝心愿四类，产出结构化总结，可与它对话追问。

**准入**：粉丝≥100、账号正常、≥18岁、实名认证。**生效门槛**：视频评论 >200 条、评论公开有内容（≥3字）且近两个月内。

> 注意：AI聊天攻略的场景表把评论写成"自动回复评论"，但专门的评论攻略（内测中）是"评论区总结"，口径不一——以专门的评论攻略和端内实际体验为准。

📖 [抖音官方攻略：（内测中）抖音AI分身-「评论」场景经营攻略](https://bytedance.larkoffice.com/docx/EjKfdKrRDoGMYhxJNX9cbGbMnLb)

### 3. 私信（`im_doppe_single_chat`）

复刻账号语气风格，1V1 承接私信：私聊问答（多模态）、商品导购、线索留资、客服咨询，把每条私信变成拉近距离、促成交易的桥梁。

**准入**：账号健康、≥18岁、实名认证。

📖 [抖音官方攻略：抖音AI分身-「私信」场景经营攻略](https://bytedance.larkoffice.com/docx/CP8udKbqIoFopAxy7IPcIMkRnac)

### 4. 群聊（`im_group_chat`）

化身群聊的气氛组组长 + 24 小时专属客服。支持 @分身回复 + 分身主动回复，用于私域经营、群管理、群活跃。参与范围：社交群、公开群。

**开通**：抖音官方 douyin-open-cli 不支持，需去抖音端内。

📖 [抖音官方介绍：抖音AI分身-「群聊」场景介绍](https://bytedance.larkoffice.com/docx/SQ4QdX8YEoDDTDxjsFTcRm0Yncb)

### 5. 直播

提供观众分析等智能能力：短时间内涌入一批观众时自动触发群体分析，主播可参考分析内容开展新进房观众感兴趣的主题。

**准入**：已开通AI分身 + 至少开播过一场，端内申请开通、审核通过后启用。**开通**：抖音官方 douyin-open-cli 不支持。

📖 [抖音官方攻略：抖音AI分身-「直播」场景经营攻略](https://bytedance.larkoffice.com/docx/W25xdMlzOou1ojxW5tLcigOFn0G)

### 网页版入口

分身的人设编辑、知识库、技能、数据洞察都在网页版：**https://fenshen.douyin.com**

---

## C. 抖音官方 douyin-open-cli 与端内分工总表

| 事项 | 抖音官方 douyin-open-cli | 抖音端内/网页版 |
|---|---|---|
| 创建分身 | ✅ | ✅ |
| 改人设 | ✅ | ✅（网页版格式更细） |
| 音色克隆 | ✅ | ✅ |
| 开/关评论、AI聊天、私信场景 | ✅ | ✅ |
| 开/关群聊、直播场景 | ❌ | ✅ |
| 知识库补充 | ❌ | ✅（网页版上传文件） |
| 添加技能 | ❌（自建 Agent 另说） | ✅（网页版技能栏） |
| 查看互动数据 | ❌ | ✅（分身中心/网页版） |
| 主动发分身评论/私信/聊天 | ❌ 平台未开放 | 由用户触发，分身自动响应 |
| 读分身回复内容 | ❌ | ✅（端内查看） |

**经验法则**：抖音官方 douyin-open-cli 做"批量配置与自动化"，端内做"精细调试、知识/技能、数据洞察、实际互动"。两者互补，不是替代。
