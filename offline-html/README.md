# 离线网页

`HTML-classroom` 和本仓库的网页，一个项目一个 html 文件，断网能用，体积压到最小，方便用手机下载。

[▶ 打开目录页](https://guangxianzhu.github.io/GeneralUsing/offline-html/)

## 在手机上用

三种方式，选一种：

| 方式 | 怎么做 |
|---|---|
| 全部下载 | 在目录页点「下载全部」，到「文件」里点一下 zip 解压，再用能运行网页程序的 App 打开里面的 html |
| 只下几个 | 在目录页点那一行右边的「下载」 |
| 不下载文件 | 在目录页点「存进这个浏览器」，等它数完。之后断网也能从目录页点开 |

iPhone 自带的文件预览不运行网页程序，直接点 html 看不到 3D，要用浏览器类 App 打开。

## 体积是怎么减下来的

```text
原来：网页代码 + 模型（base64，基本没压）
现在：网页代码 + 模型（重排字节 → LZMA） + 几 KB 的解压程序
```

- **模型无损**：打开时还原成和原来逐字节相同的数据，画面和操作不变。大的项目打开时会多等几秒解压。
- **多页课程合成一个文件**：力学课、机器听谁的、气体调压阀等，页面之间照常跳转。相同的代码和模型只存一份。
- **去掉联网字体**：换成系统自带字体。原来的页面在网络不好时会卡在等字体。
- **别墅**和**软件定义汽车**这类大场景，解压后占的内存和原版一样大，旧手机可能会卡。

## 重新打包

网页更新后跑一次。需要 Python 3.9+ 和 numpy，`HTML-classroom` 放在本仓库旁边：

```bash
pip install numpy
python3 tools/pack.py                       # 全部重打，约 10 分钟，没改过的模型走缓存
python3 tools/pack.py --only 01,13          # 只重打这几个，不更新目录页和 zip
python3 tools/pack.py /path/to/HTML-classroom
```

| 想改什么 | 改哪里 |
|---|---|
| 收录哪些项目、编号、分组 | `tools/projects.json` |
| 目录页 | `tools/catalog.html` |
| 压缩和还原 | `tools/codec.py`、`tools/decode.js`，两边要一起改 |
| 多页课程的外壳 | `tools/shell.html`、`tools/frame.js` |

打包时会先检查原网页和模型数据里有没有密钥，发现就停下。

`index.html`、`sw.js`、编号开头的 html 和 zip 都是生成的，不要手改。
