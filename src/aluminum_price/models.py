from typing import List, Literal
from pydantic import BaseModel, Field


class RiskData(BaseModel):
    level: Literal["high", "medium", "low"]
    score: int = Field(..., ge=0, le=100)
    label: str
    summary: str


class PriceData(BaseModel):
    current: float
    currency: str = "USD"
    delta_pct: float
    trend: Literal["up", "down"]
    history_labels: List[str]
    history_values: List[float]


class ImpactDistribution(BaseModel):
    high: int
    medium: int
    low: int


class TopRiskDriver(BaseModel):
    name: str
    horizon: str


class NewsItem(BaseModel):
    headline: str
    source: str
    date: str
    url: str
    impact: Literal["high", "medium", "low"]
    tag: Literal["tariff", "energy", "supply", "demand", "geo", "esg"]


class Recommendation(BaseModel):
    title: str
    description: str
    priority: Literal["urgent", "short", "watch"]
    priority_label: str


class DashboardData(BaseModel):
    generated_at: str
    risk: RiskData
    price: PriceData
    impact_distribution: ImpactDistribution
    top_risk_driver: TopRiskDriver
    news: List[NewsItem]
    recommendations: List[Recommendation]
