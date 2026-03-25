import { apiPost, apiPostForm } from './api';
import { 
  PreprocessingReport, 
  ConfirmUploadRequest, 
  ConfirmUploadResponse 
} from '../types/upload';

export const uploadService = {
  uploadCsv: async (file: File): Promise<PreprocessingReport> => {
    const formData = new FormData();
    formData.append('file', file);
    
    const response = await apiPostForm<PreprocessingReport>('/upload/csv', formData);
    if (!response.success || !response.data) {
      throw new Error(response.error?.message || 'Upload failed');
    }
    return response.data;
  },

  confirmUpload: async (sessionId: string, request: ConfirmUploadRequest): Promise<ConfirmUploadResponse> => {
    const response = await apiPost<ConfirmUploadResponse>(`/upload/confirm/${sessionId}`, request);
    if (!response.success || !response.data) {
      throw new Error(response.error?.message || 'Confirmation failed');
    }
    return response.data;
  }
};
