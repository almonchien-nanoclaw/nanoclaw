"""Shioaji MCP server — read-only Taiwan securities analysis.

Exposes Shioaji (SinoTrade) brokerage APIs as MCP tools. Supports a mock mode
for offline development when SHIOAJI_MOCK=1 or credentials are missing.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import date, datetime, timedelta
from typing import Any

from mcp.server.fastmcp import FastMCP

MOCK = os.environ.get("SHIOAJI_MOCK", "1") == "1"
API_KEY = os.environ.get("SHIOAJI_API_KEY", "")
SECRET_KEY = os.environ.get("SHIOAJI_SECRET_KEY", "")
SIMULATION = os.environ.get("SHIOAJI_SIMULATION", "1") == "1"

_api: Any = None


def _log(msg: str) -> None:
    print(f"[shioaji-mcp] {msg}", file=sys.stderr, flush=True)


def _get_api() -> Any:
    global _api
    if _api is not None:
        return _api
    if MOCK or not API_KEY or not SECRET_KEY:
        return None
    import shioaji as sj

    api = sj.Shioaji(simulation=SIMULATION)
    api.login(api_key=API_KEY, secret_key=SECRET_KEY)
    _log(f"Logged in (simulation={SIMULATION})")
    _api = api
    return api


def _effective_mode() -> str:
    if MOCK:
        return "mock"
    if not API_KEY or not SECRET_KEY:
        return "mock-fallback-no-credentials"
    return "simulation" if SIMULATION else "live"


def _mock_snapshot(code: str) -> dict:
    return {
        "code": code,
        "name": f"Mock Stock {code}",
        "close": 600.0,
        "open": 595.0,
        "high": 610.0,
        "low": 590.0,
        "volume": 12345,
        "change": 5.0,
        "change_pct": 0.84,
        "ts": datetime.now().isoformat(),
    }


def _mock_kbars(code: str, start: str, end: str) -> list[dict]:
    start_d = date.fromisoformat(start)
    end_d = date.fromisoformat(end)
    out = []
    day = start_d
    price = 600.0
    while day <= end_d:
        if day.weekday() < 5:
            out.append(
                {
                    "ts": day.isoformat(),
                    "open": price,
                    "high": price + 5,
                    "low": price - 3,
                    "close": price + 2,
                    "volume": 10000 + (day.day * 100),
                }
            )
            price += 1.5
        day += timedelta(days=1)
    return out


mcp = FastMCP("shioaji-analysis")


@mcp.tool()
def mode() -> dict:
    """Report whether server is running in mock or real mode."""
    return {
        "mode": _effective_mode(),
        "simulation": SIMULATION,
        "has_api_key": bool(API_KEY),
        "has_secret_key": bool(SECRET_KEY),
    }


@mcp.tool()
def search_stock(code: str) -> dict:
    """Look up a Taiwan-listed stock by its 4-digit code (e.g. "2330")."""
    if _effective_mode().startswith("mock"):
        return {
            "code": code,
            "symbol": code,
            "name": f"Mock Stock {code}",
            "exchange": "TSE",
            "category": "半導體",
            "reference": 600.0,
            "limit_up": 660.0,
            "limit_down": 540.0,
            "note": "mock data",
        }
    api = _get_api()
    contract = api.Contracts.Stocks[code]
    if contract is None:
        return {"error": f"Stock {code} not found"}
    return {
        "code": contract.code,
        "symbol": contract.symbol,
        "name": contract.name,
        "exchange": str(contract.exchange),
        "category": contract.category,
        "reference": contract.reference,
        "limit_up": contract.limit_up,
        "limit_down": contract.limit_down,
        "day_trade": str(contract.day_trade),
    }


@mcp.tool()
def get_snapshot(codes: list[str]) -> dict:
    """Get real-time (or simulation delayed) snapshot quotes for one or more stocks."""
    if _effective_mode().startswith("mock"):
        return {"snapshots": [_mock_snapshot(c) for c in codes], "note": "mock data"}
    api = _get_api()
    contracts = [api.Contracts.Stocks[c] for c in codes if api.Contracts.Stocks[c]]
    if not contracts:
        return {"error": "No valid codes", "snapshots": []}
    snaps = api.snapshots(contracts)
    return {
        "snapshots": [
            {
                "code": s.code,
                "exchange": str(s.exchange),
                "open": s.open,
                "high": s.high,
                "low": s.low,
                "close": s.close,
                "tick_type": str(s.tick_type),
                "change_price": s.change_price,
                "change_rate": s.change_rate,
                "change_type": str(s.change_type),
                "average_price": s.average_price,
                "volume": s.volume,
                "total_volume": s.total_volume,
                "amount": s.amount,
                "total_amount": s.total_amount,
                "yesterday_volume": s.yesterday_volume,
                "buy_price": s.buy_price,
                "buy_volume": s.buy_volume,
                "sell_price": s.sell_price,
                "sell_volume": s.sell_volume,
                "ts": s.ts,
            }
            for s in snaps
        ]
    }


@mcp.tool()
def get_kbars(code: str, start: str, end: str) -> dict:
    """Get daily K-bar (OHLCV) history for a stock.

    Args:
        code: stock code, e.g. "2330"
        start: start date YYYY-MM-DD
        end:   end   date YYYY-MM-DD (inclusive)
    """
    if _effective_mode().startswith("mock"):
        return {"code": code, "bars": _mock_kbars(code, start, end), "note": "mock data"}
    api = _get_api()
    contract = api.Contracts.Stocks[code]
    if contract is None:
        return {"error": f"Stock {code} not found"}
    kbars = api.kbars(contract=contract, start=start, end=end)
    import pandas as pd

    df = pd.DataFrame({**kbars})
    df["ts"] = pd.to_datetime(df["ts"])
    bars = [
        {
            "ts": row.ts.isoformat(),
            "open": float(row.Open),
            "high": float(row.High),
            "low": float(row.Low),
            "close": float(row.Close),
            "volume": int(row.Volume),
        }
        for row in df.itertuples(index=False)
    ]
    return {"code": code, "bars": bars}


@mcp.tool()
def get_ticks(code: str, day: str) -> dict:
    """Get all ticks for a given trading day.

    Args:
        code: stock code
        day:  trading day YYYY-MM-DD
    """
    if _effective_mode().startswith("mock"):
        return {
            "code": code,
            "day": day,
            "ticks": [
                {"ts": f"{day}T09:00:{s:02d}", "close": 600.0 + s * 0.5, "volume": 10}
                for s in range(0, 30, 5)
            ],
            "note": "mock data",
        }
    api = _get_api()
    contract = api.Contracts.Stocks[code]
    if contract is None:
        return {"error": f"Stock {code} not found"}
    ticks = api.ticks(contract=contract, date=day)
    return {
        "code": code,
        "day": day,
        "ticks": [
            {"ts": t, "close": c, "volume": v}
            for t, c, v in zip(ticks.ts, ticks.close, ticks.volume)
        ],
    }


@mcp.tool()
def list_positions() -> dict:
    """List current stock positions in the logged-in account."""
    if _effective_mode().startswith("mock"):
        return {
            "positions": [
                {
                    "code": "2330",
                    "direction": "Buy",
                    "quantity": 1,
                    "price": 600.0,
                    "pnl": 0.0,
                    "yd_quantity": 1,
                }
            ],
            "note": "mock data",
        }
    api = _get_api()
    positions = api.list_positions(api.stock_account)
    return {
        "positions": [
            {
                "id": p.id,
                "code": p.code,
                "direction": str(p.direction),
                "quantity": p.quantity,
                "price": p.price,
                "last_price": p.last_price,
                "pnl": p.pnl,
                "yd_quantity": p.yd_quantity,
            }
            for p in positions
        ]
    }


@mcp.tool()
def list_profit_loss(start: str, end: str) -> dict:
    """List realized profit/loss within a date range.

    Args:
        start: YYYY-MM-DD
        end:   YYYY-MM-DD (inclusive)
    """
    if _effective_mode().startswith("mock"):
        return {
            "items": [
                {
                    "code": "2330",
                    "date": start,
                    "quantity": 1,
                    "pnl": 2500.0,
                    "entry_price": 595.0,
                    "cover_price": 620.0,
                }
            ],
            "note": "mock data",
        }
    api = _get_api()
    items = api.list_profit_loss(api.stock_account, begin_date=start, end_date=end)
    return {
        "items": [
            {
                "id": it.id,
                "code": it.code,
                "date": str(it.date),
                "quantity": it.quantity,
                "pnl": it.pnl,
                "entry_price": it.entry_price,
                "cover_price": it.cover_price,
            }
            for it in items
        ]
    }


if __name__ == "__main__":
    mcp.run()
