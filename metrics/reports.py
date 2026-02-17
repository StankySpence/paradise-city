#!/usr/bin/env python3
"""Paradise City Metrics Reports - Automated reporting system.

Generates daily, weekly, and monthly reports for Paradise City operations.
Provides cost analysis, efficiency trends, and building performance summaries.
"""

import json
import statistics
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional

from gus.metrics import MetricsCollector, get_metrics_collector
from metrics.dashboard import MetricsDashboard


@dataclass
class DailyReport:
    """Daily operational report."""

    date: str
    tasks_total: int
    tasks_successful: int
    tasks_failed: int
    success_rate: float
    total_cost: float
    avg_cost_per_task: float
    avg_duration_ms: float
    buildings: Dict[str, dict]
    hourly_breakdown: Dict[str, dict]
    top_buildings: List[dict]
    alerts: List[dict]

    def to_dict(self) -> dict:
        return {
            "date": self.date,
            "tasks_total": self.tasks_total,
            "tasks_successful": self.tasks_successful,
            "tasks_failed": self.tasks_failed,
            "success_rate": round(self.success_rate, 2),
            "total_cost": round(self.total_cost, 4),
            "avg_cost_per_task": round(self.avg_cost_per_task, 4),
            "avg_duration_ms": round(self.avg_duration_ms, 2),
            "buildings": self.buildings,
            "hourly_breakdown": self.hourly_breakdown,
            "top_buildings": self.top_buildings,
            "alerts": self.alerts,
        }


@dataclass
class WeeklyReport:
    """Weekly operational report."""

    period: str
    start_date: str
    end_date: str
    tasks_total: int
    tasks_successful: int
    tasks_failed: int
    success_rate: float
    total_cost: float
    avg_tasks_per_day: float
    avg_cost_per_day: float
    daily_breakdown: List[dict]
    building_trends: Dict[str, dict]
    cost_trend: float
    task_trend: float
    recommendations: List[str]

    def to_dict(self) -> dict:
        return {
            "period": self.period,
            "start_date": self.start_date,
            "end_date": self.end_date,
            "tasks_total": self.tasks_total,
            "tasks_successful": self.tasks_successful,
            "tasks_failed": self.tasks_failed,
            "success_rate": round(self.success_rate, 2),
            "total_cost": round(self.total_cost, 4),
            "avg_tasks_per_day": round(self.avg_tasks_per_day, 1),
            "avg_cost_per_day": round(self.avg_cost_per_day, 4),
            "daily_breakdown": self.daily_breakdown,
            "building_trends": self.building_trends,
            "cost_trend": round(self.cost_trend, 2),
            "task_trend": round(self.task_trend, 2),
            "recommendations": self.recommendations,
        }


@dataclass
class MonthlyReport:
    """Monthly operational report with cost analysis."""

    month: str
    year: int
    days_covered: int
    tasks_total: int
    tasks_successful: int
    tasks_failed: int
    success_rate: float
    total_cost: float
    budget_utilization: float  # Percentage of budget used
    daily_average_cost: float
    most_expensive_day: dict
    most_active_day: dict
    building_performance: List[dict]
    cost_by_model: Dict[str, float]
    cost_by_provider: Dict[str, float]
    efficiency_trend: str  # improving, stable, declining
    week_over_week_comparison: List[dict]
    recommendations: List[str]

    def to_dict(self) -> dict:
        return {
            "month": self.month,
            "year": self.year,
            "days_covered": self.days_covered,
            "tasks_total": self.tasks_total,
            "tasks_successful": self.tasks_successful,
            "tasks_failed": self.tasks_failed,
            "success_rate": round(self.success_rate, 2),
            "total_cost": round(self.total_cost, 4),
            "budget_utilization": round(self.budget_utilization, 2),
            "daily_average_cost": round(self.daily_average_cost, 4),
            "most_expensive_day": self.most_expensive_day,
            "most_active_day": self.most_active_day,
            "building_performance": self.building_performance,
            "cost_by_model": self.cost_by_model,
            "cost_by_provider": self.cost_by_provider,
            "efficiency_trend": self.efficiency_trend,
            "week_over_week_comparison": self.week_over_week_comparison,
            "recommendations": self.recommendations,
        }


class ReportGenerator:
    """Generate comprehensive reports for Paradise City operations."""

    def __init__(self, collector: Optional[MetricsCollector] = None):
        self.collector = collector or get_metrics_collector()
        self.reports_dir = Path.home() / ".paradise-city" / "reports"
        self.reports_dir.mkdir(parents=True, exist_ok=True)

    def generate_daily_report(self, date: Optional[datetime] = None) -> DailyReport:
        """Generate a daily operations report."""
        if date is None:
            date = datetime.now()

        # Get raw data from collector
        report_data = self.collector.generate_daily_report(date)

        # Get alerts for this day
        dashboard = MetricsDashboard(self.collector)
        alerts = dashboard.anomaly_detector.get_alerts()
        day_alerts = [
            a for a in alerts if a.get("datetime", "").startswith(date.strftime("%Y-%m-%d"))
        ]

        # Get top performing buildings
        buildings = report_data.get("buildings", {})
        top_buildings = sorted(
            [
                {
                    "name": name,
                    "tasks": data.get("tasks", 0),
                    "success_rate": data.get("success", 0) / max(data.get("tasks", 1), 1) * 100,
                    "cost": data.get("cost", 0),
                }
                for name, data in buildings.items()
            ],
            key=lambda x: x["tasks"],
            reverse=True,
        )[:5]

        # Calculate average duration
        hourly = report_data.get("hourly_breakdown", {})
        avg_duration = 0
        if hourly:
            durations = [
                h.get("avg_duration_ms", 0)
                for h in hourly.values()
                if h.get("avg_duration_ms", 0) > 0
            ]
            if durations:
                avg_duration = statistics.mean(durations)

        return DailyReport(
            date=report_data["date"],
            tasks_total=report_data["tasks_total"],
            tasks_successful=report_data["tasks_successful"],
            tasks_failed=report_data["tasks_failed"],
            success_rate=report_data["success_rate"],
            total_cost=report_data["total_cost"],
            avg_cost_per_task=report_data["avg_cost_per_task"],
            avg_duration_ms=avg_duration,
            buildings=buildings,
            hourly_breakdown=hourly,
            top_buildings=top_buildings,
            alerts=day_alerts[:10],  # Top 10 alerts
        )

    def generate_weekly_report(self, end_date: Optional[datetime] = None) -> WeeklyReport:
        """Generate a weekly operations report."""
        if end_date is None:
            end_date = datetime.now()

        start_date = end_date - timedelta(days=6)

        # Generate daily reports for the week
        daily_reports = []
        current = start_date
        while current <= end_date:
            daily_reports.append(self.generate_daily_report(current))
            current += timedelta(days=1)

        # Aggregate metrics
        total_tasks = sum(r.tasks_total for r in daily_reports)
        total_successful = sum(r.tasks_successful for r in daily_reports)
        total_failed = sum(r.tasks_failed for r in daily_reports)
        total_cost = sum(r.total_cost for r in daily_reports)

        # Calculate trends
        if len(daily_reports) >= 2:
            first_day_tasks = daily_reports[0].tasks_total
            last_day_tasks = daily_reports[-1].tasks_total
            task_trend = ((last_day_tasks - first_day_tasks) / max(first_day_tasks, 1)) * 100

            first_day_cost = daily_reports[0].total_cost
            last_day_cost = daily_reports[-1].total_cost
            cost_trend = ((last_day_cost - first_day_cost) / max(first_day_cost, 0.0001)) * 100
        else:
            task_trend = cost_trend = 0

        # Building trends
        building_stats = {}
        for report in daily_reports:
            for name, data in report.buildings.items():
                if name not in building_stats:
                    building_stats[name] = {
                        "tasks": 0,
                        "cost": 0,
                        "success": 0,
                    }
                building_stats[name]["tasks"] += data.get("tasks", 0)
                building_stats[name]["cost"] += data.get("cost", 0)
                building_stats[name]["success"] += data.get("success", 0)

        # Daily breakdown
        daily_breakdown = [
            {
                "date": r.date,
                "tasks": r.tasks_total,
                "success_rate": r.success_rate,
                "cost": r.total_cost,
            }
            for r in daily_reports
        ]

        # Generate recommendations
        recommendations = self._generate_weekly_recommendations(
            daily_reports, building_stats, task_trend, cost_trend
        )

        return WeeklyReport(
            period=f"{start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}",
            start_date=start_date.strftime("%Y-%m-%d"),
            end_date=end_date.strftime("%Y-%m-%d"),
            tasks_total=total_tasks,
            tasks_successful=total_successful,
            tasks_failed=total_failed,
            success_rate=(total_successful / max(total_tasks, 1)) * 100,
            total_cost=total_cost,
            avg_tasks_per_day=total_tasks / 7,
            avg_cost_per_day=total_cost / 7,
            daily_breakdown=daily_breakdown,
            building_trends=building_stats,
            cost_trend=cost_trend,
            task_trend=task_trend,
            recommendations=recommendations,
        )

    def generate_monthly_report(
        self, year: Optional[int] = None, month: Optional[int] = None
    ) -> MonthlyReport:
        """Generate a monthly operations report with cost analysis."""
        if year is None:
            year = datetime.now().year
        if month is None:
            month = datetime.now().month

        # Get all days in month
        if month == 12:
            next_month = datetime(year + 1, 1, 1)
        else:
            next_month = datetime(year, month + 1, 1)

        start_date = datetime(year, month, 1)
        end_date = next_month - timedelta(days=1)

        # Generate daily reports
        daily_reports = []
        current = start_date
        while current <= end_date:
            report = self.generate_daily_report(current)
            if report.tasks_total > 0:  # Only include days with activity
                daily_reports.append(report)
            current += timedelta(days=1)

        if not daily_reports:
            return self._empty_monthly_report(year, month)

        # Aggregate
        total_tasks = sum(r.tasks_total for r in daily_reports)
        total_successful = sum(r.tasks_successful for r in daily_reports)
        total_failed = sum(r.tasks_failed for r in daily_reports)
        total_cost = sum(r.total_cost for r in daily_reports)

        # Find extremes
        most_expensive = max(daily_reports, key=lambda r: r.total_cost)
        most_active = max(daily_reports, key=lambda r: r.tasks_total)

        # Building performance
        building_perf = self._calculate_building_performance(daily_reports)

        # Cost breakdown
        cost_summary = self.collector.get_cost_summary()

        # Week over week comparison
        weekly_comparison = self._week_over_week_comparison(daily_reports)

        # Efficiency trend
        if len(daily_reports) >= 7:
            first_week = daily_reports[:7]
            last_week = daily_reports[-7:]
            first_rate = sum(r.success_rate for r in first_week) / len(first_week)
            last_rate = sum(r.success_rate for r in last_week) / len(last_week)

            if last_rate > first_rate + 5:
                efficiency_trend = "improving"
            elif last_rate < first_rate - 5:
                efficiency_trend = "declining"
            else:
                efficiency_trend = "stable"
        else:
            efficiency_trend = "insufficient_data"

        # Budget utilization (assuming $100/month budget for now)
        monthly_budget = 100.0
        budget_utilization = (total_cost / monthly_budget) * 100

        # Recommendations
        recommendations = self._generate_monthly_recommendations(
            daily_reports, building_perf, total_cost, budget_utilization
        )

        month_names = [
            "",
            "January",
            "February",
            "March",
            "April",
            "May",
            "June",
            "July",
            "August",
            "September",
            "October",
            "November",
            "December",
        ]

        return MonthlyReport(
            month=month_names[month],
            year=year,
            days_covered=len(daily_reports),
            tasks_total=total_tasks,
            tasks_successful=total_successful,
            tasks_failed=total_failed,
            success_rate=(total_successful / max(total_tasks, 1)) * 100,
            total_cost=total_cost,
            budget_utilization=budget_utilization,
            daily_average_cost=total_cost / len(daily_reports),
            most_expensive_day={
                "date": most_expensive.date,
                "cost": most_expensive.total_cost,
            },
            most_active_day={
                "date": most_active.date,
                "tasks": most_active.tasks_total,
            },
            building_performance=building_perf,
            cost_by_model=cost_summary.get("by_model", {}),
            cost_by_provider=cost_summary.get("by_provider", {}),
            efficiency_trend=efficiency_trend,
            week_over_week_comparison=weekly_comparison,
            recommendations=recommendations,
        )

    def _empty_monthly_report(self, year: int, month: int) -> MonthlyReport:
        """Create an empty monthly report when no data exists."""
        month_names = [
            "",
            "January",
            "February",
            "March",
            "April",
            "May",
            "June",
            "July",
            "August",
            "September",
            "October",
            "November",
            "December",
        ]

        return MonthlyReport(
            month=month_names[month],
            year=year,
            days_covered=0,
            tasks_total=0,
            tasks_successful=0,
            tasks_failed=0,
            success_rate=100.0,
            total_cost=0.0,
            budget_utilization=0.0,
            daily_average_cost=0.0,
            most_expensive_day={"date": "N/A", "cost": 0},
            most_active_day={"date": "N/A", "tasks": 0},
            building_performance=[],
            cost_by_model={},
            cost_by_provider={},
            efficiency_trend="no_data",
            week_over_week_comparison=[],
            recommendations=[
                "No activity recorded this month. Consider increasing building utilization."
            ],
        )

    def _calculate_building_performance(self, daily_reports: List[DailyReport]) -> List[dict]:
        """Calculate building performance metrics from daily reports."""
        building_totals = {}

        for report in daily_reports:
            for name, data in report.buildings.items():
                if name not in building_totals:
                    building_totals[name] = {
                        "tasks": 0,
                        "success": 0,
                        "cost": 0,
                        "days_active": 0,
                    }
                building_totals[name]["tasks"] += data.get("tasks", 0)
                building_totals[name]["success"] += data.get("success", 0)
                building_totals[name]["cost"] += data.get("cost", 0)
                if data.get("tasks", 0) > 0:
                    building_totals[name]["days_active"] += 1

        performance = []
        for name, totals in building_totals.items():
            performance.append(
                {
                    "building": name,
                    "tasks": totals["tasks"],
                    "success_rate": (totals["success"] / max(totals["tasks"], 1)) * 100,
                    "total_cost": totals["cost"],
                    "avg_cost_per_task": totals["cost"] / max(totals["tasks"], 1),
                    "days_active": totals["days_active"],
                    "utilization": (totals["days_active"] / len(daily_reports)) * 100,
                }
            )

        return sorted(performance, key=lambda x: x["tasks"], reverse=True)

    def _week_over_week_comparison(self, daily_reports: List[DailyReport]) -> List[dict]:
        """Generate week-over-week comparison data."""
        # Group by week
        weeks = []
        current_week = []

        for report in daily_reports:
            current_week.append(report)
            if len(current_week) == 7:
                weeks.append(current_week)
                current_week = []

        if current_week:
            weeks.append(current_week)

        comparison = []
        for i, week in enumerate(weeks):
            comparison.append(
                {
                    "week": i + 1,
                    "tasks": sum(r.tasks_total for r in week),
                    "cost": sum(r.total_cost for r in week),
                    "success_rate": sum(r.success_rate for r in week) / len(week),
                }
            )

        return comparison

    def _generate_weekly_recommendations(
        self,
        daily_reports: List[DailyReport],
        building_stats: Dict,
        task_trend: float,
        cost_trend: float,
    ) -> List[str]:
        """Generate recommendations based on weekly data."""
        recommendations = []

        # Cost recommendations
        if cost_trend > 50:
            recommendations.append(
                "⚠️ Cost trend is increasing significantly. Review API usage patterns."
            )
        elif cost_trend < -20:
            recommendations.append(
                "✅ Cost optimization is working well. Continue current practices."
            )

        # Task volume recommendations
        if task_trend < -30:
            recommendations.append(
                "📉 Task volume declining. Check for system issues or reduced demand."
            )
        elif task_trend > 50:
            recommendations.append(
                "📈 Task volume increasing significantly. Monitor system capacity."
            )

        # Building-specific recommendations
        for name, stats in building_stats.items():
            success_rate = (stats["success"] / max(stats["tasks"], 1)) * 100
            if success_rate < 80:
                recommendations.append(
                    f"🔧 {name} has low success rate ({success_rate:.1f}%). Investigate errors."
                )
            if stats["cost"] > 10:
                recommendations.append(
                    f"💰 {name} is consuming high API costs (${stats['cost']:.2f}). Consider optimization."
                )

        if not recommendations:
            recommendations.append("✅ All systems operating within normal parameters.")

        return recommendations

    def _generate_monthly_recommendations(
        self,
        daily_reports: List[DailyReport],
        building_perf: List[dict],
        total_cost: float,
        budget_utilization: float,
    ) -> List[str]:
        """Generate recommendations based on monthly data."""
        recommendations = []

        # Budget recommendations
        if budget_utilization > 100:
            recommendations.append(
                f"🚨 Monthly budget exceeded! Used ${total_cost:.2f} (100%+ of budget)"
            )
        elif budget_utilization > 80:
            recommendations.append(
                f"⚠️ Approaching budget limit. Used ${total_cost:.2f} ({budget_utilization:.1f}% of budget)"
            )
        elif budget_utilization < 20:
            recommendations.append(
                f"💡 Low budget utilization ({budget_utilization:.1f}%). Consider increasing automation."
            )

        # Building recommendations
        underutilized = [p for p in building_perf if p["utilization"] < 20]
        if underutilized:
            recommendations.append(
                f"📊 {len(underutilized)} buildings are underutilized (<20% daily activity)"
            )

        # Cost efficiency
        expensive = [p for p in building_perf if p.get("avg_cost_per_task", 0) > 0.5]
        if expensive:
            building_names = ", ".join([p["building"] for p in expensive[:3]])
            recommendations.append(
                f"💸 High cost per task in: {building_names}. Review API model choices."
            )

        # Success rate
        low_success = [p for p in building_perf if p["success_rate"] < 90]
        if low_success:
            building_names = ", ".join([p["building"] for p in low_success[:3]])
            recommendations.append(
                f"🔧 Low success rates in: {building_names}. Investigate error patterns."
            )

        if not recommendations:
            recommendations.append(
                "✅ Excellent monthly performance! All metrics within target ranges."
            )

        return recommendations

    def save_report(self, report: DailyReport, filename: Optional[str] = None):
        """Save a report to disk."""
        if filename is None:
            filename = f"daily-report-{report.date}.json"

        file_path = self.reports_dir / filename
        with open(file_path, "w") as f:
            json.dump(report.to_dict(), f, indent=2)

        return file_path

    def generate_and_save_all(self, date: Optional[datetime] = None) -> Dict[str, Path]:
        """Generate and save all report types for a given date."""
        if date is None:
            date = datetime.now()

        saved = {}

        # Daily report
        daily = self.generate_daily_report(date)
        saved["daily"] = self.save_report(daily)

        # Weekly report (ending on this date)
        weekly = self.generate_weekly_report(date)
        filename = f"weekly-report-{weekly.start_date}-to-{weekly.end_date}.json"
        saved["weekly"] = self.save_report(weekly, filename)

        # Monthly report
        monthly = self.generate_monthly_report(date.year, date.month)
        filename = f"monthly-report-{date.year}-{date.month:02d}.json"
        saved["monthly"] = self.save_report(monthly, filename)

        return saved

    def print_daily_summary(self, date: Optional[datetime] = None):
        """Print a formatted daily summary to console."""
        report = self.generate_daily_report(date)

        print("\n" + "=" * 60)
        print(f"📊 PARADISE CITY DAILY REPORT - {report.date}")
        print("=" * 60)
        print(
            f"Tasks:     {report.tasks_total:>8} ({report.tasks_successful} success, {report.tasks_failed} failed)"
        )
        print(f"Success:   {report.success_rate:>7.1f}%")
        print(f"Cost:      ${report.total_cost:>7.4f} (avg ${report.avg_cost_per_task:.4f}/task)")
        print(f"Duration:  {report.avg_duration_ms:>7.0f}ms avg")
        print("-" * 60)
        print("Top Buildings:")
        for b in report.top_buildings[:5]:
            print(f"  {b['name']:<20} {b['tasks']:>4} tasks  ${b['cost']:.4f}")
        print("=" * 60)

        if report.alerts:
            print(f"\n⚠️  {len(report.alerts)} Active Alerts")
            for alert in report.alerts[:3]:
                print(f"   [{alert.get('severity', 'info').upper()}] {alert.get('message', '')}")


def generate_report_summary():
    """CLI entry point for generating reports."""
    import argparse

    parser = argparse.ArgumentParser(description="Generate Paradise City reports")
    parser.add_argument(
        "--type",
        choices=["daily", "weekly", "monthly", "all"],
        default="daily",
        help="Report type to generate",
    )
    parser.add_argument("--date", help="Date for report (YYYY-MM-DD)")
    parser.add_argument("--output", help="Output directory")
    parser.add_argument("--print", action="store_true", help="Print to console")

    args = parser.parse_args()

    generator = ReportGenerator()

    if args.date:
        date = datetime.strptime(args.date, "%Y-%m-%d")
    else:
        date = datetime.now()

    if args.print:
        generator.print_daily_summary(date)
    elif args.type == "daily":
        report = generator.generate_daily_report(date)
        print(json.dumps(report.to_dict(), indent=2))
    elif args.type == "weekly":
        report = generator.generate_weekly_report(date)
        print(json.dumps(report.to_dict(), indent=2))
    elif args.type == "monthly":
        report = generator.generate_monthly_report(date.year, date.month)
        print(json.dumps(report.to_dict(), indent=2))
    elif args.type == "all":
        saved = generator.generate_and_save_all(date)
        print("Reports saved:")
        for report_type, path in saved.items():
            print(f"  {report_type}: {path}")


if __name__ == "__main__":
    generate_report_summary()
