import { apiGet } from './api';
import { DashboardOverview, TopRiskyItem, RiskDistribution } from '../types/dashboard';

export async function getDashboardOverview(dateFrom?: string, dateTo?: string): Promise<DashboardOverview> {
  const params = { date_from: dateFrom, date_to: dateTo };
  const response = await apiGet<DashboardOverview>('/dashboard/overview', params);
  if (!response.success || !response.data) {
    throw new Error(response.error?.message || 'Failed to fetch overview');
  }
  return response.data;
}

export async function getTopRisky(by: 'user_id' | 'vendor_id' = 'user_id'): Promise<TopRiskyItem[]> {
  const response = await apiGet<TopRiskyItem[]>('/dashboard/top-risky', { by });
  if (!response.success || !response.data) {
    throw new Error(response.error?.message || 'Failed to fetch top risky entities');
  }
  return response.data;
}

export async function getRiskDistribution(): Promise<RiskDistribution> {
  const response = await apiGet<RiskDistribution>('/dashboard/risk-distribution');
  if (!response.success || !response.data) {
    throw new Error(response.error?.message || 'Failed to fetch risk distribution');
  }
  return response.data;
}
