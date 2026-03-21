import { apiGet } from './api';
import { InsightsMetrics, SignalContribution, ModelAgreementStats } from '../types/insights';

export async function getInsightsMetrics(): Promise<InsightsMetrics> {
  const response = await apiGet<InsightsMetrics>('/insights/metrics');
  if (!response.success || !response.data) {
    throw new Error(response.error?.message || 'Failed to fetch insights metrics');
  }
  return response.data;
}

export async function getSignalContribution(): Promise<SignalContribution> {
  const response = await apiGet<SignalContribution>('/insights/signal-contribution');
  if (!response.success || !response.data) {
    throw new Error(response.error?.message || 'Failed to fetch signal contribution');
  }
  return response.data;
}

export async function getModelAgreement(): Promise<ModelAgreementStats> {
  const response = await apiGet<ModelAgreementStats>('/insights/model-agreement');
  if (!response.success || !response.data) {
    throw new Error(response.error?.message || 'Failed to fetch model agreement');
  }
  return response.data;
}
