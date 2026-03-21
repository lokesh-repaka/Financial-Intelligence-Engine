import { apiGet } from './api';
import { DailyReport, WeeklyReport } from '../types/reports';

export async function getDailyReport(date: string): Promise<DailyReport> {
  const response = await apiGet<DailyReport>('/reports/daily', { report_date: date });
  if (!response.success || !response.data) {
    throw new Error(response.error?.message || 'Failed to fetch daily report');
  }
  return response.data;
}

export async function getWeeklyReport(weekStart: string): Promise<WeeklyReport> {
  const response = await apiGet<WeeklyReport>('/reports/weekly', { week_start: weekStart });
  if (!response.success || !response.data) {
    throw new Error(response.error?.message || 'Failed to fetch weekly report');
  }
  return response.data;
}

export function getExportPdfUrl(type: 'daily' | 'weekly', date: string): string {
  const baseUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
  const params = new URLSearchParams();
  params.append('type', type);
  params.append('date', date);
  
  if (typeof window !== 'undefined') {
    const token = localStorage.getItem('auth_token');
    if (token) params.append('token_query', token);
  }
  
  return `${baseUrl}/api/v1/reports/export/pdf?${params.toString()}`;
}
