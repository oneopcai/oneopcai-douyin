# oneopcai-douyin

## 刷抖音刷出自己的 AI 选题库

**「一人AI突围」出品 · 抖音运营与 AI 学习工作台**

别人是怎么把一条视频做爆的？我自己发的视频到底哪里出了问题？看到好内容只会收藏，怎么变成自己的选题？

这个 Skill 把抖音变成你的运营素材库和 AI 学习素材库——不用爬虫、不用买数据，全部在本机完成。

### 你能玩什么

- **拆解对标账号**：挑一个你佩服的博主，看他靠什么内容起量、粉丝多少、什么标题套路、观众是"存起来"还是"吵起来"，下次做内容就有参照。
- **攒一本选题灵感库**：把你收藏的视频、别人分享的链接、对标账号的爆款，自动归到一起，按作品 ID 整理，还能连成数据趋势线。增量扫描用 `scripts/scan_new_favorites.py`，视频转写进个人音视频工作台，图文下载归档但不进工作台。
- **一句话拿到视频文案**：想要的口播稿几秒钟拿全文，拿不到就走本机转写，不用手敲字幕。
- **给自己的号做体检**：作品数据、互动结构、内容主线，看看下一步该往哪走。
- **多个号一起管**：个人号、公司号凭据分开，数据不混。

## 为什么需要搭配桌面端

**抖音官方 douyin-open-cli 1.0.12** 新版下线了不少能力，这些已经不能用了：`search`（搜账号/搜作品）、`comment`（读评论）、`history`（观看/评论历史）、`avatar`（抖音AI分身）、`user profile` / `user likes`（账号资料与点赞）、`video publish` / `video upload`（发作品）。

好消息是——配合「一人AI突围」自研的 **OneOPCAI Clipper 桌面端**，这些玩法在本机依然能解锁：**对标账号主页快照**（作品、四项互动、粉丝/获赞/简介、每条带时间戳）、**视频下载**、**评论导出**。

桌面端安装与升级统一按 [Agent 一键入学](https://docs.agentschool.me/agent-onboarding.md) 第 5 节执行：运行 `as tools install oneopcai-clipper`，然后按终端输出运行 `setup`。**本文档不再维护桌面端下载链接**；所有官方安装包、版本与 SHA-256 由 `as tools` 的远端清单统一管理。

安装后运行一条 `setup` 命令即可，**所有配套组件由桌面程序自动安装和更新**，不需要手动配置任何东西。

使用桌面端功能前，必须先登录 AgentSchool 账号。首次使用按 [Agent 一键入学](https://docs.agentschool.me/agent-onboarding.md) 完成 AgentSchool CLI 安装与账号注册/登录；随后运行 `oneopcai-clipper login`，用微信扫码关注「一人AI突围」公众号并发送配对码完成登录/注册（已绑定邮箱的账号也可用邮箱验证码）——**普通用户免费**。遇到 `auth_required` / `refresh_denied` 时重跑同一条 login。抖音保持游客状态即可，不需要登录抖音。

基于**抖音官方 douyin-open-cli** 和这套配套 Skill，再结合我们提供的桌面端程序，你可以在本机解锁上述更多有趣的玩法。

## 六个玩法

| # | 玩法 | 说明 |
|---|---|---|
| 1 | 安装与登录 | 安装抖音官方 douyin-open-cli、扫码登录、登录态诊断 |
| 2 | 账号诊断 | 用作品四项互动数据出账号诊断报告；全量采集与增量扫描自己的收藏夹 |
| 3 | 对标账号 | 用桌面端快照对标主页作品，转成采集历史，拆解起量套路 |
| 4 | 获取逐字稿 | 快速拿完整文案，必要时走本机转写 |
| 5 | 灵感收集 | 收藏 + 对标账号 + 分享作品，按作品 ID 聚合成灵感库 |
| 6 | 多账号管理 | 加载 Shell 扩展后用 `--account second` 选择账号，凭据分别存放 |

**已移除的玩法**（历史版本见 tag `v1.0-cli-1.0.1`）：抖音AI分身（抖音官方 douyin-open-cli 已移除 `avatar` 命令）。

## 设计原则

- **事实与判断分离**：工具给原始数据和文稿，分析结论由 Agent 按框架写。
- **采到多少用多少**：采不到的字段标"未采集"，不填 0、不编造；缩写数字不参与精确计算。
- **账号诊断是基础设施**：它整理的作品数据、收藏素材被对标和灵感玩法复用。
- **兼容个人号与公司号**：玩法支持个人账号、企业账号或两者并存。
- **不做灰色操作**：不批量评论、不刷量刷评。

## 安装

已安装 AgentSchool CLI（请使用最新版本）：

```bash
as skills install oneopcai-douyin
```

命令会把文件装到 `~/.agentschool/skills/oneopcai-douyin`，并打印各 Agent 框架的复制目标；也可加 `--target <目录>` 指定安装根。

也可以手动把仓库根目录（含 `SKILL.md`）整个放进你的 AI 助手技能目录，并把目录命名为 `oneopcai-douyin`：

```bash
git clone https://github.com/oneopcai/oneopcai-douyin.git ~/.agents/skills/oneopcai-douyin
```

WorkBuddy 用户：

```bash
git clone https://github.com/oneopcai/oneopcai-douyin.git ~/.workbuddy/skills/oneopcai-douyin
```

本仓库就是一个独立的 skill 产品，`SKILL.md` 在根目录，不需要额外的 `skills/` 包装层。

需要多账号时，安装抖音官方 douyin-open-cli 和 Python 3.8+，然后在当前终端加载仓库的 Shell 扩展。Windows PowerShell 用 `. ./scripts/activate-douyin.ps1`，macOS/Linux 的 Bash 或 Zsh 用 `source ./scripts/activate-douyin.sh`。在其他目录运行时，使用加载脚本的绝对路径。

```sh
douyin-open-cli accounts list
douyin-open-cli --account second auth status
douyin-open-cli --account second user favorites --count 1
```

新终端需重新加载。新增的 `accounts list` 和 `--account` 由本仓库的终端函数解析，授权和查询由已安装的抖音官方 douyin-open-cli 执行。参见[多账号管理](references/多账号管理.md)。

Windows PowerShell 若提示"未数字签名"拒绝加载脚本，先审阅本仓库脚本，再新开一个只对该进程放宽策略的 PowerShell：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -NoExit -Command ". ./scripts/activate-douyin.ps1"
```

AI 助手等每条命令新开 Shell 的环境，要把加载和执行写在同一条命令里（`source ./scripts/activate-douyin.sh && douyin-open-cli --account second …`）。

## 依赖

| 能力 | 依赖 |
|---|---|
| 抖音官方 douyin-open-cli 1.0.12 | `douyin-open-cli`，扫码登录（见玩法 1 · 安装与登录） |
| 对标账号主页快照 / 下载视频、图文 / 导出评论 | **OneOPCAI Clipper 桌面端**（一人AI突围自研，配套组件自动安装；使用前需登录 AgentSchool 账号，抖音保持游客即可） |
| 本机转写 | **[个人音视频工作台](https://github.com/oneopcai/personal-media-workspace)**（已开源，见下方说明） |
| 脚本 | Python 3，只用标准库 |

## 目录结构

```
oneopcai-douyin/
├── SKILL.md              # 六玩法路由 + 硬规矩
├── references/            # 每玩法一份说明
├── scripts/               # Python 脚本及 activate-douyin.sh / .ps1
└── experience/经验.md      # 接口真实行为与坑
```

## 配套开源项目：个人音视频工作台

对标账号、收藏的爆款都是**别人的作品**，抖音官方 douyin-open-cli 拿不到它们的文稿。要变成可拆解的文案，就得下载视频再做本机转写和精读——这一步交给「一人AI突围」开源的**个人音视频工作台**。

**它可以：**
- 本机转写：视频/音频 → 逐字稿 + SRT/VTT 字幕 + 字级时间戳
- 智能精读：逐字稿 → 带摘要、章节、要点的精读页
- 同步回放：字幕跳转、进度条高亮、音频波形定位的统一播放页
- 音视频不上传，全程本机处理（仅首次下载公开模型权重需要联网）

**仓库地址（两个平台同步）**
- 国内 Gitee：[https://gitee.com/oneopcai/personal-media-workspace](https://gitee.com/oneopcai/personal-media-workspace)
- 国外 GitHub：[https://github.com/oneopcai/personal-media-workspace](https://github.com/oneopcai/personal-media-workspace)

**怎么装**：把整个仓库取到本机（五个 Skill 必须放在同一个父目录，不要只取其中一个），再让 Agent 从总入口开始：

```bash
git clone https://gitee.com/oneopcai/personal-media-workspace.git
```

国外网络把地址换成 GitHub 的。环境要求（Python 3.11+、FFmpeg、首次联网下载模型）由你的 Agent 按工作台的 `media-model-setup` 准备。

**总入口**：装好之后从 [`skills/media-workspace/SKILL.md`](https://github.com/oneopcai/personal-media-workspace/blob/main/skills/media-workspace/SKILL.md) 进入——完整的「转写 → 精读 → 播放页」都从这里开始，转写、精读、对齐由它自动调度；模型准备按需交给 `media-model-setup`。

**两者怎么串起来**（一条从采集到阅读的完整链路）：

```
抖音官方 douyin-open-cli  →  自己的作品数据、文稿、收藏
OneOPCAI Clipper 桌面端   →  对标主页快照、视频下载、评论导出
个人音视频工作台            →  本机转写、智能精读、同步回放
oneopcai-douyin Skill      →  把上面三步编排成玩法，产出诊断/对标/灵感库
```

两个仓库可以单独使用，也可以串成完整工作流。

## 历史版本

tag `v1.0-cli-1.0.1` 保存了 CLI 1.0.1 时代的版本（7 个玩法，含基于旧版抖音官方 douyin-open-cli search 命令的对标账号、抖音AI分身）。当前版本的对标/灵感玩法改用 Clipper profile，数据更全。需要查旧版资料时：

```bash
git show v1.0-cli-1.0.1:references/抖音AI分身.md
```

## License

MIT
