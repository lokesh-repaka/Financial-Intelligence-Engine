export interface DailyReport {
  report_date: string;
  total_transactions: number;
  high_risk_count: number;
  medium_risk_count: number;
  low_risk_count: number;
  total_risk_amount: number;
  top_risky_users: any[];
  top_risky_vendors: any[];
  ai_summary?: string;
}

export interface WeeklyReport {
  week_start: string;
  week_end: string;
  daily_breakdown: DailyReport[];
  week_over_week_change: number;
  repeated_offenders: any[];
  highest_risk_day: string;
  total_amount_at_risk: number;
  ai_summary?: string;
}
