import { Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import { EmptyState, LinkButton, PageHeader } from "./components/ui";
import AuditTrailPage from "./pages/AuditTrailPage";
import FindingDetailPage from "./pages/FindingDetailPage";
import OverviewPage from "./pages/OverviewPage";
import ReviewQueuePage from "./pages/ReviewQueuePage";
import WorkflowDetailPage from "./pages/WorkflowDetailPage";
import WorkflowsPage from "./pages/WorkflowsPage";

function NotFoundPage() {
  return (
    <>
      <PageHeader eyebrow="404" title="Page not found" description="The page you requested does not exist in this demo environment." />
      <div className="rounded-lg border border-line bg-paper">
        <EmptyState
          title="Nothing to show here"
          description="Return to the assurance desk to review workflows, findings and the audit trail."
          action={
            <LinkButton to="/" variant="primary">
              Back to overview
            </LinkButton>
          }
        />
      </div>
    </>
  );
}

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/" element={<OverviewPage />} />
        <Route path="/workflows" element={<WorkflowsPage />} />
        <Route path="/workflows/:workflowId" element={<WorkflowDetailPage />} />
        <Route path="/findings/:findingId" element={<FindingDetailPage />} />
        <Route path="/review" element={<ReviewQueuePage />} />
        <Route path="/audit" element={<AuditTrailPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}
