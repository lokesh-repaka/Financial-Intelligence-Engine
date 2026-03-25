import { apiGet } from './api';
import { ValidationResult, ValidationHistoryItem } from '../types/validation';

export const validationService = {
  getLatestReport: async (): Promise<ValidationResult | null> => {
    const response = await apiGet<ValidationResult>('/validation/latest-report');
    if (!response.success || !response.data) {
      return null;
    }
    return response.data;
  },

  getHistory: async (): Promise<ValidationHistoryItem[]> => {
    const response = await apiGet<ValidationHistoryItem[]>('/validation/history');
    if (!response.success || !response.data) {
      return [];
    }
    return response.data;
  }
};

export default validationService;
