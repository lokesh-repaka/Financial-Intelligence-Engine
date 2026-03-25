import api, { apiPost, apiGet } from './api';
import { RegisteredModel, ModelVersion, PromoteModelRequest } from '../types/models';

export const modelService = {
  getModels: async (): Promise<RegisteredModel[]> => {
    const response = await apiGet<RegisteredModel[]>('/models');
    if (!response.success || !response.data) {
      return [];
    }
    return response.data;
  },

  getVersions: async (modelName: string): Promise<ModelVersion[]> => {
    const response = await apiGet<ModelVersion[]>(`/models/${modelName}/versions`);
    if (!response.success || !response.data) {
      return [];
    }
    return response.data;
  },

  promoteVersion: async (modelName: string, data: PromoteModelRequest): Promise<any> => {
    const response = await apiPost<any>(`/models/${modelName}/promote`, data);
    return response.data;
  },

  rollback: async (modelName: string): Promise<any> => {
    const response = await apiPost<any>(`/models/${modelName}/rollback`);
    return response.data;
  },

  triggerRetraining: async (): Promise<{ job_id: string; status: string; message: string }> => {
    const response = await apiPost<{ job_id: string; status: string; message: string }>('/models/train');
    if (!response.success || !response.data) {
      throw new Error(response.error?.message || 'Failed to trigger retraining');
    }
    return response.data;
  },

  getTrainingSummary: async (): Promise<any> => {
    const response = await apiGet<any>('/models/summary');
    if (!response.success || !response.data) {
      throw new Error(response.error?.message || 'Failed to fetch training summary');
    }
    return response.data;
  }
};


export default modelService;
