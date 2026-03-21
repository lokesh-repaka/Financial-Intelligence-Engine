import { apiGet, apiPut } from './api';
import { TenantConfig } from '../types/config';

export async function getThresholds(): Promise<TenantConfig> {
  const response = await apiGet<TenantConfig>('/config/thresholds');
  if (!response.success || !response.data) {
    throw new Error(response.error?.message || 'Failed to fetch thresholds');
  }
  return response.data;
}

export async function updateThresholds(config: Partial<TenantConfig>): Promise<TenantConfig> {
  const response = await apiPut<TenantConfig>('/config/thresholds', config);
  if (!response.success || !response.data) {
    throw new Error(response.error?.message || 'Failed to update thresholds');
  }
  return response.data;
}
