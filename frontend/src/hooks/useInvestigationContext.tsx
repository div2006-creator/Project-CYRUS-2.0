import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { fetchHealthStatus } from '@/services/api';
import { caseService } from '@/services/caseService';
import { investigationService } from '@/services/investigationService';
import type { CaseSummary, HealthStatus, OllamaStatus } from '@/types/forensics';

export interface NotificationItem {
  id: string;
  title: string;
  detail: string;
  tone: 'info' | 'success' | 'warning' | 'error';
  timestamp: string;
}

interface InvestigationContextValue {
  cases: CaseSummary[];
  casesLoading: boolean;
  selectedCaseId: string | null;
  selectedCase: CaseSummary | null;
  setSelectedCaseId: (id: string | null) => void;
  globalSearch: string;
  setGlobalSearch: (q: string) => void;
  health: HealthStatus | undefined;
  healthOnline: boolean;
  ollama: OllamaStatus | undefined;
  notifications: NotificationItem[];
  pushNotification: (item: Omit<NotificationItem, 'id' | 'timestamp'>) => void;
  clearNotifications: () => void;
  selectedEvidenceId: string | null;
  setSelectedEvidenceId: (id: string | null) => void;
}

const InvestigationContext = createContext<InvestigationContextValue | undefined>(undefined);
const STORAGE_KEY = 'cyrus2_selected_case_id';

export function InvestigationProvider({ children }: { children: React.ReactNode }) {
  const [selectedCaseId, setSelectedCaseIdState] = useState<string | null>(() => {
    try {
      return window.localStorage.getItem(STORAGE_KEY);
    } catch {
      return null;
    }
  });
  const [selectedEvidenceId, setSelectedEvidenceId] = useState<string | null>(null);
  const [globalSearch, setGlobalSearch] = useState('');
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);

  const { data: cases = [], isLoading: casesLoading } = useQuery({
    queryKey: ['cases'],
    queryFn: ({ signal }) => caseService.list(signal),
    retry: 1,
  });

  const { data: health, isError: healthError } = useQuery({
    queryKey: ['health'],
    queryFn: ({ signal }) => fetchHealthStatus(signal),
    refetchInterval: 15000,
    retry: 1,
  });

  const { data: ollama } = useQuery({
    queryKey: ['ollama-status'],
    queryFn: ({ signal }) => investigationService.getOllamaStatus(signal),
    refetchInterval: 30000,
    retry: 1,
  });

  const setSelectedCaseId = useCallback((id: string | null) => {
    setSelectedCaseIdState(id);
    setSelectedEvidenceId(null);
    try {
      if (id) window.localStorage.setItem(STORAGE_KEY, id);
      else window.localStorage.removeItem(STORAGE_KEY);
    } catch {
      // Ignore storage failures in restricted contexts
    }
  }, []);

  useEffect(() => {
    if (casesLoading) return;
    if (cases.length === 0) {
      if (selectedCaseId !== null) setSelectedCaseId(null);
      return;
    }
    const exists = selectedCaseId && cases.some((c) => c.id === selectedCaseId);
    if (!exists) {
      setSelectedCaseId(cases[0].id);
    }
  }, [cases, casesLoading, selectedCaseId, setSelectedCaseId]);

  const pushNotification = useCallback(
    (item: Omit<NotificationItem, 'id' | 'timestamp'>) => {
      const entry: NotificationItem = {
        ...item,
        id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
        timestamp: new Date().toLocaleTimeString(),
      };
      setNotifications((prev) => [entry, ...prev].slice(0, 20));
    },
    []
  );

  const clearNotifications = useCallback(() => setNotifications([]), []);

  const selectedCase = cases.find((c) => c.id === selectedCaseId) ?? null;
  const healthOnline = Boolean(health && health.status === 'ok' && !healthError);

  return (
    <InvestigationContext.Provider
      value={{
        cases,
        casesLoading,
        selectedCaseId,
        selectedCase,
        setSelectedCaseId,
        globalSearch,
        setGlobalSearch,
        health,
        healthOnline,
        ollama,
        notifications,
        pushNotification,
        clearNotifications,
        selectedEvidenceId,
        setSelectedEvidenceId,
      }}
    >
      {children}
    </InvestigationContext.Provider>
  );
}

export function useInvestigation(): InvestigationContextValue {
  const ctx = useContext(InvestigationContext);
  if (!ctx) {
    throw new Error('useInvestigation must be used inside InvestigationProvider');
  }
  return ctx;
}
