"use client";

import { UploadProvider } from "@/contexts/UploadContext";

export default function UploadLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <UploadProvider>
      {children}
    </UploadProvider>
  );
}
