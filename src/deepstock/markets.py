"""Strategy coverage categories; not exchange permissions or trading authority."""
from enum import StrEnum


class StrategyMarket(StrEnum):
    US = "US"
    CN = "CN"
    BOTH = "Both"


MARKET_LABELS = {StrategyMarket.US: "US equities", StrategyMarket.CN: "A-shares", StrategyMarket.BOTH: "Both"}
