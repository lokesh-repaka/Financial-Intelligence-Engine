export interface FeedbackCreate {
  feedback_type: 'TRUE_POSITIVE' | 'FALSE_POSITIVE';
  comment?: string;
}

export interface FeedbackResponse {
  id: string;
  anomaly_id: string;
  tenant_id: string;
  feedback_type: string;
  comment?: string;
  is_processed: boolean;
  created_at: string;
}
