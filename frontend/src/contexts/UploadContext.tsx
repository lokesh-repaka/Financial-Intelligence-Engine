"use client";

import React, { createContext, useContext, useState, ReactNode } from 'react';
import { uploadService } from '../services/upload.service';
import { 
  PreprocessingReport, 
  ConfirmUploadResponse, 
  RowEdit 
} from '../types/upload';
import { toast } from 'react-hot-toast';

export type UploadStep = 1 | 2 | 3 | 4;

interface UploadContextType {
  step: UploadStep;
  file: File | null;
  report: PreprocessingReport | null;
  rowEdits: RowEdit[];
  includeFlagged: boolean;
  saveResult: ConfirmUploadResponse | null;
  isProcessing: boolean;
  selectFile: (file: File) => void;
  handleEdit: (rowIndex: number, field: string, newValue: any) => void;
  setIncludeFlagged: (include: boolean) => void;
  confirmAndSave: () => Promise<void>;
  reset: () => void;
  setStep: (step: UploadStep) => void;
}

const UploadContext = createContext<UploadContextType | undefined>(undefined);

export function UploadProvider({ children }: { children: ReactNode }) {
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

    const updatedPreview = [...report.preview_rows];
    updatedPreview[rowIndex] = { ...updatedPreview[rowIndex], [field]: newValue };
    setReport({ ...report, preview_rows: updatedPreview });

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
        excluded_row_indices: []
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

  return (
    <UploadContext.Provider value={{
      step, file, report, rowEdits, includeFlagged, saveResult, isProcessing,
      selectFile, handleEdit, setIncludeFlagged, confirmAndSave, reset, setStep
    }}>
      {children}
    </UploadContext.Provider>
  );
}

export function useUpload() {
  const context = useContext(UploadContext);
  if (context === undefined) {
    throw new Error('useUpload must be used within an UploadProvider');
  }
  return context;
}
