# oneopcai-douyin

抖音工作台 Agent Skill。基于抖音官方 douyin-open-cli（`douyin-open-cli`）和本机工具链，把抖音账号数据、公开视频内容变成可复用的诊断、素材和结论。

## 七个玩法

| # | 玩法 | 说明 |
|---|---|---|
| 1 | 安装与登录 | 安装抖音官方 douyin-open-cli、扫码登录、登录态诊断 |
| 2 | 账号诊断 | 分析作品与互动数据，结合用户提供的材料，出账号诊断报告 |
| 3 | 对标账号 | 复用诊断资料 + 用户需求，找对标账号并拆解 |
| 4 | 灵感收集 | 分析自己点赞/收藏/转发的作品，也可处理别人分享的作品，产出选题灵感 |
| 5 | 获取逐字稿 | 优先用抖音官方 douyin-open-cli 快速拿完整文案，必要时走本机转写 |
| 6 | 抖音AI分身 | 配置抖音AI分身需实名认证账号；支持抖音官方托管与自建 Agent |
| 7 | 多账号管理 | 加载 Shell 扩展后用 `douyin-open-cli --account second …` 选择账号，凭据分别存放 |

## 设计原则

- **事实与判断分离**：抖音官方 douyin-open-cli 给原始数据和文稿，分析结论由 Agent 按框架写。
- **诊断是基础设施**：账号诊断的产出被对标账号、灵感收集复用；用户提供材料越多，结论越准。
- **兼容个人号与公司号**：玩法支持个人账号、企业账号或两者并存。
- **写操作保守**：投稿、发评论、改分身一律先给用户看内容；发布停在投稿前一步。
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
| 抖音官方 douyin-open-cli 数据玩法 | `douyin-open-cli`，扫码登录（见玩法 1 · 安装与登录） |
| 下载与本机转写 | **OneOPCAI Clipper**（一人AI突围自研的抖音下载工具）+ media-* skills（一人AI突围自研的音视频转写工具链）+ 本机 ASR 模型 |
| 脚本 | Python 3，只用标准库 |

## 目录结构

```
oneopcai-douyin/
├── SKILL.md              # 七玩法路由 + 硬规矩
├── references/            # 每玩法一份说明（场景指南附抖音官方链接）
├── scripts/               # Python 脚本及 activate-douyin.sh / .ps1
└── experience/经验.md      # 接口真实行为与坑
```

## License

MIT
