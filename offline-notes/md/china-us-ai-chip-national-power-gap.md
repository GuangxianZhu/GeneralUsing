# 中美差距估计：AI、半导体和未来国力

> 资料截至 2026-12-29，全部来自公开信息。
> 可信度标记：🟢 官方数据、当事方公布或原始数据集｜🟡 媒体报道、机构估算｜🔵 本报告的计算或推测
> 利益说明：本报告由 Claude 撰写，它的开发商 Anthropic 是美国 AI 公司，图 1 里靠前的几个模型就是它家的。AI 部分请留意这一点。

## 一、结论

**AI 模型差半年左右，芯片制造差 5～6 年，光刻机差 10 年以上。国力上，中国的产量已经超过美国，按汇率算的 GDP 是美国的三分之二。2035 年最可能走到 75%～80%，超过美国最早也要 2040 年前后。**

| 问题 | 现在 | 2030 年 🔵 | 2035 年 🔵 |
|---|---|---|---|
| AI 模型落后多久 | 6～8 个月 | 半年到 1 年 | 几个月到 1 年 |
| 先进芯片代工落后多久 | 5～6 年 | 5～7 年 | 3～6 年，看 EUV |
| 中国 GDP 是美国的多少（按汇率） | 66% | 约 71% | 约 78% |
| 中国人均 GDP 是美国的多少 | 16% | 约 18% | 约 20% |

最容易看错的三点：

1. **技术领先变成国力，速度很慢。** 美国有研究估计，AI 到 2035 年只让美国 GDP 多出约 1.5%。
2. **汇率和物价的影响比技术大。** 中国 GDP 占美国的比例从 2021 年的 77% 掉到 2025 年的 63%，主要是汇率和物价造成的，这几年中国的实际增速一直不慢。
3. **“美国半导体”其实是一个联盟。** 最先进的芯片主要在台湾造，光刻机靠荷兰，高速内存靠韩国，很多设备和材料靠日本。

## 二、AI 差多少

![各自最强模型的总分](images/china-us-gap/ai-score-gap.png)

### 模型：差半年左右，最近在拉大

研究机构 Epoch AI 把几十种测试合成一个总分。🟢 [原始数据](https://epoch.ai/data/eci_scores.csv)，下面的差距是本报告算的。🔵

| 时间 | 中国最强 | 差几分 | 落后多久 |
|---|---|---|---|
| 2025 年 1 月 | DeepSeek-R1 | 2.4 | 约 1 个月 |
| 2026 年 7 月 | Kimi K3 | 5.3 | 约 4 个月 |
| 2026 年 12 月 | Kimi K3.1 Pro | 16.3 | 约 8 个月 |

“落后多久”的算法：美国多久以前就有了不比它弱的模型。

其他机构的看法有高有低：

- Counterpoint 估计[只差 2～4 个月](https://finance.yahoo.com/technology/ai/articles/exclusive-chinas-ai-chips-2-043004294.html)。🟡
- 美国政府的测评机构今年 4 月测 DeepSeek V4 Pro，结论是[落后约 8 个月](https://www.nist.gov/news-events/news/2026/05/caisi-evaluation-deepseek-v4-pro)。🟢

中国的特点是大多数强模型公开给大家下载，美国的顶尖模型基本不公开。所以在“全世界能随便用的模型”里，中国常常是第一梯队。

### 算力：差 6～8 倍，这是 AI 里最大的短板

算力就是能同时干活的芯片总量，相当于厨房里灶台的数量。

| 项目 | 美国 | 中国 | 倍数 |
|---|---|---|---|
| 2022 年到 2026 年 6 月新到的 AI 算力（折合 H100） | 1980 万颗 | 260 万颗 | 约 7.6 倍 |
| 2026 年大型云公司的投资 | 7850 亿美元以上 | 约 1400 亿美元 | 约 6 倍 |

算力来自 [Epoch AI](https://epoch.ai/latest/introducing-the-ai-chip-imports-explorer)，中国的数字误差很大，可能在 190 万～420 万之间，走私进来又没有申报的不算在内。🟡 投资来自[穆迪](https://technode.global/2026/08/28/chinese-hyperscalers-ramp-up-ai-spending-but-trail-us-rivals-moodys/)。🟡 高盛对中国的估计更低，约 1020 亿美元。

差距还在扩大：2026 年上半年，全球新增算力有 78% 去了美国，前几年大约是 60%。

### 中国占优的两项：人和电

- **人**：卡内基基金会统计顶级 AI 会议 NeurIPS 2025 的作者，[40.6% 在中国工作，34.2% 在美国](https://aiweekly.co/alerts/carnegie-china-passes-us-as-top-ai-talent-hub-406-to-342)，中国第一次超过美国。🟡 出国的人里，去美国的仍然远多于回流的。
- **电**：2025 年中国用电 10,573 太瓦时，美国 4,536，[中国是美国的 2.3 倍](https://ember-energy.org/latest-insights/global-electricity-review-2026/major-countries-and-regions)。🟢 数据中心很吃电，美国不少项目卡在接电上。

### 小结

**中国有人、有电，缺芯片。** 所以 AI 的长期差距，最后还是要看半导体。

## 三、半导体差多少

![各环节落后年数](images/china-us-gap/tech-lag-years.png)

做芯片像开餐馆：最下游是菜（AI 模型），往上是厨师的手艺（芯片制造），再往上是造灶台的工厂（设备）。**菜可以很快学会，造灶台的功夫要攒几十年。**

| 环节 | 落后多久 | 依据 |
|---|---|---|
| NAND 闪存（手机里存照片的） | 约 1 年 | [韩国行业协会的估计](https://cloudnews.tech/south-korea-warns-of-chinas-progress-a-year-behind-in-nand-two-in-dram/) 🟡 |
| HBM（给 AI 芯片喂数据的高速内存） | 约 3 年 | SK 海力士 2024 年 3 月[量产 HBM3E](https://news.skhynix.com/sk-hynix-begins-volume-production-of-industry-first-hbm3e/)，长鑫 2026 年 11 月起步 🔵 |
| AI 芯片 | 2～4 年 | Counterpoint 说约 2 年，[Epoch AI](https://epoch.ai/publications/huaweis-roadmap-to-2031) 说 3～4 年 🟡 |
| DRAM（电脑手机的内存） | 2～6 年 | 韩国协会说约 2 年，[另一家研究机构](https://faxiangongchang.com/en/reports/china-memory-chip-2026)说 4～6 年 🟡 |
| 先进逻辑代工（造手机和 AI 芯片） | 5～6 年 | 中芯国际联合创始人谢志峰[自己的估计](https://www.vlsi.kr/en/smic-5-years-behind-tsmc-gap-en/)，和拆解结果对得上 🟡 |
| EUV 光刻机 | 10～15 年 | 瑞银说至少 10 年，[蔡司估计约 15 年](https://global.eefocus.com/article/2026-semiconductor-equipment-review-domestic-equipment-tiers-and-gaps-behind-numerous-domestic-firsts.html) 🟡 |
| 浸没式 DUV 光刻机 | 14～18 年 | [美国智库按 28 纳米节点算约 14 年](https://techstatecraft.org/duv/)；国产机大致相当于 ASML [2008 年的机型](https://www.techtimes.com/articles/325392/20260824/goldman-sees-china-34-short-chip-self-sufficiency-2035-smic-yield-fragile-key.htm)，算下来约 18 年 🟡 |

### 代工：做得出来，做不多，也不便宜

- 中芯国际最新的 N+3 工艺用在麒麟 9030 上。拆解测出的密度[略高于台积电 2020 年底量产的 N6](https://www.vlsi.kr/en/smic-5-years-behind-tsmc-gap-en/)，但[比真正的 5 纳米差一大截](https://www.techinsights.com/blog/smic-n3-confirmed-kirin-9030-analysis-reveals-how-close-smic-5nm)。🟡
- 台积电的 2 纳米 2025 年第四季度已经量产。
- 高盛估计，中芯先进工艺的合格率今年约 23%，台积电在 90% 以上。合格率就是做出来的芯片里能用的比例，它直接决定成本。🟡
- 2026 年第三季度，全球代工收入台积电占 74.0%，中芯占 5.1%。🟡

### 设备：清洗和去胶走在前面，光刻垫底

国产化率，就是中国工厂买的设备里国产占多少。下面是[同一份研究](https://faxiangongchang.com/en/reports/china-semiconductor-equipment-2026)的估计：🟡

| 设备 | 2025 年 | 2030 年预测 |
|---|---|---|
| 去胶（洗掉用完的感光胶） | 65%～70% | 约 80% |
| 单片清洗 | 50%～55% | 约 66% |
| 刻蚀（把图形刻进去） | 30%～35% | 44% 以上 |
| CMP（把晶圆磨平） | 28%～35% | 约 48% |
| 量测检测 | 12%～15% | 约 28% |
| 涂胶显影 | 10%～12% | 约 26% |
| 离子注入 | 10%～12% | 约 23% |
| 光刻 | 不到 5% | 约 10%，偏乐观 |

各家统计口径差很多。比如刻蚀，另一家日本机构按销售额算，2026 年第二季度[已经到 41%](https://global.eefocus.com/article/chinas-etching-equipment-domestication-rate-hits-41-in-q2-2026-match-act-ties-export-controls-to-75-self-sufficiency-threshold.html)。看排名和方向就好，别纠结个位数。

北方华创 2025 年[排到全球设备商第五](https://www.trendforce.com/news/2026/02/02/news-three-chinese-chip-toolmakers-reportedly-enter-global-top-20-as-naura-rises-to-fifth-by-sales/)（按预估销售额）。除了光刻，其他设备追得很快。

### 中国已经强的地方：成熟工艺

28 纳米和更老的芯片，用在汽车、家电、工业设备里，用量极大。TrendForce 预测中国占全球这类产能的比例会从 2024 年的 33% [升到 2027 年的 45%](https://asiaai.fyi/china-mature-node-foundry-capacity-share-trendforce/)。🟡

所以美国有尖端，中国有产量，双方手里都有能卡对方的东西。

## 四、技术差距往后怎么走

### 2030 年前：芯片差距很难缩小

- **没有 EUV。** 路透社报道过深圳的原型机，目标是 [2028～2030 年做出能用的芯片](https://www.techtimes.com/articles/325392/20260824/goldman-sees-china-34-short-chip-self-sufficiency-2035-smic-yield-fragile-key.htm)。🟡 样机出芯片到大规模量产，通常还要好几年。
- **台积电也在往前跑。** 中国进一步，前面的人也进一步。
- **美国还在收紧。** 国会已通过《2026 年出口管制现代化法案》，特朗普[不签字但放行](https://www.cnbc.com/2026/12/27/trump-chip-export-control-bill.html)。有媒体说 [12 月 28 日已成为法律](https://theinference.org/article/cadence-s-worst-day-since-2008-priced-a-rule-commerce-has-not-written)，也有媒体说是 1 月 1 日，本报告没查到官方公告。

### 2035 年：高盛给了一个乐观的算法

[高盛估计](https://www.techtimes.com/articles/325392/20260824/goldman-sees-china-34-short-chip-self-sufficiency-2035-smic-yield-fragile-key.htm)，7 纳米和更先进的芯片，中国的缺口会从 2025 年的 92% 降到 2035 年的 34%。🟡

它有个很重的前提：合格率要从 23% 升到 75%，而且是在没有 EUV 的情况下。

**本报告的判断：2035 年中国大概率能解决“够不够用”，解决不了“是不是最好”。** 🔵 够用就能支撑大部分 AI 应用、汽车和军工，最好的模型和手机芯片仍会落后几年。

### AI 模型：会一直咬在后面

过去两年，中国每次出新的最强模型，都落后美国 1～8 个月，没有被甩开，也没有超过。🔵 原因是：

- 追的人能看到答案：论文、产品效果都是公开的。
- 领先的人算力多：每次快被追上，就用更大的训练拉开。

这两股力会继续互相抵消。**能打破平衡的只有两件事：中国拿到足够的算力，或者 AI 能自己改进自己，让领先者越跑越快。** 后一种情况对算力多的一方有利。

## 五、国力现在差多少

![中国是美国的几倍](images/china-us-gap/power-ratios.png)

| 项目 | 中国 | 美国 | 年份和来源 |
|---|---|---|---|
| 工业机器人年安装量 | 35.4 万台 | 3.84 万台 | 2025 年，[国际机器人联合会](https://thenextweb.com/news/industrial-robots-world-robotics-2026-china-59-eu-falls) 🟢 |
| 制造业产出 | 4.65 万亿美元 | 2.90 万亿美元 | 2024 年，[世界银行](https://data.worldbank.org/indicator/NV.IND.MANF.CD?locations=CN-US) 🟢 |
| GDP（扣掉物价差异） | 41.3 万亿 | 30.8 万亿 | 2025 年，[世界银行](https://data.worldbank.org/indicator/NY.GDP.MKTP.PP.CD?locations=CN-US) 🟢 |
| 研发投入（扣掉物价差异） | 1.03 万亿 | 1.01 万亿 | 2024 年，[经合组织，媒体转述](https://agentictribune.com/article/20261014-china-s-r-d-spending-matches-u-s-on-ppp-measure-but-gaps-remain-in-basic-science) 🟡 |
| 亚洲影响力得分 | 73.6 | 78.9 | 2026 年，[洛伊研究所](https://www.lowyinstitute.org/publications/2026-asia-power-index-report/us-china-gap-narrows) 🟢 |
| GDP（按汇率） | 21.6 万亿美元 | 32.7 万亿美元 | 2026 年，[英国 Cebr](https://cebr.com/wp-content/uploads/2026/12/WELT-2027.pdf) 🟡 |
| 军费 | 3360 亿美元（估计） | 9540 亿美元 | 2025 年，[SIPRI](https://www.sipri.org/sites/default/files/2026-04/2604_milex_2025.pdf) 🟢 |
| 人均 GDP | 1.54 万美元 | 9.53 万美元 | 2026 年，Cebr 🟡 |

用电和 AI 算力的数字见第二节。

两种 GDP 为什么差这么多？同样一碗面，上海卖 20 元，纽约卖 20 美元。按汇率算，纽约那碗“值”七倍；扣掉物价差异算，两碗一样。

- 看**在国内能办多少事**（盖楼、造船、发工资），用扣掉物价差异的。
- 看**在国外能买多少东西**（买设备、投资、对外影响力），用按汇率的。

洛伊指数的差距是 2018 年开始统计以来最小的。它自己的解释是：主要因为美国失分，伊朗战争和盟友关系拖了后腿。它只衡量在亚洲的影响力，放到全球，美国的优势会更大。🔵

## 六、国力以后怎么走

![三种情景](images/china-us-gap/gdp-scenarios.png)

### 三种情景

算法很简单：每年中国比美国多长几个百分点，一直乘下去。🔵

| 情景 | 中国每年多长 | 2035 年 | 2045 年 | 什么时候追平 | 主观概率 |
|---|---|---|---|---|---|
| 中国顺利 | 3.0% | 86% | 116% | 约 2040 年 | 20% |
| 基准 | 1.9% | 78% | 94% | 约 2048 年 | 55% |
| 美国更强 | −0.5% | 63% | 60% | 追不上 | 25% |

概率对应的是 2035 年落在 82% 以上、68%～82%、68% 以下。这是我的主观估计，没有公式能算出来。

每种情景里发生了什么：

- **中国顺利**：国产芯片够用，房地产见底，老百姓敢花钱，人民币升值。
- **基准**：中国每年长 4% 左右，美国 2% 左右，汇率变化不大。
- **美国更强**：AI 真的让美国效率大涨，中国物价长期上不去，人民币偏弱。这种情况近几年就出现过：2021～2025 年，这个比例平均每年掉 4.6%。

### 专业机构怎么看

| 机构 | 预测 |
|---|---|
| [国际货币基金组织，第三方整理](https://gdpindex.org/world/largest-economies-2030/) | 2030 年到 70% |
| [Cebr，2026 年 12 月](https://cebr.com/wp-content/uploads/2026/12/WELT-2027.pdf) | 2041 年到 88%，2048 年超过，2072 年又被美国反超 |
| [牛津经济研究院，网友转述](https://x.com/Unveiled_ChinaX/status/2114155997912822146) | 2040 年约 84%，追不上 |
| [吉姆·奥尼尔的智库](https://polandinsight.com/world-economy-2050-china-us-india-brics-projections-43600/) | 2044 年超过 |

**这类预测的历史成绩很差。** 同样是 Cebr，2020 年说中国 [2028 年就能超过](https://thehill.com/policy/finance/531688-china-expected-to-surpass-us-economy-in-2028-analysis/)，去年改成 2045 年，今年又改成 2048 年。所以看到“某某年超越”的新闻，记住方向就行，年份别当真。

### 拖后腿的事，两边都有

**中国最大的问题是人口。** 下面是联合国 2024 年版的中位预测，[数据整理自 Our World in Data](https://ourworldindata.org/grapher/population-with-un-projections?country=CHN~USA)：🟢

| 25～64 岁人口 | 2025 年 | 2035 年 | 2050 年 |
|---|---|---|---|
| 中国 | 8.23 亿 | 7.61 亿（−8%） | 6.63 亿（−19%） |
| 美国 | 1.78 亿 | 1.83 亿（+3%） | 1.89 亿（+6%） |

中国 65 岁以上的人会从 2.1 亿增加到 2035 年的 3.1 亿。2025 年只出生了 [792 万人](https://www.pbs.org/newshour/world/chinas-population-falls-again-as-birth-rate-drops-to-lowest-since-1949)，一年少了约 17%。机器人能补一部分工人，补不了消费者。

**美国最大的问题是债和内耗。** Cebr 估计 2026 年美国政府债务是 GDP 的 127%，赤字 8.5%，利息越来越重。增长又很依赖 AI 投资，如果投下去赚不回来，回旋余地不大。中国的政府债务也到了 104%，赤字 8.0%，并不轻松。🟡

### AI 能不能改变结局

- 沃顿商学院的模型：到 2035 年，AI 让美国 GDP [多出约 1.5%](https://budgetmodel.wharton.upenn.edu/p/2025-09-08-the-projected-impact-of-generative-ai-on-future-productivity-growth/)。🟡
- 更乐观的研究能到 10% 甚至更多，各家差别极大。

按 1.5% 算，就算好处全归美国，中国的比例也只少 1 个百分点左右。🔵 按 10% 算，会少 7 个百分点，相当于把追平时间推迟约 5 年。

**真正拉开国力的，是谁先把 AI 用进工厂、医院、军队和政府。** 美国强在软件和服务业，中国强在工厂和机器人。这场比赛刚开始，现在下结论太早。

## 七、2035 年最可能的样子 🔵

| 领域 | 谁领先 | 有多大把握 |
|---|---|---|
| 最强 AI 模型 | 美国，领先几个月到 1 年 | 中 |
| AI 在制造业的应用 | 中国 | 中 |
| 最先进芯片 | 美国加盟友，领先 3～6 年 | 中高 |
| 成熟芯片 | 中国，产量第一 | 高 |
| 光刻机 | 荷兰，明显领先 | 高 |
| 制造业总量 | 中国，仍是美国的 1.5 倍左右 | 高 |
| GDP（按汇率） | 美国 | 中高 |
| 人均收入 | 美国，差距仍有约 5 倍 | 高 |
| 全球军力和盟友 | 美国，优势缩小 | 中 |
| 西太平洋的军事力量对比 | 接近，或中国占优 | 低 |

**一句话：两强并立，谁也甩不开谁。** 美国占尖端、金融和盟友，中国占产量、工程速度和供应链。

## 八、什么事会推翻这些判断

| 事件 | 影响 |
|---|---|
| 国产 EUV 在 2030 年前稳定量产 | 代工差距缩短 2～3 年，中国情景上调 |
| 台海发生冲突 | 所有预测作废，双方和全世界一起掉 |
| AI 能大幅加快 AI 自己的研发 | 算力多的一方越跑越快，利好美国 |
| 美国 AI 投资泡沫破裂 | 美国增长放慢，算力差距缩小 |
| 中国长期物价低迷、人民币走弱 | 走向“美国更强”的情景 |
| 中美谈成，芯片放开 | AI 差距缩小，国产芯片的动力减弱 |

最后一条有过苗头：12 月中旬中方说特朗普[愿意多卖芯片](https://www.cnbc.com/2026/12/16/us-export-more-chips-china.html)，但美国官员说出口政策没有变化。

## 九、和半导体设备行业的关系

1. **清洗是国产替代最快的主要设备之一。** 单片清洗已过半，新对手会先从成熟工艺抢单，再往先进工艺走。
2. **最难被替代的部分在先进工艺和长期稳定性。** 洗得干净只是入场券，几个月不出异常、出了问题能很快查到原因，才是老厂商的优势。🔵
3. **控制和故障诊断的经验会更值钱。** 设备越复杂，能查清故障原因的人越难替代。🔵
4. **短期看许可。** 出口管制新法会列出受限工厂和设备，设备维修也要许可，规则最晚明年 5 月底前后出来，法案允许延期一次。

## 十、每年看这 5 个数就够了

| 看什么 | 现在 | 说明什么 |
|---|---|---|
| 中国最强模型落后几个月 | 约 8 个月 | 超过 12 个月，说明算力短板开始起作用 |
| 中芯先进工艺合格率 | 约 23%（高盛估计） | 到 50% 以上，“够用”就有戏 |
| 国产 HBM 合格率 | 20%～40%，各家说法不一 | 决定能造多少训练用芯片 |
| 国产 EUV 有没有做出能用的芯片 | 还没有 | 决定 2035 年的上限 |
| 中国 GDP 占美国的比例 | 66% | 连续两年低于 63%，偏向“美国更强” |

## 十一、资料说明

- **读了原始数据或原文的**：Epoch AI 总分数据、世界银行、联合国人口预测（经 Our World in Data）、Cebr 2027 年版的中美两国章节、洛伊指数的中美章节。
- **只读了转述或检索摘要的**：高盛、牛津经济研究院、穆迪、Counterpoint、TrendForce、卡内基、经合组织、SIPRI、韩国行业协会、沃顿商学院、国际货币基金组织。
- **设备国产化率**来自一家商业研究机构，它自己说预测误差有 15%～20%。
- **“落后几年”没有统一算法。** 有的比第一次做出来的时间，有的比大规模量产的时间，不同环节之间只能粗略比较。
- **GDP 衔接处有误差**：2025 年及以前用世界银行，2026 年用 Cebr，图上 2025～2026 年的回升有一部分来自来源不同。
- **与旧报告的差别**：[昇腾那篇](china-ai-huawei-ascend-report.md)写长鑫 HBM3E 合格率约 40%，这次又查到 [20%～30%](https://chipdispatch.com/articles/cxmt-banks-19-6b-in-nine-months-as-china-s-memory-ramp-hits-hbm-wall) 的说法，两个都是媒体或机构估计，厂商没有公布。
- 相关旧报告：[国产 DUV 光刻机现状](china-domestic-duv-lithography-status.md)、[中国如何研发 EUV](china-ai-euv-report.md)。
