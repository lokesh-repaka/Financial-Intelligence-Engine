from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, desc, cast, Date
from uuid import UUID
from datetime import datetime, date, timedelta
from typing import List, Optional, Dict, Any
from decimal import Decimal
import json
import logging

from app.domain.models.transaction import Transaction
from app.domain.models.anomaly import Anomaly
from app.domain.models.report import Report
from app.domain.schemas.reports import DailyReport, WeeklyReport, ImpactReport
from app.core.interfaces.llm_interface import ILLMClient

logger = logging.getLogger(__name__)

class ReportService:
    def __init__(self, db: AsyncSession, llm: Optional[ILLMClient] = None):
        self.db = db
        self._llm = llm

    async def get_daily_report(self, tenant_id: UUID, report_date: date) -> DailyReport:
        existing = await self._get_cached_report(tenant_id, "daily", report_date)
        if existing:
            return DailyReport(**existing.data)

        report_data = await self._compute_daily_data(tenant_id, report_date)
        
        # Generate AI Summary
        if self._llm:
            report_data.ai_summary = await self._generate_daily_summary(report_data)

        await self._persist_report(tenant_id, "daily", report_date, report_data.model_dump())
        return report_data

    async def get_weekly_report(self, tenant_id: UUID, week_start: date) -> WeeklyReport:
        existing = await self._get_cached_report(tenant_id, "weekly", week_start)
        if existing:
            return WeeklyReport(**existing.data)

        daily_reports = []
        total_at_risk = Decimal("0")
        for i in range(7):
            d = week_start + timedelta(days=i)
            daily = await self.get_daily_report(tenant_id, d)
            daily_reports.append(daily)
            total_at_risk += daily.total_risk_amount

        repeated = await self._compute_repeated_offenders(tenant_id, week_start)

        prev_week_start = week_start - timedelta(days=7)
        prev_week = await self._get_cached_report(tenant_id, "weekly", prev_week_start)
        wow_change = 0.0
        if prev_week:
            prev_amount = float(prev_week.total_risk_amount)
            if prev_amount > 0:
                wow_change = ((float(total_at_risk) - prev_amount) / prev_amount) * 100

        report_data = WeeklyReport(
            week_start=week_start,
            week_end=week_start + timedelta(days=6),
            daily_breakdown=daily_reports,
            week_over_week_change=round(wow_change, 2),
            repeated_offenders=repeated,
            highest_risk_day=max(daily_reports, key=lambda x: x.high_risk_count).report_date if daily_reports else week_start,
            total_amount_at_risk=total_at_risk
        )

        # Generate AI Summary
        if self._llm:
            report_data.ai_summary = await self._generate_weekly_summary(report_data)

        await self._persist_report(tenant_id, "weekly", week_start, report_data.model_dump())
        return report_data

    async def _generate_daily_summary(self, report: DailyReport) -> str:
        system_prompt = "You are a senior financial risk analyst. Provide a 2-3 sentence grounded summary of the daily risk report."
        user_prompt = f"""
Daily Report Date: {report.report_date}
Total Transactions: {report.total_transactions}
Anomalies Found: {report.high_risk_count} High, {report.medium_risk_count} Medium
Total Amount at Risk: ${report.total_risk_amount:,.2f}
Top Risky Users: {json.dumps(report.top_risky_users)}
Top Risky Vendors: {json.dumps(report.top_risky_vendors)}

Please summarize the primary risks and highlight any significant entities.
"""
        try:
            return await self._llm.complete(system_prompt, user_prompt)
        except Exception as e:
            logger.error(f"Daily summary generation failed: {e}")
            return "Summary generation unavailable."

    async def _generate_weekly_summary(self, report: WeeklyReport) -> str:
        system_prompt = "You are a senior financial risk analyst. Provide a 3-4 sentence grounded summary of the weekly risk trends."
        user_prompt = f"""
Weekly Report: {report.week_start} to {report.week_end}
Total Amount at Risk: ${report.total_amount_at_risk:,.2f}
Week-over-Week Change: {report.week_over_week_change}%
Repeated Offenders: {json.dumps(report.repeated_offenders)}
Highest Risk Day: {report.highest_risk_day}

Summarize the weekly trend, mentioning if risk is increasing and highlighting repeated offenders.
"""
        try:
            return await self._llm.complete(system_prompt, user_prompt)
        except Exception as e:
            logger.error(f"Weekly summary generation failed: {e}")
            return "Summary generation unavailable."

    async def _compute_daily_data(self, tenant_id: UUID, report_date: date) -> DailyReport:
        start_dt = datetime.combine(report_date, datetime.min.time())
        end_dt = datetime.combine(report_date, datetime.max.time())
        
        filters = [
            Transaction.tenant_id == tenant_id,
            Transaction.date >= start_dt,
            Transaction.date <= end_dt
        ]

        total_query = select(func.count(Transaction.id)).where(and_(*filters))
        total_transactions = (await self.db.execute(total_query)).scalar() or 0

        risk_query = (
            select(Anomaly.risk_level, func.count(Anomaly.id), func.sum(Transaction.amount))
            .join(Transaction, Anomaly.transaction_id == Transaction.id)
            .where(and_(*filters))
            .group_by(Anomaly.risk_level)
        )
        risk_res = (await self.db.execute(risk_query)).all()
        
        counts = {"High": 0, "Medium": 0, "Low": 0}
        total_risk_amount = Decimal("0")
        for level, count, amount in risk_res:
            counts[level] = count
            if level in ["High", "Medium"]:
                total_risk_amount += amount or Decimal("0")

        # Top risky users
        user_query = (
            select(Transaction.user_id, func.avg(Anomaly.hybrid_score).label("score"), func.count(Anomaly.id).label("count"))
            .join(Anomaly, Transaction.id == Anomaly.transaction_id)
            .where(and_(*filters))
            .group_by(Transaction.user_id)
            .order_by(desc("score"))
            .limit(5)
        )
        top_users = (await self.db.execute(user_query)).all()

        # GAP-10: Top risky vendors
        vendor_query = (
            select(Transaction.vendor_id, func.avg(Anomaly.hybrid_score).label("score"), func.count(Anomaly.id).label("count"))
            .join(Anomaly, Transaction.id == Anomaly.transaction_id)
            .where(and_(*filters))
            .group_by(Transaction.vendor_id)
            .order_by(desc("score"))
            .limit(5)
        )
        top_vendors = (await self.db.execute(vendor_query)).all()

        return DailyReport(
            report_date=report_date,
            total_transactions=total_transactions,
            high_risk_count=counts["High"],
            medium_risk_count=counts["Medium"],
            low_risk_count=counts["Low"],
            total_risk_amount=total_risk_amount,
            top_risky_users=[{"user_id": r.user_id, "score": float(r.score), "count": r.count} for r in top_users],
            top_risky_vendors=[{"vendor_id": r.vendor_id, "score": float(r.score), "count": r.count} for r in top_vendors]
        )

    async def _compute_repeated_offenders(self, tenant_id: UUID, week_start: date) -> List[Dict[str, Any]]:
        start_dt = datetime.combine(week_start, datetime.min.time())
        end_dt = start_dt + timedelta(days=7)
        
        # Subquery to get distinct days per user with anomalies
        subq = (
            select(
                Transaction.user_id,
                cast(Transaction.date, Date).label("d")
            )
            .join(Anomaly, Transaction.id == Anomaly.transaction_id)
            .where(Transaction.tenant_id == tenant_id)
            .where(Transaction.date >= start_dt)
            .where(Transaction.date < end_dt)
            .where(Anomaly.is_flagged == True)
            .distinct()
        ).subquery()

        query = (
            select(subq.c.user_id, func.count(subq.c.d).label("days_count"))
            .group_by(subq.c.user_id)
            .having(func.count(subq.c.d) >= 3)
            .order_by(desc("days_count"))
        )
        res = (await self.db.execute(query)).all()
        return [{"user_id": r.user_id, "days_active": r.days_count} for r in res]

    async def _get_cached_report(self, tenant_id: UUID, rtype: str, rdate: date):
        query = select(Report).where(
            and_(
                Report.tenant_id == tenant_id,
                Report.report_type == rtype,
                Report.report_date == rdate
            )
        )
        return (await self.db.execute(query)).scalar_one_or_none()

    async def _persist_report(self, tenant_id: UUID, rtype: str, rdate: date, data: dict):
        def default_serializer(obj):
            if isinstance(obj, (Decimal, date, datetime)):
                return str(obj)
            raise TypeError("Type not serializable")

        report = Report(
            tenant_id=tenant_id,
            report_type=rtype,
            report_date=rdate,
            total_transactions=data.get("total_transactions", 0),
            high_risk_count=data.get("high_risk_count", 0),
            medium_risk_count=data.get("medium_risk_count", 0),
            low_risk_count=data.get("low_risk_count", 0),
            total_risk_amount=Decimal(str(data.get("total_risk_amount", 0))),
            data=json.loads(json.dumps(data, default=default_serializer))
        )
        self.db.add(report)
        await self.db.flush()

    def generate_pdf_report(self, report_type: str, data: dict) -> bytes:
        from fpdf import FPDF
        import traceback
        
        try:
            pdf = FPDF()
            pdf.add_page()
            pdf.set_font("helvetica", "B", 16)
            pdf.cell(0, 10, f"FinIntel AI - {report_type.capitalize()} Risk Report", new_x="LMARGIN", new_y="NEXT", align='C')
            pdf.set_font("helvetica", "", 10)
            pdf.cell(0, 10, f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}", new_x="LMARGIN", new_y="NEXT", align='R')
            pdf.ln(10)
            
            pdf.set_font("helvetica", "B", 12)
            pdf.cell(0, 10, "Summary Overview", new_x="LMARGIN", new_y="NEXT")
            pdf.set_font("helvetica", "", 10)
            
            # Extract common metrics regardless of daily/weekly field names
            total_risk_amt = data.get("total_risk_amount") or data.get("total_amount_at_risk") or 0
            report_date_str = str(data.get("report_date") or data.get("week_start") or "N/A")
            total_txns = data.get("total_transactions", 0)
            
            # If it's weekly, we sum transactions from daily breakdown if available
            if report_type == "weekly" and not total_txns and data.get("daily_breakdown"):
                total_txns = sum(d.get("total_transactions", 0) for d in data["daily_breakdown"])

            stats = [
                ["Metric", "Value"],
                ["Period", report_date_str],
                ["Total Transactions", str(total_txns)],
                ["High Risk Count", str(data.get("high_risk_count", 0))],
                ["Total Amount at Risk", f"${float(total_risk_amt):,.2f}"]
            ]
            
            if report_type == "weekly":
                stats.append(["WoW Change", f"{data.get('week_over_week_change', 0)}%"])
                stats.append(["Highest Risk Day", str(data.get("highest_risk_day", "N/A"))])

            for row in stats:
                pdf.cell(60, 8, str(row[0]), border=1)
                pdf.cell(60, 8, str(row[1]), border=1, new_x="LMARGIN", new_y="NEXT")
                
            pdf.ln(10)
            
            # AI Summary section
            if data.get("ai_summary"):
                pdf.set_font("helvetica", "B", 12)
                pdf.cell(0, 10, "AI Risk Narrative", new_x="LMARGIN", new_y="NEXT")
                pdf.set_font("helvetica", "", 10)
                pdf.multi_cell(0, 8, data["ai_summary"])
                pdf.ln(10)

            # Risky Users / Repeated Offenders
            entities = data.get("top_risky_users") or data.get("repeated_offenders")
            if entities:
                pdf.set_font("helvetica", "B", 12)
                pdf.cell(0, 10, "Top Risky Entities / Repeated Offenders", new_x="LMARGIN", new_y="NEXT")
                pdf.set_font("helvetica", "", 10)
                pdf.cell(80, 8, "Entity ID", border=1)
                pdf.cell(60, 8, "Risk Indicator", border=1, new_x="LMARGIN", new_y="NEXT")
                
                for item in entities:
                    user_id = item.get("user_id") or "Unknown"
                    # Handle different indicator types
                    if "score" in item:
                        indicator = f"Avg Score: {float(item['score']):.2f}"
                    elif "days_active" in item:
                        indicator = f"Active Days: {item['days_active']}"
                    else:
                        indicator = "N/A"
                        
                    pdf.cell(80, 8, str(user_id), border=1)
                    pdf.cell(60, 8, str(indicator), border=1, new_x="LMARGIN", new_y="NEXT")

            # Finalize and return as bytes
            return bytes(pdf.output())
            
        except Exception as e:
            logger.error(f"PDF Generation failed: {str(e)}")
            logger.error(traceback.format_exc())
            # Fallback to a very basic PDF if possible, or re-raise
            raise ProcessingError(f"Failed to generate PDF: {str(e)}")
