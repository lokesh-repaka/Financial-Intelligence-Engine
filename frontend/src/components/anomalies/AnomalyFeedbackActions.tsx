'use client';

import React, { useState } from 'react';
import { ThumbsUp, ThumbsDown, MessageSquare, CheckCircle2, Loader2 } from 'lucide-react';
import { submitAnomalyFeedback } from '@/services/anomaly.service';
import { toast } from 'react-hot-toast';

interface AnomalyFeedbackActionsProps {
  anomalyId: string;
}

export const AnomalyFeedbackActions: React.FC<AnomalyFeedbackActionsProps> = ({ anomalyId }) => {
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [submitted, setSubmitted] = useState(false);
  const [feedbackType, setFeedbackType] = useState<'TRUE_POSITIVE' | 'FALSE_POSITIVE' | null>(null);
  const [comment, setComment] = useState('');
  const [showComment, setShowComment] = useState(false);

  const handleSubmit = async (type: 'TRUE_POSITIVE' | 'FALSE_POSITIVE') => {
    setFeedbackType(type);
    if (type === 'FALSE_POSITIVE' && !showComment) {
      setShowComment(true);
      return;
    }

    setIsSubmitting(true);
    try {
      await submitAnomalyFeedback(anomalyId, {
        feedback_type: type,
        comment: comment || undefined
      });
      setSubmitted(true);
      toast.success('Feedback submitted. This helps the AI improve.');
    } catch (error) {
      toast.error('Failed to submit feedback');
      console.error(error);
    } finally {
      setIsSubmitting(false);
    }
  };

  if (submitted) {
    return (
      <div className="bg-emerald-50 dark:bg-emerald-900/20 border border-emerald-100 dark:border-emerald-800 rounded-2xl p-6 flex items-center gap-4 animate-in fade-in zoom-in-95 duration-300">
        <div className="w-10 h-10 bg-emerald-100 dark:bg-emerald-800 rounded-full flex items-center justify-center text-emerald-600">
          <CheckCircle2 size={20} />
        </div>
        <div>
          <p className="text-sm font-bold text-emerald-900 dark:text-emerald-400">Feedback Received</p>
          <p className="text-xs text-emerald-700 dark:text-emerald-500 font-medium">Your input has been queued for the next model retraining cycle.</p>
        </div>
      </div>
    );
  }

  return (
    <div className="bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-800 rounded-2xl p-6 shadow-sm space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h3 className="text-sm font-bold text-gray-900 dark:text-white flex items-center gap-2">
            <MessageSquare size={16} className="text-indigo-500" />
            Audit Feedback
          </h3>
          <p className="text-xs text-gray-500 font-medium mt-0.5">Was this transaction correctly flagged as an anomaly?</p>
        </div>
      </div>

      <div className="flex gap-3">
        <button
          onClick={() => handleSubmit('TRUE_POSITIVE')}
          disabled={isSubmitting}
          className="flex-1 flex items-center justify-center gap-2 py-3 px-4 rounded-xl border border-emerald-100 dark:border-emerald-900 bg-emerald-50/50 dark:bg-emerald-900/10 text-emerald-700 dark:text-emerald-400 font-bold text-sm hover:bg-emerald-50 transition-all disabled:opacity-50"
        >
          {isSubmitting && feedbackType === 'TRUE_POSITIVE' ? <Loader2 size={18} className="animate-spin" /> : <ThumbsUp size={18} />}
          Correctly Flagged
        </button>
        <button
          onClick={() => handleSubmit('FALSE_POSITIVE')}
          disabled={isSubmitting}
          className="flex-1 flex items-center justify-center gap-2 py-3 px-4 rounded-xl border border-red-100 dark:border-red-900 bg-red-50/50 dark:bg-red-900/10 text-red-700 dark:text-red-400 font-bold text-sm hover:bg-red-50 transition-all disabled:opacity-50"
        >
          {isSubmitting && feedbackType === 'FALSE_POSITIVE' ? <Loader2 size={18} className="animate-spin" /> : <ThumbsDown size={18} />}
          False Positive
        </button>
      </div>

      {showComment && (
        <div className="space-y-3 pt-2 animate-in slide-in-from-top-2 duration-300">
          <textarea
            value={comment}
            onChange={(e) => setComment(e.target.value)}
            placeholder="Why is this a false positive? (e.g. Expected monthly maintenance fee)"
            className="w-full px-4 py-3 bg-gray-50 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-xl text-sm outline-none focus:ring-2 focus:ring-indigo-500 transition-all min-h-[100px]"
          />
          <button
            onClick={() => handleSubmit('FALSE_POSITIVE')}
            disabled={isSubmitting}
            className="w-full py-3 bg-gray-900 dark:bg-white text-white dark:text-gray-900 rounded-xl text-sm font-bold hover:opacity-90 transition-all"
          >
            {isSubmitting ? 'Submitting...' : 'Submit Feedback'}
          </button>
        </div>
      )}
    </div>
  );
};
