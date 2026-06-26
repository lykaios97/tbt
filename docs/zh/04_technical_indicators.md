# 技术指标

技术指标是对价格/成交量数据进行数学变换的结果。它们不能预测未来——它们描述的是当前价格动量（momentum）、趋势（trend）和波动性（volatility）的状态。

所有指标的计算均在 `src/indicators/technical.py` 中实现。

---

## 移动平均线 (Moving Averages)

移动平均线**平滑价格噪音**，揭示潜在趋势。

### 简单移动平均线 (Simple Moving Average, SMA)

```
SMA(n) = average of the last n closing prices
```

**200日 SMA** 是市场上被关注度最高的均线。价格在其上方 = 看涨（bullish）；价格在其下方 = 看跌（bearish）。

### 指数移动平均线 (Exponential Moving Average, EMA)

与 SMA 类似，但近期价格的权重更大。对价格变化的反应更快。

```python
ema = df['Close'].ewm(span=n, adjust=False).mean()
```

**金叉/死叉信号（Crossover signal）：**
- EMA(20) 上穿 EMA(50) → 可能开始上升趋势（买入信号）
- EMA(20) 下穿 EMA(50) → 可能开始下降趋势（出场信号）

---

## RSI——相对强弱指数 (Relative Strength Index)

RSI 衡量价格移动的速度，取值范围为 0–100。

```
RSI = 100 - (100 / (1 + RS))
RS = avg_gain_over_n_periods / avg_loss_over_n_periods
```

标准周期：**14天**。

| RSI 水平 | 解读 |
|-----------|---------------|
| < 30 | 超卖（oversold）——价格可能反弹（潜在买点） |
| > 70 | 超买（overbought）——价格可能回调（潜在出场点） |
| 50 | 中性/趋势确认 |

**重要提示：** 在强烈下跌趋势中，RSI 可能连续数周维持在30以下。永远不要仅凭 RSI < 30 就买入。应将其作为多个过滤条件之一来使用。

---

## MACD——移动平均收敛散度 (Moving Average Convergence Divergence)

MACD = EMA(12) − EMA(26)

然后计算**信号线（signal line）** = MACD 的 EMA(9)。

信号：
- MACD 上穿信号线 → 看涨动量（bullish momentum）
- MACD 下穿信号线 → 看跌动量（bearish momentum）
- **MACD 柱状图（histogram）**（MACD − 信号线）扩大 → 动量加速

---

## 布林带 (Bollinger Bands)

价格周围的三条轨道线：
- **中轨（Middle band）：** SMA(20)
- **上轨（Upper band）：** SMA(20) + 2 × 标准差
- **下轨（Lower band）：** SMA(20) − 2 × 标准差

在上升趋势中，价格触碰下轨 = 潜在均值回归买点（mean-reversion buy）。
价格触碰上轨 = 价格偏高，潜在出场点。

---

## ATR——平均真实波幅 (Average True Range)

衡量**波动性**——价格每日典型移动幅度。

```
true_range = max(
    high - low,
    abs(high - prev_close),
    abs(low - prev_close)
)
ATR(14) = EMA(14) of true_range
```

我们用 ATR 设置**动态止损（dynamic stop-losses）**：
```
stop_price = entry_price - (2 × ATR)
```

2×ATR 止损意味着，价格必须朝不利方向移动超过典型日波动幅度的两倍，你才会被止损出局——这样可以过滤掉随机噪音。

---

## 成交量 (Volume)

成交量验证信号的有效性。在**高成交量**下的突破比低成交量下的突破更可靠。

我们将成交量作为过滤条件：只有当成交量高于其20日均量时，才接受交易信号。

---

## 我们使用的指标组合

我们的主策略（`src/strategies/trend_with_protection.py`）使用：

| 指标 | 作用 |
|-----------|------|
| EMA(20) / EMA(50) 交叉 | 入场信号 |
| RSI(14) > 50 | 趋势确认过滤器 |
| ATR(14) × 2 | 止损距离 |
| 成交量 > SMA_volume(20) | 信号质量过滤器 |
| EMA(200) | 市场状态过滤器（仅在价格 > EMA(200) 时买入） |

---

## 下一步

阅读 [策略设计](05_strategy_design.md)，然后运行 `notebooks/03_indicators.ipynb`，在真实 SPY 数据上可视化这些指标。
