import { Suspense, lazy } from 'react';
import { Navigate, Route, Routes } from 'react-router-dom';
import { LoadingState } from '@/components/common/StatusStates';
import { DashboardLayout } from '@/layouts/DashboardLayout';

const OverviewPage = lazy(async () => ({
  default: (await import('@/pages/Overview/OverviewPage')).OverviewPage,
}));
const InvestigationsPage = lazy(async () => ({
  default: (await import('@/pages/Investigations/InvestigationsPage')).InvestigationsPage,
}));
const EvidenceVaultPage = lazy(async () => ({
  default: (await import('@/pages/EvidenceVault/EvidenceVaultPage')).EvidenceVaultPage,
}));
const EntityExplorerPage = lazy(async () => ({
  default: (await import('@/pages/EntityExplorer/EntityExplorerPage')).EntityExplorerPage,
}));
const RelationshipGraphPage = lazy(async () => ({
  default: (await import('@/pages/RelationshipGraph/RelationshipGraphPage')).RelationshipGraphPage,
}));
const TimelinePage = lazy(async () => ({
  default: (await import('@/pages/Timeline/TimelinePage')).TimelinePage,
}));
const AnomaliesPage = lazy(async () => ({
  default: (await import('@/pages/Anomalies/AnomaliesPage')).AnomaliesPage,
}));
const AIInvestigationPage = lazy(async () => ({
  default: (await import('@/pages/AIInvestigation/AIInvestigationPage')).AIInvestigationPage,
}));
const ReportsPage = lazy(async () => ({
  default: (await import('@/pages/Reports/ReportsPage')).ReportsPage,
}));
const AuditLogsPage = lazy(async () => ({
  default: (await import('@/pages/AuditLogs/AuditLogsPage')).AuditLogsPage,
}));
const SettingsPage = lazy(async () => ({
  default: (await import('@/pages/Settings/SettingsPage')).SettingsPage,
}));

function RouteFallback() {
  return <LoadingState label="Loading workspace module..." />;
}

export function AppRoutes() {
  return (
    <Routes>
      <Route element={<DashboardLayout />}>
        <Route
          index
          element={
            <Suspense fallback={<RouteFallback />}>
              <OverviewPage />
            </Suspense>
          }
        />
        <Route
          path="investigations"
          element={
            <Suspense fallback={<RouteFallback />}>
              <InvestigationsPage />
            </Suspense>
          }
        />
        <Route
          path="evidence"
          element={
            <Suspense fallback={<RouteFallback />}>
              <EvidenceVaultPage />
            </Suspense>
          }
        />
        <Route
          path="entities"
          element={
            <Suspense fallback={<RouteFallback />}>
              <EntityExplorerPage />
            </Suspense>
          }
        />
        <Route
          path="graph"
          element={
            <Suspense fallback={<RouteFallback />}>
              <RelationshipGraphPage />
            </Suspense>
          }
        />
        <Route
          path="timeline"
          element={
            <Suspense fallback={<RouteFallback />}>
              <TimelinePage />
            </Suspense>
          }
        />
        <Route
          path="anomalies"
          element={
            <Suspense fallback={<RouteFallback />}>
              <AnomaliesPage />
            </Suspense>
          }
        />
        <Route
          path="investigation"
          element={
            <Suspense fallback={<RouteFallback />}>
              <AIInvestigationPage />
            </Suspense>
          }
        />
        <Route
          path="reports"
          element={
            <Suspense fallback={<RouteFallback />}>
              <ReportsPage />
            </Suspense>
          }
        />
        <Route
          path="audit"
          element={
            <Suspense fallback={<RouteFallback />}>
              <AuditLogsPage />
            </Suspense>
          }
        />
        <Route
          path="settings"
          element={
            <Suspense fallback={<RouteFallback />}>
              <SettingsPage />
            </Suspense>
          }
        />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
