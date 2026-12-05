# oneopcai-douyin

抖音工作台 Agent Skill。基于抖音官方 douyin-open-cli（`douyin-open-cli`）1.0.12 和作者自研 OneOPCAI Clipper，把抖音账号数据、公开视频内容变成可复用的诊断和结论。

## 两套工具的能力边界

**抖音官方 douyin-open-cli 1.0.12**（2026-12-05 起收窄）：

- `auth` — 登录、授权状态、退出
- `user favorites` — 收藏列表
- `video list` / `video text` / `video parse` — 自己的作品列表（含四项互动）与文稿

已移除或下线：`search`、`comment`、`history`、`avatar`、`video publish/upload`、`user profile/likes/follower-count`。**不能通过 CLI 发作品**，发布请用抖音端内或创作者工具。

**作者自研 OneOPCAI Clipper**（补官方 CLI 拿不到的数据）：
- `profile "<主页链接>"` — 对标账号主页作品 + 四项互动 + 账号体量（粉丝/获赞/简介）+ 每条带时间戳。默认 18 条，`--count` 只接受 1-18（超过报用法错误）；0.2.3 起不再区分登录态，统一最多 18 条
- `download` — 下载作品；`comments` — 导出评论；`history` — 任务记录

## 六个玩法

| # | 玩法 | 说明 |
|---|---|---|
| 1 | 安装与登录 | 安装抖音官方 douyin-open-cli、扫码登录、登录态诊断 |
| 2 | 账号诊断 | 用 video list 的四项互动数据出账号诊断报告；收藏采集 `favorites.py` |
| 3 | 对标账号 | 用 Clipper profile 采对标账号主页作品，`import_profile.py` 转成采集历史 |
| 4 | 获取逐字稿 | 用 video text 快速拿完整文案，必要时走本机转写 |
| 5 | 灵感收集 | 收藏 + 对标账号 + 分享作品，按作品 ID 聚合成灵感库 |
| 6 | 多账号管理 | 加载 Shell 扩展后用 `douyin-open-cli --account second …` 选择账号，凭据分别存放 |

**已移除的玩法**（历史版本见 tag `v1.0-cli-1.0.1`）：抖音AI分身（`avatar` 移除）。

## 设计原则

- **事实与判断分离**：工具给原始数据和文稿，分析结论由 Agent 按框架写。
- **采到多少用多少**：采不到的字段标"未采集"，不填 0、不编造；缩写数字不参与精确计算。
- **账号诊断是基础设施**：它整理的作品数据、收藏素材被对标和灵感玩法复用。
- **兼容个人号与公司号**：玩法支持个人账号、企业账号或两者并存。
- **不做灰色操作**：不批量评论、不刷量刷评。

## 安装

把仓库根目录（含 `SKILL.md`）整个放进你的 AI 助手技能目录，并把目录命名为 `oneopcai-douyin`：

```bash
git clone https://github.com/oneopcai/oneopcai-douyin.git ~/.agents/skills/oneopcai-douyin
```

WorkBuddy 用户：

```bash
git clone https://github.com/oneopcai/oneopcai-douyin.git ~/.workbuddy/skills/oneopcai-douyin
```

本仓库就是一个独立的 skill 产品，`SKILL.md` 在根目录，不需要额外的 `skills/` 包装层。

需要多账号时，安装抖音官方 CLI 和 Python 3.8+，然后在当前终端加载仓库的 Shell 扩展。Windows PowerShell 用 `. ./scripts/activate-douyin.ps1`，macOS/Linux 的 Bash 或 Zsh 用 `source ./scripts/activate-douyin.sh`。在其他目录运行时，使用加载脚本的绝对路径。

```sh
douyin-open-cli accounts list
douyin-open-cli --account second auth status
douyin-open-cli --account second user favorites --count 1
```

新终端需重新加载。新增的 `accounts list` 和 `--account` 由本仓库的终端函数解析，授权和查询由已安装的官方 CLI 执行。参见[多账号管理](references/多账号管理.md)。

Windows PowerShell 若提示"未数字签名"拒绝加载脚本，先审阅本仓库脚本，再新开一个只对该进程放宽策略的 PowerShell：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -NoExit -Command ". ./scripts/activate-douyin.ps1"
```

AI 助手等每条命令新开 Shell 的环境，要把加载和执行写在同一条命令里（`source ./scripts/activate-douyin.sh && douyin-open-cli --account second …`）。

## 依赖

| 能力 | 依赖 |
|---|---|
| 抖音官方 douyin-open-cli 1.0.12 | `douyin-open-cli`，扫码登录（见玩法 1 · 安装与登录） |
| 对标账号主页快照 / 下载视频 / 导出评论 | **OneOPCAI Clipper**（一人AI突围自研，`profile` 采对标作品，抖音保持游客即可） |
| 本机转写 | media-* skills（一人AI突围自研的音视频转写工具链）+ 本机 ASR 模型 |
| 脚本 | Python 3，只用标准库 |

## 目录结构

```
oneopcai-douyin/
├── SKILL.md              # 六玩法路由 + 硬规矩
├── references/            # 每玩法一份说明
├── scripts/               # Python 脚本及 activate-douyin.sh / .ps1
└── experience/经验.md      # 接口真实行为与坑
```

## 历史版本

tag `v1.0-cli-1.0.1` 保存了 CLI 1.0.1 时代的版本（7 个玩法，含基于官方 CLI search 的旧版对标账号、抖音AI分身）。当前版本的对标/灵感玩法改用 Clipper profile，数据更全。需要查旧版资料时：

```bash
git show v1.0-cli-1.0.1:references/抖音AI分身.md
```

## License

MIT
