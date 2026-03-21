export interface RiskTrendPoint {
  date: string;
  high: number;
  medium: number;
  low: number;
}

export interface DashboardOverview {
  total_transactions: number;
  total_analyzed: number;
  high_risk_count: number;
  medium_risk_count: number;
  low_risk_count: number;
  high_risk_amount: number;
  medium_risk_amount: number;
  low_risk_amount: number;
  avg_hybrid_score: number;
  risk_trend: RiskTrendPoint[];
}

export interface TopRiskyItem {
  entity_id: string;
  transaction_count: number;
  avg_score: number;
  total_amount: number;
  high_risk_count: number;
}

export interface HistogramBucket {
  range_start: number;
  range_end: number;
  count: number;
}

export interface RiskDistribution {
  histogram: HistogramBucket[];
  percentiles: Record<string, number>;
}

export interface AnomalyListItem {
  id: string;
  transaction_id: string;
  amount: number;
  date: string;
  user_id: string;
  vendor_id: string;
  hybrid_score: number;
  risk_level: 'Low' | 'Medium' | 'High';
  rule_score: number;
  stat_score: number;
  ml_score: number;
  confidence: number;
  is_flagged: boolean;
}
