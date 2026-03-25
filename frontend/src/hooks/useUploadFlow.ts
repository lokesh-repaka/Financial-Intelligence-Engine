import { useState } from 'react';
import { uploadService } from '../services/upload.service';
import { 
  PreprocessingReport, 
  ConfirmUploadResponse, 
  RowEdit 
} from '../types/upload';
import { toast } from 'react-hot-toast';

export type UploadStep = 1 | 2 | 3 | 4; // 1: Upload, 2: Analyzing, 3: Review, 4: Done

export const useUploadFlow = () => {
  const [step, setStep] = useState<UploadStep>(1);
  const [file, setFile] = useState<File | null>(null);
  const [report, setReport] = useState<PreprocessingReport | null>(null);
  const [rowEdits, setRowEdits] = useState<RowEdit[]>([]);
  const [includeFlagged, setIncludeFlagged] = useState(false);
  const [saveResult, setSaveResult] = useState<ConfirmUploadResponse | null>(null);
  const [isProcessing, setIsProcessing] = useState(false);

  const selectFile = (selectedFile: File) => {
    setFile(selectedFile);
    startUpload(selectedFile);
  };

  const startUpload = async (fileToUpload: File) => {
    setStep(2);
    setIsProcessing(true);
    try {
      const data = await uploadService.uploadCsv(fileToUpload);
      setReport(data);
      setStep(3);
    } catch (error: any) {
      toast.error(error.message || 'Upload failed');
      setStep(1);
    } finally {
      setIsProcessing(false);
    }
  };

  const handleEdit = (rowIndex: number, field: string, newValue: any) => {
    if (!report) return;

    // Update local preview immediately for UI responsiveness
    const updatedPreview = [...report.preview_rows];
    updatedPreview[rowIndex] = { ...updatedPreview[rowIndex], [field]: newValue };
    setReport({ ...report, preview_rows: updatedPreview });

    // Track edit for backend
    setRowEdits(prev => {
      const existing = prev.findIndex(e => e.row_index === rowIndex && e.field === field);
      if (existing >= 0) {
        const next = [...prev];
        next[existing] = { ...next[existing], new_value: newValue };
        return next;
      }
      return [...prev, { row_index: rowIndex, field, new_value: newValue }];
    });
  };

  const confirmAndSave = async () => {
    if (!report || !report.session_id) return;

    setIsProcessing(true);
    try {
      const result = await uploadService.confirmUpload(report.session_id, {
        row_edits: rowEdits,
        include_flagged: includeFlagged,
        excluded_row_indices: [] // TODO: Allow manual row exclusions
      });
      setSaveResult(result);
      setStep(4);
      toast.success(`Successfully saved ${result.row_count} transactions`);
    } catch (error: any) {
      toast.error(error.message || 'Failed to save transactions');
    } finally {
      setIsProcessing(false);
    }
  };

  const reset = () => {
    setStep(1);
    setFile(null);
    setReport(null);
    setRowEdits([]);
    setIncludeFlagged(false);
    setSaveResult(null);
  };

  return {
    step,
    file,
    report,
    includeFlagged,
    saveResult,
    isProcessing,
    selectFile,
    handleEdit,
    setIncludeFlagged,
    confirmAndSave,
    reset
  };
};
