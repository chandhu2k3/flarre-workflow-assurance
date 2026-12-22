import { RefreshCw, ShieldCheck } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import AuditTable from "../components/AuditTable";
import { Alert, Badge, Button, Card, ErrorState, PageHeader, PageLoading, SectionHeading } from "../components/ui";
import { api } from "../lib/api";
import type { AuditResponse } from "../types";

export default function AuditTrailPage() {
  const [searchParams] = useSearchParams();
  const workflowId = searchParams.get("workflow_id") ?? undefined;
  const [audit, setAudit] = useState<AuditResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [verifying, setVerifying] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setAudit(await api.getAudit({ workflow_id: workflowId, limit: 500 }));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to load the audit trail.");
    } finally {
      setLoading(false);
    }
  }, [workflowId]);

  useEffect(() => {
    void load();
  }, [load]);

  async function verify() {
    setVerifying(true);
    setError(null);
    try {
      const integrity = await api.verifyAudit();
      setAudit((current) => (current ? { ...current, integrity } : current));
      if (!audit) await load();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "The audit chain could not be verified.");
    } finally {
      setVerifying(false);
    }
  }

  if (loading && !audit) return <PageLoading label="Loading audit trail" />;
  if (error && !audit) return <ErrorState message={error} onRetry={() => void load()} />;
  if (!audit) return null;

  const filteredWorkflowRef = workflowId ? audit.records[0]?.workflow_ref ?? workflowId : null;
  const integrity = audit.integrity;

  return (
    <>
      <PageHeader
        eyebrow="Governance"
        title="Audit trail"
        description="An append-only, hash-chained record of workflow creation, event ingestion, evaluations, findings and human review actions. Records are shown newest first."
        actions={
          <>
            <Button variant="ghost" size="sm" onClick={() => void load()} loading={loading}>
              {!loading ? <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" /> : null}
              Refresh
            </Button>
            <Button variant="secondary" size="sm" onClick={() => void verify()} loading={verifying}>
              {!verifying ? <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" /> : null}
              Verify integrity
            </Button>
          </>
        }
      />

      {error ? (
        <Alert tone="danger" title="Could not refresh the audit trail" className="mb-5">
          {error}
        </Alert>
      ) : null}

      <Alert
        tone={integrity.valid ? "success" : "danger"}
        title={integrity.valid ? "Hash chain intact" : "Audit chain verification failed"}
        className="mb-5"
        action={
          <Badge tone={integrity.valid ? "success" : "danger"} dot>
            {integrity.valid ? "Verified" : "Tamper detected"}
          </Badge>
        }
      >
        {integrity.valid ? (
          <>
            {integrity.records_checked} {integrity.records_checked === 1 ? "record" : "records"} verified by recomputing
            each SHA-256 hash from the genesis record. Every record commits to the previous record&apos;s hash.
            {workflowId ? " Verification covers the full tenant chain; the table is filtered to one workflow." : ""}
          </>
        ) : (
          <>
            {integrity.message} {integrity.broken_at_record_id ? `First broken record: #${integrity.broken_at_record_id}.` : ""}{" "}
            Treat records from that point as untrusted and investigate before relying on them.
          </>
        )}
      </Alert>

      <Card>
        <div className="flex flex-col gap-3 border-b border-line px-5 py-4 sm:flex-row sm:items-start sm:justify-between">
          <SectionHeading
            title={workflowId ? "Audit records for workflow" : "Tenant audit records"}
            description="Click any row to inspect its captured details, record hash and previous hash."
            actions={
              workflowId ? (
                <Badge tone="info" className="font-mono text-[10.5px]">
                  {filteredWorkflowRef}
                </Badge>
              ) : undefined
            }
          />
          {workflowId ? (
            <Link to="/audit" className="shrink-0 text-xs font-medium text-accent hover:text-ink hover:underline">
              Clear workflow filter
            </Link>
          ) : null}
        </div>
        <AuditTable records={audit.records} />
        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line bg-mist/50 px-5 py-3 text-[11.5px] leading-5 text-ink-500">
          <span>
            Showing {audit.records.length} of {audit.total} records{workflowId ? " for this workflow" : ""}. Database
            triggers block updates and deletes on audit records.
          </span>
          {integrity.last_hash ? (
            <span className="font-mono text-[10.5px] text-ink-500" title={integrity.last_hash}>
              Head hash {integrity.last_hash.slice(0, 16)}…
            </span>
          ) : null}
        </div>
      </Card>
    </>
  );
}
