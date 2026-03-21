export interface RiskWeights {
  rule: number;
  stat: number;
  isolation_forest: number;
  autoencoder: number;
  lstm: number;
}

export interface RiskLevels {
  high_min: number;
  medium_min: number;
}

export interface TenantConfig {
  materiality_threshold: number;
  risk_weights: RiskWeights;
  risk_levels: RiskLevels;
}
