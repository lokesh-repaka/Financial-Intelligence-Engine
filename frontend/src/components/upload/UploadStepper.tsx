import React from 'react';
import { Check, Upload, Table, ShieldCheck, FileCheck } from 'lucide-react';

interface Step {
  id: number;
  name: string;
  icon: any;
}

const steps: Step[] = [
  { id: 1, name: 'Upload', icon: Upload },
  { id: 2, name: 'Analyzing', icon: Activity }, // Activity instead of Table for AI mapping
  { id: 3, name: 'Review & Fix', icon: Table },
  { id: 4, name: 'Completed', icon: FileCheck },
];

import { Activity } from 'lucide-react';

export const UploadStepper = ({ currentStep }: { currentStep: number }) => {
  return (
    <nav aria-label="Progress" className="mb-12">
      <ol role="list" className="flex items-center justify-center space-x-8 md:space-x-16">
        {steps.map((step) => {
          const isComplete = currentStep > step.id;
          const isActive = currentStep === step.id;
          
          return (
            <li key={step.name} className="relative flex flex-col items-center">
              <div
                className={`flex h-10 w-10 items-center justify-center rounded-full border-2 transition-all duration-300 ${
                  isComplete
                    ? 'bg-emerald-600 border-emerald-600'
                    : isActive
                    ? 'bg-indigo-600 border-indigo-600'
                    : 'bg-white dark:bg-gray-900 border-gray-200 dark:border-gray-800'
                }`}
              >
                {isComplete ? (
                  <Check className="h-6 w-6 text-white" />
                ) : (
                  <step.icon className={`h-5 w-5 ${isActive ? 'text-white' : 'text-gray-400'}`} />
                )}
              </div>
              <span
                className={`mt-2 text-xs font-bold uppercase tracking-wider ${
                  isActive ? 'text-indigo-600 dark:text-indigo-400' : 'text-gray-500'
                }`}
              >
                {step.name}
              </span>
            </li>
          );
        })}
      </ol>
    </nav>
  );
};
