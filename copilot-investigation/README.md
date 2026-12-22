# Copilot 调查工作区模板

给 VS Code 里的 GitHub Copilot(agent 模式)用的一套文件:信息源地图、工作规则、几个调查提示词。

## 文件

| 文件 | 用途 |
|---|---|
| `dot-github/copilot-instructions.md` | 工作规则,Copilot 每次对话自动读取 |
| `dot-github/source-map.md` | 信息源地图,填上实际位置后使用 |
| `dot-github/prompts/00-连通性检查` | 第一天用,测试每个来源能不能访问 |
| `dot-github/prompts/01-建手册索引` | 只需跑一次,之后按需更新 |
| `dot-github/prompts/10-功能问答` | 回答功能相关的询问 |
| `dot-github/prompts/11-故障调查` | 故障原因调查 |
| `dot-github/prompts/12-版本差异` | 两个版本或分支的比较 |
| `dot-github/prompts/20-资料对照检查` | 找出设计书改了但表没改、数值对不上的地方 |
| `tools/doccheck.py` | 对照检查用的脚本,Python 3.8 以上,不需要安装包 |
| `sync.bat` | 拉取最新版并安装到工作区 |

## 用法

1. 在工作电脑上建一个空文件夹当调查工作区,例如 `C:\work\investigation`。
2. 双击 `sync.bat`,输入工作区路径。文件会复制到工作区的 `.github\` 下。
3. 用 VS Code 打开工作区,填写 `.github\source-map.md`。
4. Copilot Chat 切到 Agent,模型选 Opus,输入 `/00-连通性检查`。
5. 之后按需要输入 `/10-功能问答` 等,把【】里的内容填上再发送。

斜杠命令没有出现时,打开对应的提示词文件,把内容贴进对话。

## 资料对照检查

1. 建一个文件夹,放进 5~10 份资料:设计书(docx)、参数表和 IO 表(xlsx)。只放同一机型、同一客户分支的。
2. `.doc`、`.xls` 先用 Office 另存为新格式。加了密码的文件先解除密码。
3. Copilot Chat 切到 Agent,模型选 Sonnet 5.6(没有就选 Sonnet 5.5),推理档位用默认。
4. 输入 `/20-资料对照检查`,填好任务名和文件夹,发送。
5. 看 `work\<任务名>\报告.md`。

只想看脚本的结果时,直接在终端执行:

```
python tools\doccheck.py C:\work\资料 -o work\test1
```

| 输出 | 内容 |
|---|---|
| `00_概要.md` | 读了哪些文件、跳过了哪些 |
| `03_变更候选.md` | 变更点和表里对应的行,A 类最可疑 |
| `04_数值候选.md` | 数值、地址、名称对不上的对象 |
| `05_表里没有.md` | 设计书里有、表里没有的位号 |

能识别:修订记录表、Word 修订痕迹、取消线、红字、文本框、隐藏工作表、单位换算(1.5分 = 90秒)、全角数字。
不能识别:图片里的文字、动作顺序和条件的变更。

## 更新

再次双击 `sync.bat`。规则和提示词会更新成最新版,`source-map.md` 已经存在时不会被覆盖。

## 注意

- 填好的 `source-map.md` 和 `work\` 下的内容只留在工作电脑上。
- 数据库账号密码放环境变量 `DB_USER`、`DB_PASS`。

## Work IQ(可选)

需要管理员同意和 Node.js。在工作区建 `.vscode\mcp.json`:

```json
{
  "servers": {
    "workiq": {
      "command": "npx",
      "args": ["-y", "@microsoft/workiq", "mcp"]
    }
  }
}
```

第一次使用前在终端执行 `npx -y @microsoft/workiq accept-eula`。
说明文档:<https://learn.microsoft.com/microsoft-365-copilot/extensibility/workiq-overview>
