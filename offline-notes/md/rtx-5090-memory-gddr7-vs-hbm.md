# RTX 5090 里面是 HBM 吗？

> 资料截至 2026-12-27，全部来自公开资料。

## 一、结论

**没有 HBM。RTX 5090 用的是 32 GB GDDR7，位宽 512-bit。** 这是 [NVIDIA 官网规格表](https://www.nvidia.com/en-us/geforce/graphics-cards/50-series/rtx-5090/)写明的。

HBM 用在 NVIDIA 的数据中心 AI 卡上，例如 H200、B200。5090 和 B200 同属 Blackwell 这一代，名字又常一起出现，所以容易搞混。

## 二、看图就能分清

```
RTX 5090（GDDR7）：显存颗粒焊在电路板上，围着 GPU 一圈

      [M] [M] [M] [M]
  [M]  ┌───────────┐  [M]
  [M]  │    GPU    │  [M]      [M] = 一颗 GDDR7，2 GB
  [M]  │   GB202   │  [M]      共 16 颗（位置为示意）
  [M]  └───────────┘  [M]
      [M] [M] [M] [M]
 ═══════════ 电路板 ═══════════


AI 卡（HBM）：显存叠成小楼，和 GPU 封装在一起（侧面图）

  ┌────┐                ┌────┐
  │DRAM│                │DRAM│
  │DRAM│  ┌──────────┐  │DRAM│   每栋楼叠 4～16 层
  │DRAM│  │   GPU    │  │DRAM│   层间用穿硅的竖井（TSV）通电
  └────┘  └──────────┘  └────┘
 ▔▔▔▔▔▔▔▔▔ 中介层 ▔▔▔▔▔▔▔▔▔   布线极密的一层底座
 ═══════════ 封装基板 ══════════
```

拆开散热器看一眼就知道：GPU 周围有一圈独立的黑色小方块，就是 GDDR；电路板上找不到显存颗粒，显存和 GPU 挤在同一块封装里，就是 HBM。

不想拆机的话，装个免费的 GPU-Z，看 Memory Type 一栏。

## 三、带宽差多少

带宽就是显存每秒能搬多少数据，可以想成高速公路：

**带宽 ＝ 车道数（位宽）× 每条车道的速度 ÷ 8**

除以 8 是把 bit 换算成 Byte。

| | 车道数 | 每条车道的速度 | 带宽 |
|---|---:|---:|---:|
| GDDR7 一颗 | 32 | 28 Gbps | 112 GB/s |
| **RTX 5090 整卡（16 颗）** | **512** | **28 Gbps** | **1792 GB/s** |
| HBM3E 一栋楼 | 1024 | 9.6 Gbps | 约 1229 GB/s |

GDDR7 的路线是车道少、车速快；HBM 的路线是车速慢、车道特别多。5090 的 16 颗加起来，约等于 1.5 栋 HBM3E。

放到整卡上比：

| 显卡 | 显存 | 容量 | 带宽 | 相对 5090 |
|---|---|---:|---:|---:|
| RTX 5090 | GDDR7 | 32 GB | 1.8 TB/s | 1 倍 |
| [RTX PRO 6000 Blackwell](https://www.nvidia.com/en-us/products/workstations/professional-desktop-gpus/rtx-pro-6000/) | GDDR7 | 96 GB | 1.8 TB/s | 1 倍 |
| [H200](https://www.nvidia.com/en-us/data-center/h200/) | HBM3e | 141 GB | 4.8 TB/s | 约 2.7 倍 |
| [B200](https://www.nvidia.com/en-us/data-center/dgx-b200/) | HBM3e | 180 GB | 8 TB/s | 约 4.5 倍 |

B200 一行由 DGX B200 整机（8 块 GPU，共 1440 GB、64 TB/s）除以 8 得出。

RTX PRO 6000 这种工作站专业卡用的也是 GDDR7，所以「贵的卡就有 HBM」这个判断不成立。

## 四、为什么 5090 不用 HBM

NVIDIA 没有公开解释过，以下是根据公开资料的推断，按影响大小排：

1. **贵。** 行业分析机构估计，HBM 每 GB 的成本是普通 DDR5 的 [3 倍以上](https://newsletter.semianalysis.com/p/the-memory-wall)，在 Blackwell AI 卡的制造成本里占到六成左右。
2. **封装麻烦。** HBM 车道太多，普通电路板布不下这么密的线，[必须加中介层](https://newsletter.semianalysis.com/p/scaling-the-memory-wall-the-rise-and-roadmap-of-hbm)做先进封装。GDDR7 直接焊在电路板上就行。
3. **产能紧。** 做同样容量，HBM 消耗的晶圆面积约为 DDR5 的 [3 倍](https://www.tomshardware.com/tech-industry/semiconductors/micron-says-the-silicon-gap-between-hbm-and-ddr5-is-widening-with-every-generation)。有限的 HBM 优先给利润更高的 AI 卡，更划算。
4. **游戏用不着。** GDDR7 已经给到 1.8 TB/s，比上一代 4090 的约 1 TB/s 多了近八成。

## 五、消费级显卡真的用过 HBM

| 显卡 | 年份 | 显存 | 带宽 |
|---|---:|---|---:|
| [AMD R9 Fury X](https://en.wikipedia.org/wiki/High_Bandwidth_Memory)（首款用 HBM 的显卡） | 2015 | 4 GB HBM | 512 GB/s |
| [NVIDIA Titan V](https://www.tweaktown.com/news/60094/nvidia-announces-titan-12gb-hbm2-priced-2999/index.html)（2999 美元） | 2017 | 12 GB HBM2 | 653 GB/s |
| [AMD Radeon VII](https://www.techpowerup.com/reviews/AMD/Radeon_VII/) | 2019 | 16 GB HBM2 | 1024 GB/s |

5090 的 GDDR7 带宽比这三张都高。HBM 的优势要和同时代的 GDDR 比才看得出来。

## 六、数据说明

- 容量、类型、位宽：NVIDIA 官网。
- 16 颗、28 Gbps、1792 GB/s、4090 的 1008 GB/s：[Wccftech](https://wccftech.com/nvidia-geforce-rtx-5090-pcb-leak-massive-gb202-blackwell-gpu-die-samsung-gddr7-memory/)，颗粒数来自发售前的电路板照片。和官网规格能对上：16 × 2 GB ＝ 32 GB，16 × 32-bit ＝ 512-bit。
- HBM 的层数、位宽和单栈速度：[Wikipedia](https://en.wikipedia.org/wiki/High_Bandwidth_Memory)。各厂 HBM3E 的速度不同，表里取 9.6 Gbps。
