import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { AppShell } from "@/components/AppShell";
import { AuditPage } from "@/pages/AuditPage";
import { CoveragePage } from "@/pages/CoveragePage";
import { ExportPage } from "@/pages/ExportPage";
import { ReconciliationPage } from "@/pages/ReconciliationPage";
import { RunsPage } from "@/pages/RunsPage";
import { WorkbenchPage } from "@/pages/WorkbenchPage";
import { AppProvider } from "@/state/app-context";
import { server } from "@/test/setup";

function renderRoute(initialEntry: string) {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
    },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <AppProvider>
        <MemoryRouter initialEntries={[initialEntry]}>
          <Routes>
            <Route element={<AppShell />}>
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
            </Route>
          </Routes>
        </MemoryRouter>
      </AppProvider>
    </QueryClientProvider>
  );
}

describe("NHAI DPR Review Screens", () => {
  it("renders Workbench with 14 grouped mock observations, keyboard navigation, and approver guard on critical items", async () => {
    const user = userEvent.setup();
    renderRoute("/runs/RUN-a1b2c3d4/workbench");

    // First observation (critical) loads
    expect(
      await screen.findByText(
        /Major Bridge MJB-02 \(KM 14\+320\) absent from Main DPR Report/i
      )
    ).toBeInTheDocument();

    expect(
      screen.getByText(/AI-generated, pending officer review/i)
    ).toBeInTheDocument();

    // Critical item controls are disabled when Acting as Analyst
    const acceptBtn = screen.getByRole("button", { name: /^Accept\s*A$/i });
    expect(acceptBtn).toBeDisabled();
    expect(
      screen.getByText(/Critical observations can only be decided by an Approver/i)
    ).toBeInTheDocument();

    // SVG bounding box overlay renders highlighted evidence for the selected observation
    await waitFor(() => {
      const highlighted = document.querySelectorAll(
        'rect[data-highlighted="true"]'
      );
      expect(highlighted.length).toBeGreaterThan(0);
    });

    // Switching role to Approver enables the critical decision controls
    const roleSelect = screen.getByLabelText(/Acting as/i);
    await user.selectOptions(roleSelect, "approver");
    expect(
      screen.getByRole("button", { name: /^Accept\s*A$/i })
    ).toBeEnabled();

    // Keyboard J moves to the next observation (OBS-0002 with precedents)
    await user.keyboard("j");
    expect(
      await screen.findByText(/Precedent Memory \(2\)/i)
    ).toBeInTheDocument();

    // Keyboard J moves to OBS-0003 which has verified=false -> "clause to be verified"
    await user.keyboard("j");
    expect(
      await screen.findByText(/clause to be verified/i)
    ).toBeInTheDocument();

    // Keyboard R opens Reject form and validates >= 10 character reason
    await user.keyboard("r");
    const reasonInput = await screen.findByPlaceholderText(
      /Enter technical justification/i
    );
    await user.type(reasonInput, "short");
    await user.click(screen.getByRole("button", { name: /Confirm Reject/i }));
    expect(
      await screen.findByText(/at least 10 characters is required/i)
    ).toBeInTheDocument();
  });

  it("renders Runs, Reconciliation, Coverage, Audit, and Export screens with mock data", async () => {
    const user = userEvent.setup();

    renderRoute("/runs");
    expect(
      await screen.findByText(/Appraisal Runs & Document Intake/i)
    ).toBeInTheDocument();
    expect(
      await screen.findByText(/Vol_I_Main_DPR_Report\.pdf/i)
    ).toBeInTheDocument();

    // Navigate to Reconciliation
    await user.click(screen.getByRole("link", { name: /Reconciliation/i }));
    expect(
      await screen.findByText(/Cross-Document Reconciliation/i)
    ).toBeInTheDocument();
    expect(await screen.findByText(/Box Culverts Total/i)).toBeInTheDocument();

    // Navigate to Coverage
    await user.click(screen.getByRole("link", { name: /Coverage/i }));
    expect(
      await screen.findByText(/Verification Coverage Certificate/i)
    ).toBeInTheDocument();
    expect(
      await screen.findByText(/Rules by Unit Kind Heatmap/i)
    ).toBeInTheDocument();

    // Navigate to Audit and click Verify Chain
    await user.click(screen.getByRole("link", { name: /Audit/i }));
    expect(
      await screen.findByText(/Audit Hash Chain Verified/i)
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Verify Chain/i }));
    await waitFor(() => {
      expect(screen.getByText(/AUD-6/i)).toBeInTheDocument();
    });

    // Navigate to Export
    await user.click(screen.getByRole("link", { name: /Export/i }));
    expect(await screen.findByText(/Annexure Export/i)).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: /Export PDF/i })
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: /Export XLSX/i })
    ).toBeInTheDocument();
  });

  it("renders structured ErrorState when API returns contract Error envelope", async () => {
    server.use(
      http.get("/api/audit", () => {
        return HttpResponse.json(
          {
            error: {
              code: "PIPELINE_FAILED",
              message: "Simulated ledger read failure",
              details: { table: "audit_log" },
            },
          },
          { status: 500 }
        );
      })
    );

    renderRoute("/audit");
    expect(await screen.findByRole("alert")).toHaveTextContent(
      /PIPELINE_FAILED/i
    );
    expect(
      screen.getByText(/Simulated ledger read failure/i)
    ).toBeInTheDocument();
  });
});
