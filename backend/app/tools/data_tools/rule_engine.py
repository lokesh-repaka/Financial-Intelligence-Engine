from typing import Dict, Any, List
from app.core.interfaces.tool_interface import ITool, ToolResult
from app.config import settings

class RuleEngineTool(ITool):
    @property
    def name(self) -> str:
        return "rule_engine"

    @property
    def description(self) -> str:
        return "Checks transactions against known policy rules. Returns a score and list of violated rules."

    async def run(self, input_data: Dict[str, Any]) -> ToolResult:
        """
        input_data should be a dictionary containing transaction and feature data.
        Expected keys: amount, is_weekend, is_month_end, deviation_ratio, txn_count_last_24h, freq_ratio, etc.
        """
        flags = []
        score_contribution = 0
        
        amount = input_data.get("amount", 0)
        is_weekend = input_data.get("is_weekend", False)
        is_month_end = input_data.get("is_month_end", False)
        deviation_ratio = input_data.get("deviation_ratio")
        txn_count_last_24h = input_data.get("txn_count_last_24h", 0)
        freq_ratio = input_data.get("freq_ratio")

        # Rule 1 — Large Transaction
        if amount > settings.LARGE_TXN_THRESHOLD:
            flags.append(f"Large transaction: ${amount} exceeds ${settings.LARGE_TXN_THRESHOLD}")
            score_contribution += 40

        # Rule 2 — Weekend Transaction
        if is_weekend and settings.WEEKEND_FLAG:
            flags.append("Transaction on weekend")
            score_contribution += 15

        # Rule 3 — Month-End Spike
        if is_month_end and settings.MONTH_END_FLAG and deviation_ratio is not None:
            if deviation_ratio > 2.0:
                flags.append(f"Month-end transaction is {deviation_ratio:.1f}x above rolling avg")
                score_contribution += 25

        # Rule 4 — High Frequency
        if txn_count_last_24h > settings.HIGH_FREQ_24H:
            flags.append(f"User made {txn_count_last_24h} transactions in last 24h (threshold: {settings.HIGH_FREQ_24H})")
            score_contribution += 35

        # Rule 5 — Frequency Spike
        if freq_ratio is not None and freq_ratio > settings.FREQ_SPIKE_RATIO:
            flags.append(f"Transaction frequency is {freq_ratio:.1f}x above user baseline")
            score_contribution += 30

        normalized_score = min(score_contribution, 100) / 100.0
        is_anomaly = normalized_score > settings.RULE_ANOMALY_THRESHOLD
        
        return ToolResult(
            score=normalized_score,
            is_anomaly=is_anomaly,
            raw_output={"flags": flags, "rules_triggered": len(flags)},
            confidence=1.0 # Rules are deterministic
        )
