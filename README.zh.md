# 标普500系统化交易 — 从零开始学习与构建

这是一个从零开始学习系统化交易的自学项目，围绕一个明确目标构建：**先保住本金，再谋求增长。**

作者在没有任何金融背景的情况下起步，目前已完成一套多资产动量策略，并经过63年历史数据的回测验证。

---

## 核心业绩一览

63年模拟回测（1963–2026年），初始资金$10,000（美元）：

| 策略 | 年化收益（CAGR） | 最大回撤 | 最终资产 |
|---|---|---|---|
| **HybridMomentum（混合动量）** | **+11.59%** | -50.1% | **$10,461,061** |
| DualMomentum（双重动量） | +10.41% | -33.7% | $5,326,820 |
| 买入持有标普500 | +8.87% | -55.2% | $2,189,545 |
| MarketCapRotation（市值轮动） | +7.87% | -90.6% | $1,217,586 |

6大历史情景压力测试：

| 情景 | 标普500涨跌 | HybridMomentum涨跌 |
|---|---|---|
| 互联网泡沫崩盘（2000–2002） | -33.7% | -15.7% |
| 全球金融危机（2007–2009） | -37.9% | **-3.0%** |
| 横盘震荡市（2014–2016） | +10.8% | +16.0% |
| 新冠崩盘+反弹（2020） | +17.2% | +39.7% |
| 加息熊市（2022） | -18.6% | -20.2% |
| 牛市行情（2013–2019） | +152.9% | **+206.8%** |

---

## HybridMomentum 策略原理

每个月，策略只问一个问题：**当前市场是否处于牛市状态？**

```
EMA20 是否高于 EMA50，且价格在 EMA200 上方？
│
├── 是（牛市 BULL）  → 持有市值最大的公司（AAPL / MSFT / NVDA / ...）
│
└── 否              → 双重动量：持有 SPY、EFA、AGG 中动量最强的资产
                      （若三者均为负动量，则持有 AGG 债券作为避险资产）
```

崩盘保护来自于 BEAR（价格跌破EMA200）和 HIGH_VOL（实现波动率超过25%）两个状态的优先判断——在检查牛市条件之前，这两个状态会率先将仓位切换至双重动量的债券避险模式。

完整实盘部署方案见 [`docs/11_hybrid_deployment.md`](docs/11_hybrid_deployment.md)。

中文实盘指南见 [`docs/zh/11_hybrid_deployment.md`](docs/zh/11_hybrid_deployment.md)。

A股部署专题见 [`docs/zh/12_china_hybrid_tradebot.md`](docs/zh/12_china_hybrid_tradebot.md)。

---

## 已实现的策略

| 策略名称 | 类型 | 说明 |
|---|---|---|
| `HybridMomentum` | 多资产 | **主策略。** 状态路由：牛市持市值最大股，其余状态用双重动量 |
| `DualMomentum` | 多资产 | 每月在 SPY / EFA / AGG 之间轮动（Antonacci 2012） |
| `MarketCapRotation` | 多资产 | 100%持有全球市值最大的公司，每月调仓 |
| `AdaptiveMomentum` | 单资产 | SPY三层防御：波动率门槛 + EMA200过滤 + 12月动量 |
| `RegimeSwitcher` | 单资产 | 根据市场状态（牛/横/熊/高波动）切换子策略 |
| `VolatilityScaled` | 单资产 | 仓位大小与实现波动率成反比 |
| `RSIMeanReversion` | 单资产 | 震荡市中买入RSI低点 |
| `AbsoluteMomentum` | 单资产 | 当SPY 12个月动量转负时撤至现金 |
| `CoreSatellite` | 单资产 | 70%防御核心仓 + 高波动时启动的卫星仓 |

---

## 项目目录结构

```
f/
├── docs/                        # 学习文档 — 建议按顺序阅读
│   ├── 01_finance_basics.md
│   ├── 02_market_mechanics.md
│   ├── 03_risk_management.md
│   ├── 04_technical_indicators.md
│   ├── 05_strategy_design.md
│   ├── 06_going_live.md
│   ├── 07_regime_detection.md
│   ├── 08_dual_momentum.md
│   ├── 09_adaptive_momentum.md
│   ├── 10_market_cap_rotation.md
│   ├── 11_hybrid_deployment.md  ← 实盘部署计划
│   └── zh/                      ← 全部文档的中文版
│       ├── 01_finance_basics.md 至 11_hybrid_deployment.md
│       ├── study_plan.md
│       └── 12_china_hybrid_tradebot.md  ← A股部署专题
│
├── scripts/
│   ├── market_cap_rotation_test.py  ← 6情景压力测试（主要对比脚本）
│   ├── longterm_comparison.py       ← 63年长期模拟（1963–2026）
│   ├── regime_test.py
│   └── adaptive_momentum_test.py
│
├── src/
│   ├── data/
│   │   └── fetcher.py           # 下载并缓存 OHLCV + 流通股数数据
│   ├── indicators/
│   │   ├── technical.py         # EMA、RSI、ADX、ATR、布林带
│   │   └── regime.py            # 市场状态检测器（牛/横/熊/高波动）
│   ├── strategies/              # 所有策略实现（见上表）
│   ├── backtest/
│   │   ├── engine.py            # 单资产回测引擎
│   │   └── multi_asset_engine.py # 月度轮动多资产回测引擎
│   └── risk/
│       └── manager.py           # 仓位管理、止损逻辑
│
├── notebooks/                   # 交互式探索
└── data/                        # 下载的价格数据（已加入.gitignore）
```

---

## 快速开始

```bash
# 安装依赖
pip install -r requirements.txt

# 运行6情景策略对比
python scripts/market_cap_rotation_test.py
# → 输出图表至 data/processed/market_cap_rotation.png

# 运行63年长期模拟
python scripts/longterm_comparison.py
# → 输出图表至 data/processed/longterm_comparison.png
```

两个脚本在首次运行时会自动下载并缓存所有所需数据，后续运行直接使用本地缓存。

---

## 学习路线图

按顺序阅读文档，每篇文档对应该阶段新增的代码模块。

| 序号 | 文档（英文） | 中文版 | 内容概要 |
|---|---|---|---|
| 1 | [Finance Basics](docs/01_finance_basics.md) | [金融基础](docs/zh/01_finance_basics.md) | 标普500是什么、ETF如何运作、如何看价格图 |
| 2 | [Market Mechanics](docs/02_market_mechanics.md) | [市场机制](docs/zh/02_market_mechanics.md) | 订单类型、买卖价差、滑点、券商基础知识 |
| 3 | [Risk Management](docs/03_risk_management.md) | [风险管理](docs/zh/03_risk_management.md) | 止损、仓位管理、凯利公式 |
| 4 | [Technical Indicators](docs/04_technical_indicators.md) | [技术指标](docs/zh/04_technical_indicators.md) | EMA、RSI、ADX、布林带 |
| 5 | [Strategy Design](docs/05_strategy_design.md) | [策略设计](docs/zh/05_strategy_design.md) | 如何设计、测试策略，以及避免过拟合 |
| 6 | [Going Live](docs/06_going_live.md) | [上线实盘](docs/zh/06_going_live.md) | 模拟交易、券商API、上线前检查清单 |
| 7 | [Regime Detection](docs/07_regime_detection.md) | [状态检测](docs/zh/07_regime_detection.md) | 如何识别市场状态并进行策略路由 |
| 8 | [Dual Momentum](docs/08_dual_momentum.md) | [双重动量](docs/zh/08_dual_momentum.md) | Antonacci 的相对动量+绝对动量框架 |
| 9 | [Adaptive Momentum](docs/09_adaptive_momentum.md) | [自适应动量](docs/zh/09_adaptive_momentum.md) | SPY三层防御策略 |
| 10 | [Market Cap Rotation](docs/10_market_cap_rotation.md) | [市值轮动](docs/zh/10_market_cap_rotation.md) | 集中持仓策略、幸存者偏差、GE的警示 |
| 11 | [**Hybrid Deployment**](docs/11_hybrid_deployment.md) | [**混合策略实盘**](docs/zh/11_hybrid_deployment.md) | 如何用真实资金运行 HybridMomentum |
| — | — | [**A股交易机器人**](docs/zh/12_china_hybrid_tradebot.md) | 在A股市场部署混合策略（中文专题） |

---

## 设计理念

**防御优先。** 项目围绕控制回撤而非最大化收益来构建。亏损50%需要盈利100%才能回本。

**规则驱动，而非预测性。** 没有机器学习，没有价格预测。每一个信号都可以用日常语言解释，并追溯到具体的代码行。

**诚实的回测。** 使用样本外情景测试，纳入幸存者偏差修正（GE和埃克森美孚尽管已大幅下跌，仍保留在市值候选池中），并在每个策略文件中说明已知局限性。

**月度节奏。** 主策略每月调仓一次。无需盯盘，无需频繁操作。

---

## 免责声明

本项目仅供学习使用，不构成任何投资建议。自动化交易存在真实的亏损风险。在使用真实资金之前，请务必进行模拟交易，且只用能承受全部损失的闲置资金参与。
