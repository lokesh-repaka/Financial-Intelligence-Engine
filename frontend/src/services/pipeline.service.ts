import { apiGet, apiPost } from './api';

export async function triggerPipeline(): Promise<{ job_id: string; status: string }> {
  const response = await apiPost<{ job_id: string; status: string }>('/pipeline/run');
  if (!response.success || !response.data) {
    throw new Error(response.error?.message || 'Failed to trigger pipeline');
  }
  return response.data;
}

export async function getJobStatus(jobId: string): Promise<{ 
  status: string; 
  progress: number; 
  message?: string;
  error?: string;
  result?: any;
  models?: any;
}> {
  const response = await apiGet<any>(`/pipeline/status/${jobId}`);
  if (!response.success || !response.data) {
    throw new Error(response.error?.message || 'Failed to fetch job status');
  }
  return response.data;
}

export async function getModelReadiness(): Promise<{
  isolation_forest: string;
  autoencoder: string;
  lstm: string;
}> {
  const response = await apiGet<any>('/pipeline/model-readiness');
  if (!response.success || !response.data) {
    throw new Error(response.error?.message || 'Failed to fetch model readiness');
  }
  return response.data;
}
