# 风险管理——最重要的一章

大多数交易者亏损，不是因为他们无法判断方向，而是因为他们在亏损的交易上下注过多，在盈利的交易上下注太少。风险管理正是解决这个问题的。

---

## 1% 原则

> **单笔交易的风险敞口永远不超过总账户资金的1%。**

示例：账户 = $10,000。每笔交易最大亏损 = $100。

如果你以 $530 买入 SPY，并将止损 (stop-loss) 设置在 $525（风险 = 每股 $5），那么：

```
shares = max_loss / risk_per_share = $100 / $5 = 20 shares
position_value = 20 × $530 = $10,600
```

此时需要使用保证金，或将仓位上限设为19股。精确公式见 `src/risk/manager.py`。

---

## 止损单 (Stop-Loss Orders)

**止损 (stop-loss)** 是一种订单，当价格朝不利方向移动时，它会自动平仓。

我们使用的类型：
- **固定止损 (Fixed stop)：** 设置在入场价以下固定百分比处（例如，从入场价下跌1.5%）。
- **ATR 止损 (ATR-based stop)：** 使用平均真实波幅（Average True Range，一种波动性指标）来设定止损距离。在波动剧烈的市场中，止损距离会自动扩大，避免被随机噪音止损出局。
- **追踪止损 (Trailing stop)：** 随价格上涨而上移，锁定利润。

**我们始终使用止损。没有例外。**

---

## 风险/收益比 (Risk/Reward Ratio)

在进入任何交易之前，先计算：

```
R/R = potential_profit / potential_loss
```

我们只在 R/R ≥ 2 时入场（即目标利润至少是止损距离的2倍）。

示例：
- 入场价：$530
- 止损：$525（风险 = $5）
- 目标：$540（收益 = $10）
- R/R = 10 / 5 = 2.0 ✓

如果你的 R/R 为 2:1，且胜率为50%，那么你整体是盈利的：
```
expectancy = (0.5 × 2R) - (0.5 × 1R) = +0.5R per trade
```

---

## 回撤 (Drawdown)

**回撤 (drawdown)** = 账户从峰值下跌的幅度。

```
drawdown = (peak_value - current_value) / peak_value
```

设置一个**最大回撤限制**——如果账户从峰值下跌10%，立即停止交易并复盘。这一规则已硬编码在回测引擎中。

---

## 凯利公式（进阶）(The Kelly Criterion)

凯利公式告诉你每笔交易应该投入账户资金的最优比例：

```
kelly_fraction = (win_rate × avg_win / avg_loss - (1 - win_rate)) / (avg_win / avg_loss)
```

在实践中我们使用**半凯利（half-Kelly）**（乘以0.5），因为凯利公式假设你对胜率了如指掌，而实际上你永远无法精确知道胜率。

---

## 仓位大小计算总结

```python
# From src/risk/manager.py
def position_size(account_value, entry_price, stop_price, risk_pct=0.01):
    max_loss = account_value * risk_pct
    risk_per_share = entry_price - stop_price   # for long trades
    shares = int(max_loss / risk_per_share)
    return shares
```

---

## 核心规则总结

1. 每笔交易风险 ≤ 账户的1%。
2. 入场前必须设置止损 (stop-loss)。
3. 仅在 R/R ≥ 2 时入场。
4. 如果回撤达到10%，停止所有交易。
5. 永远不要在亏损仓位上加仓（"摊平成本"）。

---

## 下一步

阅读 [技术指标](04_technical_indicators.md)，学习我们将用来判断入场和出场时机的信号。
