# 中国大陆自研 DUV 光刻机现状报告

> 资料截至 2026-12-27，全部来自公开报道和厂商公开信息。
> 可信度标记：🟢 官方或厂商正式产品页、公示｜🟡 主流媒体或机构（多为匿名信源）、厂商自述｜🔴 自媒体或互相矛盾的说法

## 一、结论

**成熟档（KrF、i-line）已经能卖能用；最关键的浸没式刚开始小批量制造，还在客户验证阶段，今年目标约 5 台。镜头和光源是最大的短板。**

```
难度低 ─────────────────────────────────────────────▶ 难度高

 i-line        KrF          ArF 干式       ArF 浸没式       EUV
 365nm        248nm          193nm         193nm+水        13.5nm
 ≥280nm      ≥110nm         约 65~90nm     28nm 级         7nm 以下
───────────────────────────────────────────────────────────────
 ✅ 量产      ✅ 量产        ⚠️ 厂商称量产   🔧 小批量+验证    🧪 实验室原型
                            外界有质疑      今年约 5 台      没做出过芯片
```

（第三行是各档设备大致对应的工艺，EUV 不属于 DUV，放进来只作参照。）

三个最容易被误传的点：

1. **「上海微电子 28nm 光刻机已批量交付、良率 90%」是假消息。** 今年 5 月已被行业媒体[逐条反驳](https://finance.sina.com.cn/tech/roll/2026-05-11/doc-inhxktnm2728707.shtml)。
2. **「开始量产」指每年几台。** ASML 今年计划出货约 130 台浸没式，相差约 26 倍。
3. **「国产」目前没有做到全国产。** 据报道，样机用了蔡司镜头，部分关键零件来自日本。

## 二、先弄懂：为什么都盯着「浸没式」

光刻机像一台倒过来的投影仪，把电路图缩小后印到晶圆上。能印多细，看两件事：光的波长多短，镜头能收进多大角度的光。

```
   干式                     浸没式
  ┌──────┐                ┌──────┐
  │ 镜头 │                │ 镜头 │
  └──────┘                └──────┘
    空气                   ≈≈水≈≈   ← 水让镜头能利用角度更大的光
  ════════ 晶圆           ════════ 晶圆
```

公式：**最细线宽 ≈ k₁ × 波长 ÷ NA**

- **NA**：镜头的收光能力，越大越好。空气里到不了 1，加水后能到 1.35。
- **k₁**：工艺水平系数，越小越难做，理论下限 0.25。

统一取 k₁ = 0.3 粗算（NA 取典型值）：

| 类型 | 波长 | NA | 粗算线宽 |
|---|---:|---:|---:|
| KrF | 248nm | 0.80 | 约 93nm |
| ArF 干式 | 193nm | 0.93 | 约 62nm |
| ArF 浸没式 | 193nm | 1.35 | 约 43nm |

加一层水，线宽就细了约三成。ASML 把工艺压得更紧，量产机能做到 [38nm](https://www.asml.com/products/duv-lithography-systems/twinscan-nxt1980fi)。

**「28nm」是工艺代号**，这一代芯片上最细的线宽约为 38～45nm，所以浸没式曝光一次就够。再往下做 7nm，要把一层图拆成几次曝光（多重曝光），每次都得对准，套刻误差（层与层没对齐的偏差）会吃掉良率。

## 三、各档机型进展

| 档位 | 代表机型 | 公开指标 | 状态 | 可信度 |
|---|---|---|---|:---:|
| i-line | 上海微电子 SSB800 | 280nm 及以上 | [厂商称已规模量产](https://www.trendforce.com/news/2026/11/09/news-chinas-smee-showcases-lithography-systems-with-90-localized-parts-claims-10m-wafers-processed/) | 🟡 |
| KrF | 上海微电子 SSC800 | 110nm 及以上，[套刻 15nm](https://tomshardware.com/tech-industry/semiconductors/chinese-chipmaking-tool-roadmap-examined) | 2025-12 [公示成交 1 台，约 1.1 亿元](https://finance.sina.com.cn/tech/digi/2025-12-25/doc-inhczakm3567006.shtml) | 🟢 成交<br>🟡 性能 |
| ArF 干式 | 上海微电子 SSA600 | 90nm 级 | 厂商称 2025-05 [量产](https://fabs-china.pranaykotas.com/equipment-firms/smee.html)；也有媒体称它[从未形成持续销售](https://www.tomshardware.com/tech-industry/semiconductors/shanghai-aishengna-named-as-the-maker-of-chinas-first-domestic-immersion-duv-scanners) | 🟡 有争议 |
| ArF 浸没式 | 爱晟纳／宇量昇，以及 SSA800 | 28nm 级，单次曝光 | [小批量制造，仍需继续测试](https://live.euronext.com/en/financial-news/exclusive-china-starts-production-home-grown-immersion-duv-chipmaking-tools-source) | 🟡 |

补充：

- **进博会数据**：上海微电子 11 月展出 SSC800／SSB800 的[透明剖面模型](https://unwire.hk/2026/11/11/smee-ssc800-ssb800-ciie-lithography/top-news/)，自称累计处理超 1000 万片晶圆、有效运行率超 92%、关键零件国产化率超 90%。这些数字没有第三方验证，而且**只针对干式机型**，不能套到浸没式上。
- **2024 年工信部目录**：列出的 ArF 机型为分辨率 ≤65nm、套刻 ≤8nm。当时网上误传成「能造 8nm 芯片」，[套刻精度和工艺节点是两回事](https://www.rfa.org/mandarin/shishi-hecha/hc-china-makes-8nm-chips-fact-check-09242024181851.html)。

## 四、浸没式：谁在做，做到哪了

### 公司关系

```mermaid
flowchart TD
    SMEE["上海微电子 SMEE<br/>干式光刻机"]
    YLS["宇量昇<br/>2022 年成立，浸没式样机"]
    ASN["上海爱晟纳<br/>2023 年成立，注册资本 70 亿元，国资"]
    AMIES["芯上微装<br/>封装光刻机"]
    FAB["中芯国际、华虹、长鑫存储"]
    SMEE -->|"浸没式技术和团队"| YLS
    SMEE -->|"拆出封装业务"| AMIES
    SMEE -->|"部分团队"| ASN
    YLS -->|"团队并入"| ASN
    ASN -->|"计划交付"| FAB
```

整理自 [路透社](https://live.euronext.com/en/financial-news/exclusive-china-starts-production-home-grown-immersion-duv-chipmaking-tools-source)、[Asia Times](https://asiatimes.com/2026/07/chinas-duv-lithography-still-lags-asml-by-four-generations/) 和 [SMEE 资料页](https://fabs-china.pranaykotas.com/equipment-firms/smee.html)。中国业内分析认为，这三家做浸没式的其实是同一批工程师，机器与 SSA800 相近。各公司都没有公开确认。

### 时间线

| 时间 | 事件 | 可信度 |
|---|---|:---:|
| 2023-12 | 上海微电子的股东张江集团发文称 28nm 光刻机研制成功，[很快改掉了这句话](https://www.trendforce.com/news/2023/12/22/news-reports-of-smee-successfully-developing-28nm-lithography-machine-original-source-deleted-shortly-after/) | 🔴 |
| 2025-09 | 《金融时报》：中芯国际在测试宇量昇的浸没式样机，[目标 2027 年进产线](https://asiatimes.com/2026/07/chinas-duv-lithography-still-lags-asml-by-four-generations/) | 🟡 |
| 2026-03 | 有报道称上海微电子表示 28nm 浸没式处于[客户验证最后阶段](https://www.trendforce.com/news/2026/09/08/news-huawei-reportedly-backs-chinas-duv-drive-with-12-systems-targeted-by-end-2026-smic-testing-underway/)，与下一行矛盾 | 🔴 |
| 2026-05 | 行业媒体：SSA800 [没进任何商业晶圆厂](https://finance.sina.com.cn/tech/roll/2026-05-11/doc-inhxktnm2728707.shtml)，仍在研发中心测试 | 🟡 |
| 2026-07 | The Information 与路透社：[开始制造](https://live.euronext.com/en/financial-news/exclusive-china-starts-production-home-grown-immersion-duv-chipmaking-tools-source)，2026 年约 5 台，2027 年约 20 台 | 🟡 |
| 2026-09 | 《金融时报》：华为居中协调，中芯和华为产线都在测试；[镜头据称来自蔡司](https://thenextweb.com/news/huawei-china-duv-lithography-yuliangsheng-zeiss-lenses) | 🟡 |
| 2026-12 | 没有查到「首批 5 台已交付」的确认报道 | — |

**产量有两个版本**：The Information 说今年约 5 台，《金融时报》说 [12 台](https://www.trendforce.com/news/2026/09/08/news-huawei-reportedly-backs-chinas-duv-drive-with-12-systems-targeted-by-end-2026-smic-testing-underway/)。行业分析机构 SemiAnalysis 听到的也是[今年只能出 5 台](https://newsletter.semianalysis.com/p/congress-is-sleepwalking-into-war)，原因是镜头和图像传感器缺货。本报告采用 5 台。

## 五、和 ASML 差多少

| 项目 | 国产浸没式 | ASML 2008 年的 NXT:1950i | ASML 在售的 NXT:1980Fi |
|---|---|---|---|
| 每小时晶圆数 | 约 150 片 🔴 | [200 片以上](https://asml.com/en/news/press-releases/2008/asml-launches-the-twinscan-nxt1950i-immersion-lithography-system)（设计值） | [330 片](https://www.asml.com/products/duv-lithography-systems/twinscan-nxt1980fi) |
| 套刻精度 | 2.3～2.5nm 🔴（测量条件不明） | 2.5nm（同一卡盘） | 2.5nm（不同机台之间，更难） |
| 年产量 | 约 5 台（2026 年目标） | — | 浸没式全系列[约 130 台](https://xenospectrum.com/en/china-duv-asml-production-gap/) |
| 长期稳定性 | 没有公开数据 | 已由量产验证 | 已由量产验证 |

国产两项性能来自[媒体对 SSA800 的转述](https://finance.sina.com.cn/tech/roll/2026-05-11/doc-inhxktnm2728707.shtml)，厂商没有公布过实测值。

**怎么读这张表**：

- **套刻接近，要打折看。** 样机在最佳状态测出 2.5nm，和几十台机器连续跑几个月都保持 2.5nm，难度差很多。
- **产能差一半以上。** 按 150 对 330 算，同样时间只能处理约 45% 的晶圆。
- **整体水平大约对应 ASML 2008 年的机型**，[《金融时报》](https://news.lavx.hu/article/china-s-chip-tool-push-reaches-low-volume-duv-production-as-euv-prototype-remains-untested)也拿这一款作参照。

**存量差距更大**：到 2026 年一季度，中资晶圆厂已进口约 [343 台](https://www.trendforce.com/news/2026/12/23/deep-dive-match-act-puts-chinas-duv-access-in-focus-how-well-stocked-are-cxmt-and-ymtc) ASML 浸没式设备。今年 5 台国产机约等于其中的 1.5%。

## 六、卡在哪：按子系统拆开看

| 子系统 | 作用 | 国内主要单位 | 现状 | 短板程度 |
|---|---|---|---|:---:|
| 投影物镜 | 把图案缩小成像 | 长春光机所、茂莱光学、福晶科技分拆出的 Zhiqi Photonics | 据报道样机用[蔡司镜头](https://thenextweb.com/news/huawei-china-duv-lithography-yuliangsheng-zeiss-lenses)。蔡司称只卖给 ASML，业内人士说可能来自二手市场 | 🔥🔥🔥 |
| 光源 | 发出 193nm 激光 | 科益虹源 | 供应过旧款机型，正在配合 28nm 机型；浸没式要的高功率版[仍在验证](https://note.com/jiraygyo/n/nd315088756c7) 🔴 | 🔥🔥🔥 |
| 双工件台 | 一边测量一边曝光，高速对准 | 华卓精科 | 有样机，量产能力没有公开证据 | 🔥🔥 |
| 浸没系统 | 控制镜头下的水膜 | 启尔机电 | 国内有自研，部分密封件和流量传感器据称[仍靠进口](https://note.com/jiraygyo/n/nd315088756c7) 🔴 | 🔥🔥 |
| 整机集成 | 让上面这些同时稳定工作 | 爱晟纳／宇量昇 | 正在客户处验证 | 🔥🔥🔥 |

- **国产化率**：媒体说 SSA800 [约 70%](https://asiatimes.com/2026/07/chinas-duv-lithography-still-lags-asml-by-four-generations/)，也有 85% 以上的说法，统计口径都没公开。缺的恰好是最难的几样，所以百分比参考价值很低。
- **日本零件**：多家媒体提到[关键零件来自日本](https://www.trendforce.com/news/2026/07/28/news-china-reportedly-starts-mass-producing-immersion-duv-tools-smic-hua-hong-cxmt-deliveries-expected-this-year/)，没有一家说清楚是哪些。
- **交付拖延的原因有两种说法**：一种归因于[国内供应商](https://www.trendforce.com/news/2026/07/28/news-china-reportedly-starts-mass-producing-immersion-duv-tools-smic-hua-hong-cxmt-deliveries-expected-this-year/)，一种归因于[日本零件](https://tomshardware.com/tech-industry/semiconductors/chinese-chipmaking-tool-roadmap-examined)。

### 有了光刻机，还要配套

[Tom's Hardware 的整理](https://www.tomshardware.com/tech-industry/semiconductors/shanghai-aishengna-named-as-the-maker-of-chinas-first-domestic-immersion-duv-scanners)：

- **涂胶显影机**：东京电子 2022 年占全球约 89%。国内芯源微已有 28nm 级能力。
- **浸没式光刻胶**：日本四家合计占 72.5%，中国厂商不到 1%。

## 七、外部环境：美国新法案

《MATCH 法案》12 月 21 日前后在国会通过。截至 12 月 25 日的报道，特朗普说[送到就签](https://nltimes.nl/2026/12/25/us-president-trump-sign-chip-export-law-cut-asml-revenue-10)，还没查到已签署的消息。

内容要点（[TrendForce 整理](https://www.trendforce.com/news/2026/12/23/deep-dive-match-act-puts-chinas-duv-access-in-focus-how-well-stocked-are-cxmt-and-ymtc)）：

- 浸没式设备对华出口，默认拒绝。
- 已装在中国的设备，维修也要美国许可。

对国产光刻机的影响有两面：

| 方向 | 影响 |
|---|---|
| 推动 | 晶圆厂买不到、修不了 ASML，更愿意给国产机试错机会。这正是国产设备最缺的 |
| 拖累 | 进口镜头和零件更难拿到，5 台到 20 台的爬坡更难 |

短期缓冲：据报道，长江存储和长鑫存储囤的设备[够扩产三年](https://thenextweb.com/news/huawei-china-duv-lithography-yuliangsheng-zeiss-lenses)。真正着急的是维修和备件。

## 八、什么时候能真正顶上

| 来源 | 预测 |
|---|---|
| [瑞银](https://www.trendforce.com/news/2026/09/02/news-chinas-duv-could-reach-high-volume-production-in-2-5-years-euv-reportedly-unlikely-within-a-decade) | 浸没式 DUV 2～5 年内大批量生产；EUV 十年内难 |
| [伯恩斯坦分析师](https://thenextweb.com/news/huawei-china-duv-lithography-yuliangsheng-zeiss-lenses) | 接近 ASML 的生产效率还要好几年 |
| [AI Futures Project](https://www.tomshardware.com/tech-industry/semiconductors/shanghai-aishengna-named-as-the-maker-of-chinas-first-domestic-immersion-duv-scanners) | 能做 7nm、商业上划算的国产浸没式：2032～2038 年，中位数 2035 年 |

几家说的目标不同：瑞银说的是「能成批造」，AI Futures 说的是「能做 7nm 而且划算」，后者难得多。

**本报告的判断**（推测）：

- **2027 年**：重点在验证。能交出 10～20 台并有客户复购，就算大进展。
- **2028～2030 年**：有机会在 28nm 及更成熟的产线承担一部分生产。
- **7nm**：短期主力仍是已经进口的 ASML 设备。

### 以后看新闻，盯这五个信号

1. **客户复购**：第二批订单比「首台交付」重要得多。
2. **实测数据**：在客户产线上连续运行的套刻精度、每小时片数、平均故障间隔。
3. **镜头换成国产**：替代蔡司镜头的产品通过验证。
4. **高功率光源定型**：浸没式专用光源稳定供货。
5. **2027 年实际台数**：离 20 台差多少。

看到「良率 95% 的光刻机」可以直接划走：良率是芯片的指标，光刻机没有这一项。

## 九、资料的局限

- 浸没式的核心信息基本来自匿名信源，路透社询问的相关公司均未回应。
- The Information 和《金融时报》原文需付费，本报告引用的是路透社、TrendForce、TNW 等转述。
- 子系统一节的信源最弱，光源和浸没系统的细节主要来自一篇日文个人分析文章。
- 第八节的年份判断是推测，新的交付或管制消息都可能改变它。
