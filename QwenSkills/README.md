# QwenSkills

给本地 Qwen（Ollama）配的通用技能库框架。和具体领域无关：Blender、表格、网页、bat……每个领域是 `skills/` 下的一个文件夹，加新领域不用改代码。

```
任务 ─→ Qwen 看技能清单（每个技能一行）─→ load_skill 加载相关技能（步骤 + 坑 + 脚本清单）
                                          ─→ run_skill_script 跑现成脚本 / 自己写代码运行
                                          ─→ 出错修好 → record_lesson 记经验（待审）
                                          ─→ finish
人审核待审区 ─→ 经验转为「已确认」，以后同类任务自动带上
```

## 怎么用

双击 `启动.bat`：先 `git pull` 拉 main 的更新（放在 GeneralUsing 仓库的 QwenSkills 子文件夹里，pull 的是整个仓库），再准备 Python 环境，然后打开菜单。

| 菜单 | 作用 |
|---|---|
| 新任务 | 输入一句话，Qwen 用技能库去做。结果在 `jobs/时间_任务名/work/` |
| 新任务（不用技能库） | 同样的工具，只是没有技能，用来对照 |
| 对比测试 | 同一个任务跑两遍（不用技能 / 用技能），出一张对比表 `jobs/compare_时间.md` |
| 看技能库 | 列出技能、脚本数、经验数、待审数 |
| 审核 | 逐条看 Qwen 记的经验、存的例子、起草的技能：y 确认 / n 删掉 / e 改写 |
| 导出待审汇总 | 写成 `review/待审汇总.md`，推到 GitHub 后可以让 Claude 帮忙审 |
| 自检 | 不需要 Qwen：技能能不能读、脚本能不能跑、工具循环通不通、评测题判分对不对 |
| 评测 | 用题库给 Qwen 打分：可以只跑某个技能的题，可以开技能 / 关技能 / 两种都跑对比 |

`自检.bat` 直接跑自检。命令行也行：`python -m qs run "任务"`、`python -m qs compare "任务"`。

需要：Ollama（带 tools 能力的 qwen 模型，有 vision 更好），Python 3.10 以上（或 uv）。没有第三方依赖。Blender 技能要装 Blender（自动在 Program Files、Steam、PATH 里找，找不到就在 config.json 写 `"blender": "路径"`）。

## 技能的结构

```
skills/<名字>/
  SKILL.md      头部 name / description / keywords；正文写步骤、检查方法、常见错误（80 行以内）
  scripts/      现成脚本，支持 --help。模型直接运行，不用读源码
  examples/     验证过的例子，模型照着改
  reference/    可选：参考资料
  LESSONS.md    已确认的经验（提交到仓库）
  LESSONS.pending.md  Qwen 新记的待审经验，只在本机，不提交（所以 git pull 不会被挡住）
skills/_drafts/ Qwen 起草的新技能，审核后才生效
```

`description` 决定技能会不会被选中，写清楚「什么时候用」。技能超过 25 个时，系统提示里只放和任务最相关的 25 个，其余由模型用 `list_skills` 搜。

现有技能：

| 技能 | 用途 |
|---|---|
| `csv-analysis` | CSV 统计、筛选、分组汇总、两表关联（可按生效日取当时的值） |
| `html-single-page` | 单文件网页，带检查脚本 |
| `windows-bat` | 一键启动 bat（先 git pull），带检查脚本 |
| `term-lock` | 术语锁定翻译：术语换成 `[[T01]]` 占位符，翻完检查再还原，术语一个字不变 |
| `log-errors` | 从大日志里切报错：同类合并计数，只给最新几段；几个日志按时间合并（自动换算时区） |
| `notes-search` | 本地笔记全文检索（SQLite FTS5，标准库自带），索引存在 `data/notes.db` |
| `excel-big` | 读 Excel：不装库、不开 Excel，流式读大文件；看结构、跨表搜索、筛选汇总、跨文件对照（像 VLOOKUP，能忽略大小写空格） |
| `blender-modeling` | 用 Blender 建模：qsbl 小函数库（基本体、布尔、打孔、摆放）、后台运行并检查尺寸/破面/干涉/悬空、四视图回传给 Qwen 看、导出 glb；查本机 Blender 接口名 |
| `code-reading` | 读大项目：全貌、搜索（可跳过注释）、定义大纲、按函数读、谁调用谁、调用链、交之前核对答案里的行号；支持 C/C++/Python/JS 等，能读 Shift-JIS |
| `sequence-diagram` | 时序图：Mermaid 写法、语法检查（行号 + 改法、拼错提醒）、纯 Python 渲染成 SVG / HTML |
| `skill-writer` | 写技能的规范，Qwen 起草新技能前看 |

## 评测题库

`evals/<技能>/<题目>/` 下每道题有：

| 文件 | 内容 |
|---|---|
| `task.txt` | 给 Qwen 的任务。不提技能名，顺便考它会不会自己选对技能 |
| `fixtures/` | 开始前拷进工作区的文件（日志、CSV、笔记……） |
| `check.py` | 判分脚本，看工作区里的结果文件，逐项给 PASS / FAIL |
| `solution/` | 参考答案，只用来确认判分脚本判得对 |

现在 34 道题（其中 3 道要 Blender，没装就自动跳过），其中 7 道难题（`python -m qs eval hard` 或菜单里输入 hard）：读真项目 QwenBlender 的深层调用、带行号核对的代码说明、订单按生效日取价、两个日志跨时区对时、笔记多跳拼帧、Excel 跨文件对照、修在新版 Blender 里跑不起来的旧 bpy 脚本。

菜单「评测」或者 `python -m qs eval --both` 跑完出报告 `jobs/eval_时间.md`：每题得分、轮数、出错次数、有没有选对技能、扣分明细，两种都跑时还有逐题对比。评测时 Qwen 记的经验会放进真技能库的待审区。

加新题后运行 `python -m qs evalcheck`：参考答案必须满分，什么都不做必须不及格。

## 给 Qwen 的工具

| 工具 | 作用 |
|---|---|
| `list_skills` / `load_skill` / `read_skill_file` | 查技能、加载技能、读技能里的例子和参考 |
| `run_skill_script` | 运行技能自带的脚本，工作目录是本次任务的工作区 |
| `record_lesson` | 修好一个错误后记经验（现象 + 改法），进待审区 |
| `save_example` / `draft_skill` | 存例子、起草新技能，都进待审区 |
| `list_files` / `read_file` / `write_file` / `edit_file` / `run_python` | 工作区里的文件操作和运行，写 .py / .json 时当场查语法 |
| `finish` | 结束 |

## 看图

技能脚本输出一行 `QS_IMAGE: 图片路径`，工具循环就会把这张图附给 Qwen 看（模型要有 vision 能力，没有就只给文字报告）。Blender 技能的四视图就是这么传的。只保留最近一组图，旧图会被移除，免得撑爆上下文。

## 设置

复制 `config.example.json` 为 `config.json` 再改。`num_ctx` 默认 32768：Ollama 自己的默认上下文很小，技能一加载就会被截掉。
