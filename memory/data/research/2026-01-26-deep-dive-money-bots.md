# Deep Dive: Autonomous Money-Making Bots Research
**Date:** 2026-01-26
**Status:** Comprehensive Research Complete

---

## Executive Summary

After deep research across GitHub, Reddit (limited results), Twitter/X, and various technical sources, here's the reality of autonomous money-making bots in 2026:

**Bottom Line:** The easy money is gone. The $313→$438K story was latency arbitrage that's now patched. Realistic opportunities exist but require:
- Significant infrastructure investment ($60-190/mo VPS minimum)
- Technical skill (Python, async programming, API integration)
- Capital at risk ($1K-50K+ depending on strategy)
- Acceptance that 70-90% of bot operators lose money

---

## Strategy Comparison Matrix

| Strategy | Capital Needed | Monthly ROI | Sustainability | Technical Complexity | Risk Level |
|----------|---------------|-------------|----------------|---------------------|------------|
| **Polymarket-Kalshi Cross-Platform Arb** | $5K-20K | 1-3% (net) | High (no limiting) | Medium | Medium |
| **Single-Platform Arbitrage** | $1K-5K | 0.5-2% | Medium | Low-Medium | Low |
| **AI Prediction Trading** | $10K+ | -35% to +35% | Varies | High | High |
| **Sports Betting Arbitrage** | $2K-5K | 8-13% | 3-6 months | Low | Low |
| **Esports Latency Arb** | $10K+ | 20%+ | Unknown | Very High | Medium |
| **Crypto DEX Arbitrage** | $5K-100K+ | Variable | Low (competitive) | Very High | Very High |
| **Market Making** | $20K+ | Variable | Medium | High | Medium |

---

## Tier 1: Best Risk/Reward (Recommended Starting Point)

### Polymarket-Kalshi Cross-Platform Arbitrage

**How it works:**
```
Buy YES on Kalshi @ $0.35
Buy NO on Polymarket @ $0.63
Total cost: $0.98
Guaranteed payout: $1.00
Profit: $0.02 (2%)
```

**Reality Check:**
- Need gross spreads of 5-6% to profit after fees
- Net returns typically 1-2%
- **CRITICAL RISK:** Resolution criteria can differ between platforms
  - 2024 shutdown incident: Polymarket resolved YES, Kalshi resolved NO for same event
  - Your "risk-free" arbitrage can become 100% loss

**Best Open Source Implementations:**
1. [earthskyorg/Polymarket-Kalshi-Arbitrage-Bot](https://github.com/earthskyorg/Polymarket-Kalshi-Arbitrage-Bot) - Intelligent market matching, fee accounting
2. [CarlosIbCu/polymarket-kalshi-btc-arbitrage-bot](https://github.com/CarlosIbCu/polymarket-kalshi-btc-arbitrage-bot) - BTC 1-hour markets focus
3. [pmxt library](https://dev.to/realfishsam/how-i-built-a-risk-free-arbitrage-bot-for-polymarket-kalshi-4f) - CCXT-inspired unified wrapper

**Tools:**
- [eventarb.com](https://www.eventarb.com/) - Free arbitrage calculator
- [defirate.com/prediction-markets/calculators](https://defirate.com/prediction-markets/calculators/) - Odds conversion

---

## Tier 2: Moderate Complexity

### AI-Powered Prediction Trading

**Competition Results (Alpha Arena):**
| Model | Return |
|-------|--------|
| DeepSeek | +126% |
| Qwen | +108% |
| GPT-5 | -60% |
| Gemini | -60% |

**Key Insight:** Risk management > raw intelligence

**Best Implementations:**
1. [HKUDS/AI-Trader](https://github.com/HKUDS/AI-Trader) - Live benchmark with MCP architecture
2. [TauricResearch/TradingAgents](https://github.com/TauricResearch/TradingAgents) - LangGraph multi-agent
3. [pipiku915/FinMem-LLM-StockTrading](https://github.com/pipiku915/FinMem-LLM-StockTrading) - Layered memory approach

**Local Option (FREE):**
```bash
ollama run deepseek-r1:32b
# Use for signal generation, not autonomous trading
```

**Cost Range:** $0 (local) to $200-400/month (heavy API usage)

---

### Sports Betting Arbitrage

**Returns:**
- Pre-match: 8-13% monthly ROI
- Live betting: 20-40% monthly ROI

**The Catch:** Account limiting (gubbing) within 3-6 months

**Limiting Speed by Sportsbook:**
1. MGM - Fastest to limit
2. DraftKings - Aggressive
3. Caesars - Quick
4. FanDuel - More lenient
5. BetRivers - Fast

**Why Prediction Markets are Better:**
- No account limiting on Kalshi/Polymarket
- Unlimited sustainability
- Federal regulation (CFTC) vs state gambling licenses

**Best Tools:**
- [OddsJam](https://oddsjam.com) - $99-399/mo, 90+ US books
- [The Odds API](https://the-odds-api.com/) - Free tier (500 req/mo)
- [SportsArbFinder](https://github.com/carterlasalle/SportsArbFinder) - Free, open source

---

## Tier 3: Advanced (High Risk/Reward)

### Esports Latency Arbitrage

**The Edge:** Streams lag 30-40 seconds behind game servers

**How it works:**
1. Connect directly to game APIs (LoL, Dota 2, CS2)
2. Know match outcomes before viewers
3. Trade on prediction markets before prices adjust

**Reported Returns:** $200K+ profits by multiple operators

**Requirements:**
- Direct game API access
- Sub-second infrastructure
- Custom integration work

---

### Crypto/DeFi Arbitrage

**Reality Check:**
- 98% of Solana arbitrage attempts FAIL
- Top bot (jaredfromsubway.eth) made $6M but paid $34M in gas
- Retail outcome: typically break-even to small losses
- Competitive MEV bot: 6-12+ months to build
- Infrastructure: $1000-3500/month

**Only attempt if you have:**
- $100K+ capital
- 6+ months development time
- Deep blockchain knowledge

---

## Success Rate Data

**Polymarket Bot Users:**
- 10-30% achieve consistent profitability
- <1% earn positive abnormal returns net of fees
- 0.5% of users made >$1,000 profit
- Profits concentrated in small group with best infrastructure

**Documented Successes:**
| Trader/Bot | Profit | Strategy |
|------------|--------|----------|
| 0x8dxd | $313→$438K | Latency arb (PATCHED) |
| Igor Mikerin bot | $2.2M | AI probability models |
| 0xalberto | $764/day | BTC-15m arb |
| Top 3 arb wallets | $4.2M | Market rebalancing |

---

## Infrastructure Requirements

### VPS Options (QuantVPS)

| Plan | Cost | Specs | Use Case |
|------|------|-------|----------|
| Lite | $60/mo | 4 cores, 8GB RAM | Basic arbitrage |
| Pro | $100/mo | 6 cores, 16GB RAM | Multiple markets |
| Ultra | $190/mo | 24 cores, 64GB RAM | HFT/ML |

**Location:** Amsterdam (best for Polymarket) or New York

**Latency Targets:**
- HFT/scalping: sub-1ms (professional benchmark)
- Market making: sub-10ms
- Home internet: 150ms+ (unviable for time-sensitive strategies)

---

## Key GitHub Repositories

### Polymarket
| Repo | Stars | Purpose |
|------|-------|---------|
| [Polymarket/agents](https://github.com/Polymarket/agents) | 1.9K | Official AI framework |
| [Polymarket/py-clob-client](https://github.com/Polymarket/py-clob-client) | - | Official Python SDK |
| [warproxxx/poly-maker](https://github.com/warproxxx/poly-maker) | 796 | Market making (NOT PROFITABLE per creator) |
| [0xalberto/polymarket-arbitrage-bot](https://github.com/0xalberto/polymarket-arbitrage-bot) | 68 | Arb bot (strategy FOR SALE) |

### Kalshi
| Repo | Stars | Purpose |
|------|-------|---------|
| [OctagonAI/kalshi-deep-trading-bot](https://github.com/OctagonAI/kalshi-deep-trading-bot) | - | OpenAI-powered decisions |
| [ryanfrigo/kalshi-ai-trading-bot](https://github.com/ryanfrigo/kalshi-ai-trading-bot) | - | Grok-4 multi-agent |
| [yllvar/Kalshi-Quant-TeleBot](https://github.com/yllvar/Kalshi-Quant-TeleBot) | - | Enterprise-grade with Telegram |

### General Quant
| Repo | Stars | Purpose |
|------|-------|---------|
| [quant-science/sunday-quant-scientist](https://github.com/quant-science/sunday-quant-scientist) | 1.7K | 48 algo trading examples |
| [tensortrade-org/tensortrade](https://github.com/tensortrade-org/tensortrade) | - | RL trading framework |
| [je-suis-tm/quant-trading](https://github.com/je-suis-tm/quant-trading) | - | 20+ strategies |

---

## API Rate Limits

### Polymarket CLOB
| Endpoint | Limit |
|----------|-------|
| GET /books (API) | 50 req/10s |
| POST /order (burst) | 500/10s |
| POST /order (sustained) | 3000/10min |
| Batch orders | 15 max |

### Kalshi
- Tiered access based on trading volume
- Rate limits scale with account level

---

## @quantscience_ Resources

**Twitter/X:** [@quantscience_](https://x.com/quantscience_)
- 472% return strategy thread
- TensorTrade announcements
- Free algo trading workshops

**GitHub:** [quant-science](https://github.com/quant-science/)
- sunday-quant-scientist (1.7K stars)
- vectorbt_backtesting
- zipline_backtesting

**Topics Covered:**
- Technical indicators (MACD, RSI, ATR)
- Portfolio management (Risk Parity, HRP, Kelly Criterion)
- Machine learning (Autoencoders, K-means, Markov models)
- Trading strategies (Mean reversion, 3-day pullback)

**Tools Recommended:**
OpenBB SDK, Polars, Riskfolio, Alphalens, QuantStats, PyTimeTK

---

## Recommended Path for You

### Phase 1: Learn & Prototype (Weeks 1-4)
1. Clone [Polymarket/agents](https://github.com/Polymarket/agents)
2. Set up local development with py-clob-client
3. Study [quant-science/sunday-quant-scientist](https://github.com/quant-science/sunday-quant-scientist)
4. Paper trade on Kalshi demo environment

### Phase 2: Simple Arbitrage (Weeks 5-8)
1. Set up VPS in Amsterdam ($60/mo)
2. Deploy simple arbitrage detector (eventarb.com data)
3. Start with $1K on Kalshi (US-legal)
4. Target: Validate 1-2% net returns work

### Phase 3: Cross-Platform (Weeks 9-12)
1. Add Polymarket integration (requires non-US approach)
2. Build pmxt-style unified interface
3. Implement rotation strategy (enter on spread, exit on closure)
4. Scale capital to $5-10K

### Phase 4: AI Enhancement (Months 4+)
1. Add DeepSeek local model for signal generation
2. Implement position sizing (Kelly Criterion)
3. Build proper risk management (circuit breakers, position limits)
4. Consider market making on low-volatility markets

---

## Red Flags to Avoid

1. **Any bot claiming guaranteed profits** - There are none
2. **Strategies that "worked last month"** - Likely patched
3. **Copy trading without understanding** - You won't know when to exit
4. **Undocumented repos** - Security risk
5. **Paying for "secret strategies"** - Usually scams
6. **Ignoring fees** - Most arb opportunities disappear after fees
7. **Assuming same resolution criteria** - Verify manually

---

## Legal Considerations (Arizona)

**Sports Betting:**
- Legal since Sept 2021
- 14 active sportsbooks
- Arbitrage is LEGAL but books can limit you

**Prediction Markets:**
- Kalshi: CFTC-regulated, US-legal
- Polymarket: ToS prohibits US persons (use at own risk)

**Tax:**
- Arbitrage income = taxable
- Keep detailed records
- Consider consulting tax professional

---

## Sources

### News & Analysis
- [Finance Magnates - Dynamic Fees](https://www.financemagnates.com/cryptocurrency/polymarket-introduces-dynamic-fees-to-curb-latency-arbitrage-in-short-term-crypto-markets/)
- [Yahoo Finance - Arbitrage Bots Dominate](https://finance.yahoo.com/news/arbitrage-bots-dominate-polymarket-millions-100000888.html)
- [BeInCrypto - Bots vs Humans](https://beincrypto.com/arbitrage-bots-polymarket-humans/)
- [QuantVPS Guides](https://www.quantvps.com/blog/)

### Twitter/X Accounts
- [@quantscience_](https://x.com/quantscience_) - Algo trading education
- [@itspaulai](https://x.com/itspaulai) - Local AI agent setups
- [@tom_doerr](https://x.com/tom_doerr) - AI trading frameworks

### Tutorials
- [dev.to - Risk-Free Arbitrage Bot](https://dev.to/realfishsam/how-i-built-a-risk-free-arbitrage-bot-for-polymarket-kalshi-4f)
- [Medium - TensorTrade Guide](https://medium.com/coding-nexus/tensortrade-a-guide-to-building-reinforcement-learning-trading-bots-in-python-0a0efcda3caa)
- [QuantPedia - Systematic Edges](https://quantpedia.com/systematic-edges-in-prediction-markets/)

---

*Research compiled: 2026-01-26*
*Next update: After prototype testing*

---

## ADDENDUM: Commodities & Undervalued Markets Deep Dive

### Your Copper Thesis - Analysis

You're onto something. Here's the data:

**Supply/Demand:**
- 2026 deficit: 150,000-330,000 tonnes (reversed from 200K+ surplus forecast)
- AI data centers: 500,000 tonnes/year by 2030, 1.1M tonnes by 2030
- Only 70% of 2035 demand can be met with current supply trajectory
- 30% supply deficit possible by 2035 (IEA warning)

**Price Targets:**
| Institution | 2026 Target | Thesis |
|-------------|-------------|--------|
| **JPMorgan** | $12,500/ton | Bullish - 330K deficit |
| **UBS** | $13,000/ton | Bullish |
| **Citi** | $12,000-14,000/ton | Bullish - AI/energy transition |
| **Goldman Sachs** | $10,000-11,000/ton | Bearish - still surplus |
| **TD Cowen** | $5.25/lb (~$11,500/ton) | Raised from $4.40 |

**Current Price:** ~$13,000/ton (already at all-time highs)

**The Bull Case:**
- Structural deficit starting to materialize
- AI data center buildout accelerating
- 25%+ US tariffs on refined copper likely by June 2026
- Energy transition demand (EVs, solar, grid)
- Years of mining underinvestment

**The Bear Case (Goldman):**
- Current prices already reflect much of the thesis
- Global surplus still exists short-term
- China demand uncertainty
- Substitution at high prices

**How to Trade It:**
| Vehicle | Ticker | Expense | Best For |
|---------|--------|---------|----------|
| Futures ETF | CPER | 1.06% | Short-term moves |
| Miners ETF | COPX | 0.65% | Long-term exposure, +95% YTD |
| Individual Miners | FCX, SCCO | N/A | Concentrated bets |
| Micro Futures | MHG | Varies | Futures account, leverage |

**Recommendation:** If you believe the thesis, COPX for long-term (miners benefit from production + price), CPER for short-term price moves. Limit to 2-5% of portfolio.

---

### Other Undervalued Commodities

**Uranium - Strongest Thesis**
- 2 billion pound cumulative deficit over 20 years (Goldman)
- Current $76-80/lb NOT high enough to restart idled mines
- Nuclear renaissance: US, China, India, EU all expanding
- Doug Casey: "Compelling" for long-term speculators
- ETFs: URA (Global X Uranium ETF), URNM (Sprott)

**Silver - Structural Deficit**
- Demand +17% since 2016 (solar panels +143%)
- Supply -8.8% over same period
- 212M oz inventory replenished but demand accelerating
- First time gold/silver/copper ALL hit ATH same year since 1980

**Lithium - Cautious**
- Bounce off bottom but supply restarts cap upside
- More volatile, China dominance risk
- Better to play via EV battery makers

---

### Most Predictable Markets (Target These)

| Market | Edge Source | How to Exploit |
|--------|-------------|----------------|
| **Weather (Kalshi)** | NWS data vs forecast divergence | Track actual NWS readings |
| **LoL Esports** | Favorites win more consistently | Back favorites, domain expertise |
| **MLB Moneylines** | Statistical inefficiencies | Early line betting |
| **College Football** | Favorite-longshot bias | Bet favorites in low-liquidity |
| **NFL Player Props** | 57.9% hit rate on 10%+ edge | Passing yards overs (93.8%) |

**Avoid:**
- NBA/NHL spreads (too efficient)
- Sunday NFL spreads (priced in by game time)
- Political markets (N=1, manipulation risk)

---

### Undervalued Prediction Market Opportunities

**1. Polymarket Airdrop Farming**
- $750M airdrop confirmed against $9B valuation
- $50K lifetime volume = top 1.74% of traders
- Strategy: Trade consistently on 95%+ certainty events
- Low risk if betting on near-certainties

**2. New Platform Early Access**
- DraftKings Prediction (Q1 2026)
- Fanatics Markets Phase 2
- Polymarket US (90% chance CFTC approval by Q2 2026)
- Early = inefficient pricing + liquidity incentives

**3. Niche Categories**
- Entertainment (awards shows)
- Weather events
- Smaller sports leagues
- Less bot competition in these verticals

**4. Far-Future Events**
- Biased toward 50% due to capital lockup aversion
- If you have conviction + patience, edge exists

**5. News Event Windows**
- 30-60 second emotional mispricing after breaking news
- Requires fast infrastructure + news monitoring

---

### Crypto/DeFi Edges (2026)

| Strategy | Returns | Capital | Competition |
|----------|---------|---------|-------------|
| **Funding Rate Arb** | 20-115% | $5-50K | Moderate |
| **RWA Yields (Ondo)** | 4-8% | $1K+ | Low |
| **ZKsync DEXs** | 10-30% | $10-100K | Low-Moderate |
| **Stablecoin Depegging** | Event-driven | $1-10K | Moderate |

**Specific Opportunities:**
- Bybit/Binance have built-in funding rate arb tools
- ZKsync Era DEXs have 5-8x higher spreads than Arbitrum/Base (less MEV)
- Pendle/Eigen/Lido have extremely low MCAP/TVL ratios (0.03-0.06)

**Avoid:**
- Ethereum mainnet MEV (top 2 builders control 90%+)
- Solana high-frequency (bots consume 40% of blockspace)
- Unsustainable yield farms (token emissions = Ponzi)

---

### Sports Betting Specific Edges

**Tier 1 - Highest Expected Value:**
1. **NFL Player Props** - PFF tool hit 57.9%, passing yards overs at 93.8% (15-1)
2. **Small Conference College Basketball** - Lines don't move, less public action
3. **MLB Totals with Umpire Data** - David Rackley: +18.6% ROI to overs

**Tier 2 - Moderate Edge:**
4. **NBA Player Props** - Back-to-back exploitation, injury reaction
5. **Closing Line Value Hunting** - Bet early, track your CLV religiously
6. **Live Soccer** - Red card reactions, momentum detection

**Key Metrics:**
- Need 52.38% to break even at -110
- Sharps win at 55-60%
- Professional ROI: 2-5% (anything higher unsustainable)
- CLV is the best predictor of long-term profit

---

### Commodity Supercycle Thesis

This is becoming mainstream, not contrarian:
- Years of mining underinvestment
- Energy transition acceleration
- AI infrastructure buildout
- Defense spending increases
- Global South urbanization

**2026 Price Targets:**
| Commodity | Current | Target | Upside |
|-----------|---------|--------|--------|
| Gold | ~$4,000/oz | $5,000+ (JPM) | 25%+ |
| Copper | ~$13,000/ton | $12,500-14,000 | Flat to 8% |
| Silver | ~$50/oz | TBD | High volatility |
| Uranium | $76-80/lb | Higher long-term | Structural |

**Risk:** If thesis is already priced in, limited upside. Goldman's bearish copper view suggests some caution.

---

### Recommended Portfolio Allocation

For a bot-assisted trading operation:

| Category | Allocation | Strategy |
|----------|------------|----------|
| Prediction Markets (Kalshi) | 30% | Cross-platform arb + niche categories |
| Commodities (COPX, URA) | 15% | Long-term structural plays |
| Crypto Funding Arb | 20% | Automated via Bybit/Binance |
| Sports Props | 20% | NFL/MLB with edge detection |
| Cash/Stables | 15% | Opportunity fund |

**Total Capital Needed:** $10-50K for meaningful diversification

---

*Commodity addendum added: 2026-01-26*
