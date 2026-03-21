import { apiPostForm } from './api';
import { UploadResponse } from '../types/upload';

export async function uploadCsv(file: File): Promise<UploadResponse> {
  const formData = new FormData();
  formData.append('file', file);
  
  const response = await apiPostForm<UploadResponse>('/upload/csv', formData);
  if (!response.success || !response.data) {
    throw new Error(response.error?.message || 'Upload failed');
  }
  
  return response.data;
}
