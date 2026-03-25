import { apiGet, apiPost } from './api';
import { AnomalyListItem } from '../types/dashboard';
import { PaginatedResponse } from '../types/api';
import { FeedbackCreate, FeedbackResponse } from '../types/feedback';

export async function listAnomalies(params: {
  page?: number;
  limit?: number;
  risk_level?: string;
  sort_by?: string;
  order?: string;
}): Promise<PaginatedResponse<AnomalyListItem>> {
  const response = await apiGet<PaginatedResponse<AnomalyListItem>>('/anomalies', params);
  if (!response.success || !response.data) {
    throw new Error(response.error?.message || 'Failed to fetch anomalies');
  }
  return response.data;
}

export async function getAnomalyDetail(id: string): Promise<any> {
  const response = await apiGet<any>(`/anomalies/${id}`);
  if (!response.success || !response.data) {
    throw new Error(response.error?.message || 'Failed to fetch anomaly details');
  }
  return response.data;
}

export async function submitAnomalyFeedback(anomalyId: string, feedback: FeedbackCreate): Promise<FeedbackResponse> {
  const response = await apiPost<FeedbackResponse>(`/anomalies/${anomalyId}/feedback`, feedback);
  if (!response.success || !response.data) {
    throw new Error(response.error?.message || 'Failed to submit feedback');
  }
  return response.data;
}

export function getExportCsvUrl(riskLevel?: string): string {
  const baseUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
  const params = new URLSearchParams();
  if (riskLevel) params.append('risk_level', riskLevel);
  
  if (typeof window !== 'undefined') {
    const token = localStorage.getItem('auth_token');
    if (token) params.append('token_query', token);
  }
  
  return `${baseUrl}/api/v1/anomalies/export/csv?${params.toString()}`;
}
