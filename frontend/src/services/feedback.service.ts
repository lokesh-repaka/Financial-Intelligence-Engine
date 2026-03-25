import api from './api';

export type FeedbackType = 'true_positive' | 'false_positive' | 'escalated';

export interface FeedbackCreate {
  anomaly_id: string;
  feedback_type: FeedbackType;
  comment?: string;
}

export const feedbackService = {
  async submitFeedback(payload: FeedbackCreate) {
    const response = await api.post('/feedback', payload);
    return response.data;
  }
};
