---
name: sequence-diagram
description: 画时序图（シーケンス図、sequence diagram）、把一段流程/通信过程/交互步骤整理成图时用，输出 Mermaid 文件并渲染成 SVG
keywords: 时序图, 序列图, シーケンス図, sequence, mermaid, 交互流程, 通信流程, 调用顺序
---

## 步骤
1. 先列清楚：有哪些参与者（从左到右按「谁先发起」排），按顺序有哪些消息，哪里有分支、循环。
2. 写 `diagram.mmd`（文件名按任务要求），照下面的写法。参与者全部先用 participant 声明，ID 用英文，显示名用 as 写中文。
3. 检查：`run_skill_script("sequence-diagram", "scripts/seq_check.py", ["diagram.mmd", "--list"])`。
   有错误按行号改；「只出现了一次，是不是拼错了」的提醒也要看。`--list` 的输出拿来和需求逐条对。
4. 渲染：`["diagram.mmd", "--html"]` 跑 `scripts/seq_render.py`，得到 diagram.svg 和 diagram.html。

## 写法
```
sequenceDiagram
    autonumber
    actor Op as 操作员
    participant UI as 上位机
    participant Ctrl as 控制器
    Op->>UI: 点击开始
    UI->>+Ctrl: 指令            （+ 让 Ctrl 激活）
    alt 条件满足
        Ctrl-->>UI: 完成        （虚线 = 返回/应答）
    else 不满足
        Ctrl--xUI: 拒绝         （x = 失败/中断）
    end
    loop 每 100 ms
        Ctrl->>Ctrl: 自检       （自己发给自己）
    end
    Note over UI,Ctrl: 说明文字
    deactivate Ctrl
```
- 实线 `->>` 是请求/指令，虚线 `-->>` 是应答/返回；`-)` 是异步通知。
- 块：loop（循环）、alt/else（分支）、opt（可选）、par/and（并行），每个块都要 end。
- 换行用 `<br>`。

## 常见错误
- 文字里不要用英文分号 `;`（会被当成换行）和 `#`，用全角符号。
- `+`/`-` 激活要成对；不确定就别用，用 activate/deactivate 写清楚。
- 不要在 .mmd 文件里写 ```mermaid 代码块标记。
- 参与者 ID 里不能有空格、横线 `-`、冒号；中文名放在 as 后面。
