import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "@/components/AppShell";
import { AuditPage } from "@/pages/AuditPage";
import { CoveragePage } from "@/pages/CoveragePage";
import { ExportPage } from "@/pages/ExportPage";
import { ReconciliationPage } from "@/pages/ReconciliationPage";
import { RunsPage } from "@/pages/RunsPage";
import { WorkbenchPage } from "@/pages/WorkbenchPage";
import { AppProvider } from "@/state/app-context";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: false,
      refetchOnWindowFocus: false,
    },
  },
});

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AppProvider>
        <BrowserRouter>
          <Routes>
            <Route element={<AppShell />}>
              <Route path="/" element={<Navigate to="/workbench" replace />} />
              <Route path="/runs" element={<RunsPage />} />
              <Route path="/workbench" element={<WorkbenchPage />} />
              <Route path="/runs/:runId/workbench" element={<WorkbenchPage />} />
              <Route path="/reconciliation" element={<ReconciliationPage />} />
              <Route
                path="/runs/:runId/reconciliation"
                element={<ReconciliationPage />}
              />
              <Route path="/coverage" element={<CoveragePage />} />
              <Route path="/runs/:runId/coverage" element={<CoveragePage />} />
              <Route path="/audit" element={<AuditPage />} />
              <Route path="/export" element={<ExportPage />} />
              <Route path="/runs/:runId/export" element={<ExportPage />} />
              <Route path="*" element={<Navigate to="/runs" replace />} />
            </Route>
          </Routes>
        </BrowserRouter>
      </AppProvider>
    </QueryClientProvider>
  );
}

export default App;
