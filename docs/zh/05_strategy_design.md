# 策略设计与回测

## 过拟合的危险

初学者最常犯的错误：不断调整策略，直到它在历史数据上看起来完美，然后实盘部署，随即亏损。这就是所谓的**过拟合（overfitting）**或**曲线拟合（curve-fitting）**。

避免过拟合的原则：

1. **保持简单。** 参数越多 = 过拟合的可能性越大。
2. **划分数据集。** 用2010–2019年的数据构建策略（"样本内，in-sample"）。在2020–2024年的数据上测试，不做任何修改（"样本外，out-of-sample"）。如果样本外表现不佳，说明策略已过拟合。
3. **理解每一条规则。** 如果你无法解释*为什么*某条规则应该有效，就删掉它。
4. **信号宁少勿多。** 大多数盈利策略每年交易10–30次，而不是300次。

---

## 我们的基础策略：趋势 + 保护

该策略旨在捕捉 SPY 的中期上升趋势，同时保护本金。

### 入场条件（以下条件须全部满足）

1. SPY 收盘价 > EMA(200) — 处于牛市状态
2. EMA(20) 上穿 EMA(50) — 出现新的上升趋势信号
3. RSI(14) 介于 50 和 70 之间 — 未超买
4. 当日成交量 > 20日均量 — 信号获得确认

### 出场条件（满足其中之一即出场）

1. EMA(20) 下穿 EMA(50) — 趋势反转
2. 止损 (stop-loss) 触发：entry_price − 2×ATR(14)
3. 追踪止损 (trailing stop)：若价格从入场价上涨3%，则止损跟随上移至距峰值 −1.5% 处

### 仓位大小

- 每笔交易精确承担账户的1%风险
- 止损距离 = 入场时的 2×ATR
- 股数 = (账户资金 × 0.01) / (2×ATR)

---

## 良好回测结果的衡量标准

| 指标 | 最低可接受值 |
|--------|------------------|
| 年化收益率 | > 8%（超过买入并持有国债） |
| 最大回撤 (Max drawdown) | < 20% |
| 夏普比率 (Sharpe ratio) | > 1.0 |
| 胜率 (Win rate) | > 40%（在 R/R ≥ 2 的条件下，此胜率即可盈利） |
| 交易次数 | > 30次（足以在统计上有意义） |

### 夏普比率 (Sharpe Ratio)

```
Sharpe = (strategy_return - risk_free_rate) / std_dev_of_returns
```

夏普比率 > 1 意味着你每承担一单位风险，能获得超过一单位的回报。SPY 买入并持有的夏普比率约为 0.5–0.7。

---

## 常见陷阱

| 陷阱 | 如何避免 |
|---------|-------------|
| **前视偏差 (Look-ahead bias)** | 计算中绝不使用未来数据 |
| **幸存者偏差 (Survivorship bias)** | 我们的数据（SPY）不受此影响——它会随时间动态调整成分股 |
| **忽略交易成本** | 始终计入滑点（0.02%） |
| **在测试集上优化** | 策略最终确定后才能查看样本外结果 |
| **没有止损** | 始终设置止损 (stop-loss) |

---

## 策略开发循环

```
1. Form a hypothesis ("breakouts after consolidation work")
2. Define precise rules (no ambiguity)
3. Backtest on in-sample data (2010–2019)
4. Review metrics — are they meaningful? (>30 trades)
5. Test on out-of-sample data (2020–2024) WITHOUT modifying
6. If it passes, paper-trade for 1–3 months
7. If paper trading looks good, deploy with tiny real capital
8. Scale up only after 3+ months of real results
```

---

## 下一步

运行 `scripts/run_backtest.py` 查看基础策略的回测结果。
然后打开 `notebooks/04_backtest.ipynb` 进行交互式深度分析。
