# 离线报告

27 篇中文报告，一篇一个 html 文件，图也在文件里，断网能看。内容有半导体、AI、手机、智商、历史教育、冷冻食品、思维学习、中美国力、AI 怎么改变各行各业、实用攻略、家庭代际思维和航空机械科普。

[▶ 打开目录页](https://guangxianzhu.github.io/GeneralUsing/offline-notes/)

## 在手机上用

三种方式，选一种：

| 方式 | 怎么做 |
|---|---|
| 全部下载 | 在目录页点「下载全部」，到「文件」里点一下 zip 解压，点里面的 html 就能看 |
| 只下几篇 | 在目录页点那一行右边的「下载」 |
| 不下载文件 | 在目录页点「存进这个浏览器」，等它数完。之后断网也能从目录页点开 |

存进浏览器的内容，更新后会留着。按钮显示「已存 26 / 27，点一下补齐」时，点一下只下载新增和改过的那几篇；没补齐之前，断网打开的是上次存的旧版。

iPhone 上 7 天没打开过这个网站，Safari 会自己清掉存的内容。把目录页添加到主屏幕，从那个图标打开再存，就能避开。想一直留着，用「全部下载」。

报告网页里没有程序，iPhone 自带的文件预览也能直接看。在文件预览里，「目录」和报告之间的链接可能点不动，退出来点另一个文件就行。

## 里面有什么

```text
offline-notes/
├─ index.html          目录页
├─ 01-….html ～ 27-….html
├─ 全部离线报告.zip    网页 + md 原文 + 图片
├─ md/                 md 原文，图片在 md/images/
└─ tools/              打包脚本
```

报告里的数据截至各篇开头写的日期，之后的变化没有跟进。

## 重新打包

改了 `md/` 里的内容后跑一次。需要 Node.js 22.2 以上，不用装包：

```bash
node tools/build.mjs          # 生成
node tools/build.mjs --check  # 检查，返回 0 表示已是最新
```

| 想改什么 | 改哪里 |
|---|---|
| 收录哪些报告、文件名、分组、日期 | `tools/catalog.json` |
| 目录页、页面名称 | `tools/catalog.html`、`manifest.webmanifest` |
| 桌面图标 | 改 `tools/icon.svg` 再导成 `icon-180.png`、`icon-192.png`、`icon-512.png`（或直接替换这三张图） |
| 报告页的样式 | `tools/page.html` |
| mermaid 流程图 | 画成 2 倍大小的 PNG 放进 `tools/mermaid/`，文件名按打包时的提示 |

打包时会检查密钥、本机路径、邮箱、缺图和指向仓库外的链接，发现就停下。

`index.html`、`sw.js`、编号开头的 html 和 zip 都是生成的，不要手改。Markdown 转换用 [marked](https://github.com/markedjs/marked)（MIT 许可），放在 `tools/vendor/`。
