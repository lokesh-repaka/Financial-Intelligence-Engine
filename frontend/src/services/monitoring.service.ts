import { apiGet, apiPost } from './api';
import { DriftReport } from '../types/monitoring';

export const monitoringService = {
  getLatestDrift: async (): Promise<DriftReport | null> => {
    const response = await apiGet<DriftReport>('/monitoring/drift/latest');
    if (!response.success || !response.data) {
      return null;
    }
    return response.data;
  },

  getHistory: async (): Promise<DriftReport[]> => {
    const response = await apiGet<DriftReport[]>('/monitoring/drift/history');
    if (!response.success || !response.data) {
      return [];
    }
    return response.data;
  },

  runDriftCheck: async (): Promise<DriftReport | null> => {
    const response = await apiPost<DriftReport>('/monitoring/drift/run');
    if (!response.success || !response.data) {
      return null;
    }
    return response.data;
  },

  getWorkerStatus: async (): Promise<any> => {
    const response = await apiGet<any>('/monitoring/workers');
    if (!response.success || !response.data) {
      return null;
    }
    return response.data;
  }
};
