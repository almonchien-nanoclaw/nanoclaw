---
name: shioaji-analysis
description: Read-only Taiwan stock market analysis via SinoTrade Shioaji API. Use when the user asks about Taiwan-listed stocks (e.g. 2330, 0050) — real-time quotes, K-bar history, tick data, positions, realized P&L. Never places, modifies, or cancels orders.
---

# Taiwan Stock Analysis (Shioaji)

All tools are read-only. No order placement. When `SHIOAJI_MOCK=1` or credentials are absent, returns deterministic mock data — note this in your reply so the user knows the numbers aren't live.

## Tools (prefixed `mcp__shioaji__`)

| Tool | Purpose |
|------|---------|
| `mode` | Report current mode: `mock`, `simulation`, or `live` |
| `search_stock(code)` | Basic contract info (name, category, reference, limits) |
| `get_snapshot(codes)` | Real-time quote snapshot for a list of codes |
| `get_kbars(code, start, end)` | Daily OHLCV history |
| `get_ticks(code, day)` | All ticks for one trading day |
| `list_positions()` | Current stock positions in the logged-in account |
| `list_profit_loss(start, end)` | Realized P&L in a date range |

## Typical flows

**Quote check** — user says 「2330 現在多少？」:
1. `mcp__shioaji__get_snapshot(codes=["2330"])`
2. Report close, change %, volume. If `note: "mock data"` is present, tell the user this is placeholder.

**Trend / simple TA** — user asks about recent trend:
1. `mcp__shioaji__get_kbars(code="2330", start=<30 days ago>, end=<today>)`
2. Summarize: direction, range, volume pattern. Don't make price predictions.

**Portfolio review**:
1. `mcp__shioaji__list_positions()`
2. Compute unrealized P&L, concentration, notes.

## Rules

- **Never call any write/order tools** — none exist here; the server is read-only by design.
- When a stock code looks wrong (not 4 digits, or not found), return the error from `search_stock` — don't invent a company.
- For dates, use ISO `YYYY-MM-DD`. Taiwan market holidays: the API returns empty bars — state that, don't invent data.
- Always mention the mode if not `live`: mock means fake sample data; simulation means 20-min delayed TW market data.

## When NOT to use

- Non-Taiwan markets (US, HK, JP) — say so and suggest an alternative.
- Any kind of order placement or modification — this skill is analysis-only.
