export interface InsightsMetrics {
  total_processed: number;
  total_anomalies: number;
  anomaly_rate_pct: number;
  avg_hybrid_score: number;
  high_confidence_count: number;
  avg_confidence: number;
  low_confidence_count: number;
  false_positive_risk_pct: number;
}

export interface SignalContribution {
  rule_avg_score: number;
  stat_avg_score: number;
  ml_avg_score: number;
  rule_pct: number;
  stat_pct: number;
  ml_pct: number;
  rule_anomaly_rate: number;
  stat_anomaly_rate: number;
  ml_anomaly_rate: number;
  model_overlap: Record<string, number>;
  top_drivers: Array<{ name: string; count: number }>;
}

export interface ModelAgreementStats {
  all_three_agree: number;
  two_agree: number;
  one_agrees: number;
}
