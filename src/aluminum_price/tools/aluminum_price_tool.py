import yfinance as yf
from crewai.tools import BaseTool
from typing import Type
from pydantic import BaseModel, Field


class AluminumPriceToolInput(BaseModel):
    period: str = Field(
        default="5d",
        description="Period to fetch prices: 1d, 5d, 1mo, 3mo"
    )


class AluminumPriceTool(BaseTool):
    name: str = "Aluminum Price Tool"
    description: str = (
        "Fetches aluminum futures price from Yahoo Finance. "
        "Returns current price, trend and recent history. "
        "Use this to get real-time aluminum market data."
    )
    args_schema: Type[BaseModel] = AluminumPriceToolInput

    def _run(self, period: str = "5d") -> str:
        try:
            ticker = yf.Ticker("ALI=F")  # Aluminum Futures CME
            hist = ticker.history(period=period)

            if hist.empty:
                return "No aluminum price data found."

            latest = hist["Close"].iloc[-1]
            oldest = hist["Close"].iloc[0]
            change = ((latest - oldest) / oldest) * 100
            trend = "📈 Rising" if change > 0 else "📉 Falling" if change < 0 else "➡️ Stable"

            return (
                f"Aluminum Futures Price (Yahoo Finance):\n"
                f"- Current price: ${latest:,.2f} USD\n"
                f"- {period} change: {change:+.2f}%\n"
                f"- Trend: {trend}\n"
                f"- Period high: ${hist['High'].max():,.2f}\n"
                f"- Period low: ${hist['Low'].min():,.2f}"
            )

        except Exception as e:
            return f"Error fetching aluminum price: {str(e)}"