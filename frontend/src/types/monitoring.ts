export interface DriftReport {
  report_date: string;
  overall_drift_detected: boolean;
  drifted_features: string[];
  feature_drift_scores: Record<string, number>;
  prediction_drift_score: number;
  report_path?: string;
  recommendation: string;
}
