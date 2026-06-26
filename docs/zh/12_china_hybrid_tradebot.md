# 混合策略自动交易机器人在中国A股市场的实现指南

**策略核心：** 基于市场状态的智能切换 —— 牛市持有最大市值股票，非牛市采用双动量ETF轮动（含债券避险）

---

## 一、策略总览

本策略将两种逻辑合并为一套月度决策系统：

```
每月最后一个交易日
│
├─ 沪深300日线：计算EMA20、EMA50、EMA200 + 20日实现波动率
│
├─ 实现波动率 > 25%？──是──► 高波动状态 → 双动量ETF轮动
│
├─ 价格低于EMA200？──是──► 熊市状态 → 双动量ETF轮动
│
├─ EMA20 < EMA50？──是──► 横盘状态 → 双动量ETF轮动
│
└─ 否则 ────────────────► 牛市状态
       │
       ├─ 计算A股前十大市值股票的当日市值（收盘价×流通股数）
       └─ 持有市值最大的一只股票

双动量ETF轮动信号：
├─ 计算沪深300 ETF（510300）和海外QDII ETF（159920）过去252个交易日收益率
├─ 选择收益率更高的一方
├─ 若胜者252日收益率 ≤ 0%？
│   是 → 持有国债ETF（511010）避险
│   否 → 持有胜者ETF
```

---

## 二、中国市场与美国市场的核心差异

在将策略迁移到A股之前，必须理解以下制度差异：

### 2.1 T+1 交割制度

A股实行 **T+1** 制度：当日买入的股票，**次日**才能卖出。

| 市场 | 买入 → 可卖出 |
|---|---|
| 美股 | 同日可卖（T+0） |
| A股股票 | 次日可卖（T+1） |
| A股ETF | 次日可卖（T+1） |
| 港股通 | T+2 交割 |

**策略影响：** 月末信号产生后，平仓操作在信号日执行，建仓操作须在次日执行。实际代码中需加入一个交易日的延迟。

### 2.2 涨跌停制度

| 市场板块 | 单日涨跌幅限制 |
|---|---|
| 沪深主板 | ±10% |
| 科创板（STAR） | ±20%（前5日无限制）|
| 创业板（ChiNext） | ±20% |
| 北交所 | ±30% |

**策略影响：** 极端行情下，大市值股票可能连续封板，导致建仓价格大幅偏离信号价格。建议设置最大允许滑点阈值，超过则推迟至下一交易日。

### 2.3 印花税与交易成本

| 费用项目 | 比率 |
|---|---|
| 印花税（仅卖出） | 0.1%（2023年9月起减半） |
| 经纪佣金（双向） | 约0.02%–0.05% |
| 过户费（沪市） | 0.002% |
| ETF申赎费用 | 通常豁免，场内交易按股票费率 |

**月度换仓的实际成本：** 双边交易约0.25%–0.35%。每年最多12次换仓，年化摩擦成本约3%–4%，在策略回测中必须扣除。

### 2.4 外汇与QDII额度限制

海外QDII ETF（如恒生ETF 159920、纳指ETF 159632）受国家外汇额度约束，可能出现**溢价交易**或**暂停申购**的情况。使用前需确认ETF是否处于正常申购状态。

---

## 三、数据来源选择

### 3.1 免费方案（适合学习和小资金）

**AkShare**（推荐入门首选）

```python
pip install akshare
```

```python
import akshare as ak

# 获取沪深300历史日线数据
df = ak.stock_zh_index_daily(symbol="sh000300")
# 返回列：date, open, close, high, low, volume

# 获取个股历史数据（前复权）
df = ak.stock_zh_a_hist(
    symbol="600519",          # 贵州茅台
    period="daily",
    start_date="20150101",
    end_date="20241231",
    adjust="qfq"              # 前复权
)

# 获取实时行情
df = ak.stock_zh_a_spot_em()  # 全市场实时快照
```

**Baostock**（历史数据质量较高）

```python
pip install baostock
```

```python
import baostock as bs
import pandas as pd

bs.login()
rs = bs.query_history_k_data_plus(
    "sh.000300",              # 沪深300
    "date,open,high,low,close,volume",
    start_date="2010-01-01",
    end_date="2024-12-31",
    frequency="d",
    adjustflag="2"            # 前复权
)
df = rs.get_data()
bs.logout()
```

### 3.2 付费方案（适合实盘）

**Tushare Pro**

```python
pip install tushare
```

```python
import tushare as ts
pro = ts.pro_api("YOUR_TOKEN")  # 注册获取token

# 沪深300日线
df = pro.index_daily(ts_code="000300.SH", start_date="20100101")

# 个股日线（复权）
df = pro.daily(ts_code="600519.SH", start_date="20100101")
adj = pro.adj_factor(ts_code="600519.SH")  # 复权因子

# 流通股本（市值轮动必需）
basics = pro.daily_basic(
    ts_code="600519.SH",
    fields="ts_code,trade_date,circ_mv,total_mv,float_share"
)
```

### 3.3 数据代码对照表

| 标的 | AkShare代码 | Tushare代码 | Baostock代码 |
|---|---|---|---|
| 沪深300指数 | sh000300 | 000300.SH | sh.000300 |
| 上证50指数 | sh000016 | 000016.SH | sh.000016 |
| 贵州茅台 | 600519 | 600519.SH | sh.600519 |
| 宁德时代 | 300750 | 300750.SZ | sz.300750 |
| 沪深300 ETF | 510300 | 510300.SH | sh.510300 |
| 恒生ETF（QDII）| 159920 | 159920.SZ | sz.159920 |
| 5年期国债ETF | 511010 | 511010.SH | sh.511010 |

---

## 四、标的池设计

### 4.1 市值轮动候选股池

选取A股长期位居前列的大市值公司（需每年审核调整）：

```python
CHINA_MCR_UNIVERSE = [
    "600519",  # 贵州茅台   — 白酒龙头
    "601398",  # 工商银行   — 银行
    "600941",  # 中国移动   — 电信
    "601857",  # 中国石油   — 能源
    "600028",  # 中国石化   — 能源
    "601288",  # 农业银行   — 银行
    "601988",  # 中国银行   — 银行
    "600036",  # 招商银行   — 银行
    "300750",  # 宁德时代   — 新能源
    "601318",  # 中国平安   — 保险
    "002594",  # 比亚迪     — 新能源汽车
    "600900",  # 长江电力   — 公用事业
]
```

> **注意：** 腾讯（00700.HK）和阿里巴巴（09988.HK）在港股上市，内地投资者需通过港股通买卖，存在汇率风险和交易时间差异，初期建议排除在外或单独处理。

### 4.2 双动量轮动ETF池

| 用途 | ETF | 代码 | 说明 |
|---|---|---|---|
| 国内权益（类SPY） | 华泰柏瑞沪深300 | 510300 | 追踪沪深300，规模最大 |
| 海外权益（类EFA） | 华夏恒生ETF | 159920 | 追踪恒生指数，港股代理 |
| 避险债券（类AGG） | 国泰国债ETF | 511010 | 追踪上证5年期国债 |

备选海外ETF（若159920溢价过高）：
- 纳指100ETF：159632（追踪美国纳斯达克，波动较大）
- 标普500ETF：513500

---

## 五、策略核心代码实现

以下代码基于AkShare数据源，可在本地运行，无需量化平台账户。

### 5.1 数据获取模块

```python
# src/china/data_fetcher.py

import akshare as ak
import pandas as pd
from pathlib import Path

CACHE_DIR = Path("data/china_cache")
CACHE_DIR.mkdir(parents=True, exist_ok=True)


def get_index_daily(symbol: str = "sh000300", start: str = "2010-01-01") -> pd.DataFrame:
    """获取指数日线数据，带本地缓存"""
    cache_path = CACHE_DIR / f"index_{symbol}.parquet"
    if cache_path.exists():
        df = pd.read_parquet(cache_path)
    else:
        df = ak.stock_zh_index_daily(symbol=symbol)
        df.to_parquet(cache_path)

    df["date"] = pd.to_datetime(df["date"])
    df = df.set_index("date").sort_index()
    df.columns = [c.capitalize() for c in df.columns]
    return df[df.index >= start]


def get_stock_daily(symbol: str, start: str = "2010-01-01") -> pd.DataFrame:
    """获取个股前复权日线数据"""
    cache_path = CACHE_DIR / f"stock_{symbol}.parquet"
    if cache_path.exists():
        df = pd.read_parquet(cache_path)
    else:
        df = ak.stock_zh_a_hist(
            symbol=symbol, period="daily",
            start_date=start.replace("-", ""),
            end_date="21001231",
            adjust="qfq",
        )
        df.to_parquet(cache_path)

    df = df.rename(columns={
        "日期": "date", "开盘": "Open", "收盘": "Close",
        "最高": "High", "最低": "Low", "成交量": "Volume",
    })
    df["date"] = pd.to_datetime(df["date"])
    return df.set_index("date").sort_index()


def get_etf_daily(symbol: str, start: str = "2010-01-01") -> pd.DataFrame:
    """获取ETF日线数据（前复权）"""
    cache_path = CACHE_DIR / f"etf_{symbol}.parquet"
    if cache_path.exists():
        df = pd.read_parquet(cache_path)
    else:
        df = ak.fund_etf_hist_em(
            symbol=symbol, period="daily",
            start_date=start.replace("-", ""),
            end_date="21001231",
            adjust="qfq",
        )
        df.to_parquet(cache_path)

    df = df.rename(columns={
        "日期": "date", "开盘": "Open", "收盘": "Close",
        "最高": "High", "最低": "Low", "成交量": "Volume",
    })
    df["date"] = pd.to_datetime(df["date"])
    return df.set_index("date").sort_index()


def get_market_cap_snapshot(symbols: list[str]) -> dict[str, float]:
    """
    获取全市场实时快照，返回指定股票的总市值（亿元）。
    用于月末确定市值最大的持仓标的。
    """
    spot = ak.stock_zh_a_spot_em()
    spot = spot.set_index("代码")
    caps = {}
    for sym in symbols:
        if sym in spot.index:
            caps[sym] = float(spot.loc[sym, "总市值"])
    return caps
```

### 5.2 市场状态检测模块

```python
# src/china/regime_detector.py

import pandas as pd
import numpy as np
from enum import Enum


class Regime(Enum):
    BULL = "bull"
    SIDEWAYS = "sideways"
    BEAR = "bear"
    HIGH_VOL = "high_vol"


def compute_ema(series: pd.Series, span: int) -> pd.Series:
    return series.ewm(span=span, adjust=False).mean()


def compute_realised_vol(close: pd.Series, window: int = 20) -> pd.Series:
    log_ret = np.log(close / close.shift(1))
    return log_ret.rolling(window).std() * np.sqrt(252)


def detect_regime(df_csi300: pd.DataFrame, vol_threshold: float = 0.25) -> Regime:
    """
    基于沪深300日线数据检测当前市场状态。
    
    优先级从高到低：HIGH_VOL → BEAR → SIDEWAYS → BULL
    无ADX门槛要求（宽松BULL判断，适合A股慢牛特征）。
    """
    close = df_csi300["Close"]
    ema20 = compute_ema(close, 20).iloc[-1]
    ema50 = compute_ema(close, 50).iloc[-1]
    ema200 = compute_ema(close, 200).iloc[-1]
    vol = compute_realised_vol(close).iloc[-1]
    price = close.iloc[-1]

    if vol >= vol_threshold:
        return Regime.HIGH_VOL
    if price < ema200:
        return Regime.BEAR
    if ema20 < ema50:
        return Regime.SIDEWAYS
    return Regime.BULL


def compute_regime_series(df_csi300: pd.DataFrame, vol_threshold: float = 0.25) -> pd.Series:
    """计算历史每日市场状态序列，用于回测"""
    regimes = {}
    for i in range(200, len(df_csi300)):
        window = df_csi300.iloc[: i + 1]
        regimes[df_csi300.index[i]] = detect_regime(window, vol_threshold)
    return pd.Series(regimes, dtype=object)
```

### 5.3 双动量信号模块

```python
# src/china/dual_momentum.py

import pandas as pd


def dual_momentum_signal(
    etf_domestic: pd.DataFrame,   # 510300 沪深300 ETF
    etf_overseas: pd.DataFrame,   # 159920 恒生ETF
    etf_bond: pd.DataFrame,       # 511010 国债ETF
    lookback: int = 252,
) -> str:
    """
    计算中国版双动量信号。
    
    返回: '510300'、'159920' 或 '511010'
    """
    def momentum(df: pd.DataFrame) -> float:
        close = df["Close"].dropna()
        if len(close) < lookback:
            return float("-inf")
        return close.iloc[-1] / close.iloc[-lookback] - 1.0

    mom_domestic = momentum(etf_domestic)
    mom_overseas = momentum(etf_overseas)

    # 相对动量：选择过去252日收益率更高的一方
    if mom_domestic >= mom_overseas:
        winner, winner_mom = "510300", mom_domestic
    else:
        winner, winner_mom = "159920", mom_overseas

    # 绝对动量：若胜者收益率为负，切换至国债避险
    if winner_mom <= 0:
        return "511010"
    return winner
```

### 5.4 市值轮动信号模块

```python
# src/china/market_cap_rotation.py

import pandas as pd
from .data_fetcher import get_market_cap_snapshot


CHINA_MCR_UNIVERSE = [
    "600519", "601398", "600941", "601857", "600028",
    "601288", "601988", "600036", "300750", "601318",
    "002594", "600900",
]


def market_cap_rotation_signal(universe: list[str] = CHINA_MCR_UNIVERSE) -> str:
    """
    实时获取市值快照，返回当前市值最大的股票代码。
    在回测中替换为历史市值数据。
    """
    caps = get_market_cap_snapshot(universe)
    if not caps:
        raise RuntimeError("无法获取市值数据，请检查网络连接")
    return max(caps, key=caps.get)
```

### 5.5 主策略信号生成器

```python
# src/china/hybrid_signal.py

from .regime_detector import detect_regime, Regime
from .dual_momentum import dual_momentum_signal
from .market_cap_rotation import market_cap_rotation_signal
from .data_fetcher import get_index_daily, get_etf_daily


def generate_monthly_signal() -> dict:
    """
    每月最后一个交易日调用，返回本月持仓信号。
    
    返回字典示例：
    {
        "regime": "BULL",
        "action": "持有市值最大股票",
        "symbol": "600519",
        "symbol_name": "贵州茅台",
        "notes": "EMA20 > EMA50，牛市状态，持有A股最大市值股票"
    }
    """
    df_csi300 = get_index_daily("sh000300")
    regime = detect_regime(df_csi300)

    if regime == Regime.BULL:
        symbol = market_cap_rotation_signal()
        return {
            "regime": "BULL（牛市）",
            "action": "市值轮动",
            "symbol": symbol,
            "notes": "EMA20 > EMA50，无高波动，价格在EMA200上方",
        }
    else:
        df_510300 = get_etf_daily("510300")
        df_159920 = get_etf_daily("159920")
        df_511010 = get_etf_daily("511010")
        etf = dual_momentum_signal(df_510300, df_159920, df_511010)

        regime_labels = {
            Regime.BEAR: "BEAR（熊市）",
            Regime.HIGH_VOL: "HIGH_VOL（高波动）",
            Regime.SIDEWAYS: "SIDEWAYS（横盘）",
        }
        etf_names = {
            "510300": "沪深300 ETF",
            "159920": "恒生 ETF",
            "511010": "国债 ETF",
        }
        return {
            "regime": regime_labels.get(regime, str(regime)),
            "action": "双动量ETF轮动",
            "symbol": etf,
            "symbol_name": etf_names.get(etf, etf),
            "notes": "非牛市，切换至ETF动量轮动",
        }
```

---

## 六、自动化平台选择

### 6.1 方案对比

| 平台 | 类型 | 自动下单 | 免费 | 推荐指数 |
|---|---|---|---|---|
| **同花顺 miniQMT** | 本地客户端 | ✅ | ✅ | ★★★★★ |
| **掘金量化** | 云端+本地 | ✅ | 有免费额度 | ★★★★☆ |
| **聚宽 JoinQuant** | 云端 | 仅模拟 | ✅ | ★★★☆☆（回测佳） |
| **米筐 RiceQuant** | 云端 | 需开通 | ❌ | ★★★☆☆ |
| **自研 + AkShare + 券商API** | 本地 | 需接入券商 | ✅ | ★★★★☆（灵活） |

### 6.2 推荐方案：同花顺 miniQMT

miniQMT 是目前A股散户可接入的最成熟的半自动量化交易工具：

- 支持华鑫证券、国金证券等多家券商直连下单
- Python SDK（`xtquant`）可获取实时行情、历史数据、账户信息
- 无需服务器，在本机运行
- 月度策略完全够用，无需高频

```python
# 使用 xtquant 下单示例（miniQMT）
from xtquant import xttrader
from xtquant.xttype import StockAccount

acc = StockAccount("你的资金账号", "STOCK")
trader = xttrader.XtQuantTrader("路径/userdata_mini", acc)
trader.connect()

# 买入贵州茅台 100股 市价单
trader.order_stock(
    account=acc,
    stock_code="600519.SH",
    order_type=xttrader.XT_ORDER_TYPE_MARKET,
    order_volume=100,
    price_type=xttrader.XT_PRICE_TYPE_LATEST,
    price=0,
    strategy_name="HybridMomentum",
    order_remark="月度信号-牛市市值轮动",
)
```

### 6.3 推荐方案：掘金量化（Goldminer）

掘金量化提供云端回测 + 本地实盘，数据源质量高：

```python
# 掘金量化策略框架示例
from gm.api import *

def init(context):
    # 每月最后一个交易日 15:00 触发
    schedule(schedule_func=on_month_end, date_rule="1m", time_rule="15:00:00")


def on_month_end(context):
    signal = generate_monthly_signal()
    current = get_position(context.account)

    if signal["symbol"] != current:
        # 平仓当前持仓
        order_close_all()
        # 全仓买入新标的
        order_percent(
            symbol=f"SHSE.{signal['symbol']}" if signal["symbol"].startswith("6")
                   else f"SZSE.{signal['symbol']}",
            percent=0.95,           # 留5%作为手续费缓冲
            order_type=ORDER_TYPE_MARKET,
        )
```

---

## 七、月度执行流程（手动执行版）

不使用自动化平台时，每月最后一个交易日执行以下步骤（约30分钟）：

```
1. 运行信号脚本
   python scripts/china_monthly_signal.py
   → 输出：当前市场状态 + 本月应持仓标的

2. 比对当前持仓
   → 若持仓无变化：不操作，结束

3. 若需换仓（以14:30–14:55为宜，避免尾盘波动）：
   a. 挂市价单卖出当前持仓
   b. 记录成交价和成交量
   c. 次日开盘后（T+1）用全部资金买入新标的
   d. 记录本次换仓：日期 / 卖出标的 / 买入标的 / 信号原因

4. 更新交易日志（保存至 data/trade_log.csv）
```

---

## 八、回测验证框架

在实盘前，使用历史数据验证策略在A股的表现：

```python
# scripts/china_backtest.py

import pandas as pd
from src.china.data_fetcher import get_index_daily, get_etf_daily, get_stock_daily
from src.china.regime_detector import compute_regime_series, Regime
from src.china.dual_momentum import dual_momentum_signal

INITIAL = 100_000  # 初始资金（人民币）
START = "2012-01-01"
COMMISSION = 0.003  # 双边手续费+印花税估算


def run_china_hybrid_backtest():
    df_csi300 = get_index_daily("sh000300", START)
    df_510300 = get_etf_daily("510300", START)
    df_159920 = get_etf_daily("159920", START)
    df_511010 = get_etf_daily("511010", START)

    # 历史市值数据（简化：使用Tushare获取每月底市值）
    # 此处以茅台(600519)作为代表性大市值股示例
    stocks = {sym: get_stock_daily(sym, START) for sym in ["600519", "300750", "601398"]}

    regimes = compute_regime_series(df_csi300)

    equity = INITIAL
    equity_curve = []
    current_holding = None
    prev_month = None

    all_dates = df_csi300.index
    for date in all_dates:
        if date not in regimes.index:
            continue
        month = (date.year, date.month)
        if month == prev_month:
            # 月内：持有当前仓位，计算当日盈亏
            if current_holding and current_holding in stocks:
                df_h = stocks[current_holding]
                if date in df_h.index and (prev_date := df_h.index[df_h.index.get_loc(date) - 1]) in df_h.index:
                    daily_ret = df_h.loc[date, "Close"] / df_h.loc[prev_date, "Close"] - 1
                    equity *= (1 + daily_ret)
            equity_curve.append({"date": date, "equity": equity, "holding": current_holding})
            continue

        prev_month = month
        regime = regimes[date]

        # 确定新持仓
        if regime == Regime.BULL:
            new_holding = "600519"  # 实盘替换为实时市值排名
        else:
            new_holding = dual_momentum_signal(
                df_510300[:date], df_159920[:date], df_511010[:date]
            )

        # 换仓成本
        if new_holding != current_holding and current_holding is not None:
            equity *= (1 - COMMISSION)

        current_holding = new_holding
        equity_curve.append({"date": date, "equity": equity, "holding": current_holding})

    result = pd.DataFrame(equity_curve).set_index("date")
    cagr = (result["equity"].iloc[-1] / INITIAL) ** (1 / ((result.index[-1] - result.index[0]).days / 365)) - 1
    max_dd = (result["equity"] / result["equity"].cummax() - 1).min()

    print(f"期末资金：¥{result['equity'].iloc[-1]:,.0f}")
    print(f"年化收益（CAGR）：{cagr:.2%}")
    print(f"最大回撤：{max_dd:.2%}")
    return result


if __name__ == "__main__":
    run_china_hybrid_backtest()
```

---

## 九、A股特有风险提示

### 9.1 政策风险（最重要）

A股受政策影响极大，常见冲击包括：
- 教育、游戏、互联网行业的突发监管（2021年教育双减政策单日跌幅可达50%以上）
- 新股上市或退市规则变化
- 熔断机制（2016年1月实施后两日即暂停）

**对策：** 集中持仓的大市值股票（茅台、中国移动）政策风险相对较低，但行业集中的龙头（宁德时代/新能源）政策敏感性更高。

### 9.2 涨跌停下的流动性风险

若持仓股票连续跌停，无法正常平仓。每月换仓信号当日若目标股票跌停，等待次日再执行。

**规则：** 设置最大等待天数（建议3个交易日），超过后以市价强制执行。

### 9.3 QDII额度溢价风险

使用恒生ETF（159920）时，若该ETF溢价率超过2%，改用其他跟踪港股或国际市场的ETF，或直接切换至国债ETF（511010）保守持仓。

```python
def check_qdii_premium(etf_code: str) -> float:
    """检查QDII ETF溢价率，超过2%则警告"""
    spot = ak.fund_etf_spot_em()
    row = spot[spot["基金代码"] == etf_code]
    if row.empty:
        return 0.0
    nav = float(row["单位净值"].iloc[0])
    price = float(row["最新价"].iloc[0])
    return (price / nav - 1) if nav > 0 else 0.0
```

### 9.4 数据质量风险

- AkShare 的历史数据存在个别复权错误，建议与同花顺或通达信复核关键信号
- 流通股本数据需每季度更新（上市公司季报披露后刷新）
- 指数成分股调整（每半年）会影响市值排名，需手动更新候选股池

---

## 十、合规与税务

### 10.1 个人投资者税务

| 收益类型 | 税率 | 说明 |
|---|---|---|
| 股票差价收益 | 免税 | A股个人差价收益目前免征个人所得税 |
| 股票分红 | 5%–20% | 持股时间越长税率越低（>1年享5%优惠） |
| ETF差价收益 | 免税 | 场内ETF交易差价免个税 |
| ETF分红 | 免税 | 多数债券ETF分红免税 |

> **注意：** 税法可能调整，以国家税务总局最新公告为准。

### 10.2 交易账户要求

- 开通融资融券资格前，策略建议使用**现货账户**（普通股票账户）
- 创业板（300开头）：需开通创业板权限（签署风险揭示书）
- 科创板（688开头）：需满足资产门槛（证券资产50万元+2年投资经历）
- 港股通：需满足资产门槛（证券资产50万元）

---

## 十一、快速启动清单

```
□ 1. 安装依赖：pip install akshare tushare pandas numpy matplotlib
□ 2. 注册 Tushare Pro（如需高质量数据）
□ 3. 运行回测脚本验证策略在A股的历史表现
□ 4. 在同花顺/东方财富开立模拟账户，手动执行3个月
□ 5. 确认信号与预期一致后，开立实盘账户
□ 6. 初始资金建议不超过可投资资产的20%
□ 7. 设置月末日历提醒（每月最后一个交易日14:30）
□ 8. 每年1月更新：市值候选股池、流通股本数据
```

---

## 十二、参考资源

| 资源 | 说明 |
|---|---|
| AkShare 文档 | https://akshare.akfun.cn/data/stock.html |
| Tushare Pro 文档 | https://tushare.pro/document/2 |
| 掘金量化文档 | https://www.myquant.cn/docs |
| 同花顺 miniQMT | 在同花顺客户端内搜索"量化交易" |
| 中国证监会官网 | https://www.csrc.gov.cn |
| 上交所信息披露 | https://www.sse.com.cn |

---

*本文档为教育性内容，不构成投资建议。A股市场风险较高，请在充分了解相关风险后谨慎参与。*
