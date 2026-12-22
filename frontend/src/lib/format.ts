const dateTimeFormatter = new Intl.DateTimeFormat("en-GB", {
  day: "2-digit",
  month: "short",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
  hour12: false,
  timeZone: "UTC",
});

const shortTimeFormatter = new Intl.DateTimeFormat("en-GB", {
  hour: "2-digit",
  minute: "2-digit",
  second: "2-digit",
  hour12: false,
  timeZone: "UTC",
});

const dateFormatter = new Intl.DateTimeFormat("en-GB", {
  day: "2-digit",
  month: "short",
  year: "numeric",
  timeZone: "UTC",
});

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return `${dateTimeFormatter.format(date)} UTC`;
}

export function formatShortTime(value: string | null | undefined): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return shortTimeFormatter.format(date);
}

export function formatDate(value: string | null | undefined): string {
  if (!value) return "—";
  if (/^\d{4}-\d{2}-\d{2}$/.test(value)) {
    const date = new Date(`${value}T00:00:00Z`);
    return dateFormatter.format(date);
  }
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return dateFormatter.format(date);
}

export function formatMoney(value: number | null | undefined, currency = "USD"): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency,
    maximumFractionDigits: 0,
  }).format(value);
}

export function formatPercent(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined) return "—";
  return `${(value * 100).toFixed(digits)}%`;
}

export function formatAge(hours: number): string {
  if (hours < 1) return `${Math.max(1, Math.round(hours * 60))} min`;
  if (hours < 48) return `${Math.round(hours)} hr`;
  return `${Math.round(hours / 24)} d`;
}

export function humanizeKey(key: string): string {
  return key
    .replace(/_/g, " ")
    .replace(/\b\w/g, (letter) => letter.toUpperCase())
    .replace("Policy validation", "Policy validation");
}

export function humanizeAction(action: string): string {
  const map: Record<string, string> = {
    workflow_created: "Workflow created",
    event_accepted: "Event accepted",
    evaluation_completed: "Evaluation completed",
    finding_created: "Finding created",
    finding_acknowledged: "Finding acknowledged",
    finding_escalated: "Finding escalated",
    finding_resolved: "Finding resolved",
    finding_dismissed: "Finding dismissed",
    finding_reopened: "Finding reopened",
    finding_note_added: "Review note added",
  };
  return map[action] ?? humanizeKey(action);
}

export function actionLabel(action: string): string {
  const map: Record<string, string> = {
    acknowledge: "Acknowledge",
    escalate: "Escalate",
    resolve: "Resolve finding",
    dismiss: "Dismiss",
    reopen: "Reopen finding",
    add_note: "Add note only",
    approval_requested: "Approval requested",
    approval_granted: "Approval granted",
    approval_denied: "Approval denied",
  };
  return map[action] ?? humanizeKey(action);
}

export function executionStatusLabel(status: string): string {
  const map: Record<string, string> = {
    started: "Started",
    succeeded: "Succeeded",
    failed: "Failed",
    skipped: "Skipped",
    blocked: "Blocked",
    denied: "Denied",
  };
  return map[status] ?? status;
}

export function formatFactValue(value: unknown): string {
  if (value === null || value === undefined) return "—";
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (typeof value === "number") return Number.isInteger(value) ? value.toLocaleString("en-US") : String(value);
  if (typeof value === "string") return value;
  if (Array.isArray(value)) {
    if (value.length === 0) return "None";
    return value.map((item) => (typeof item === "object" ? JSON.stringify(item) : String(item))).join(", ");
  }
  return JSON.stringify(value);
}

export function downloadJson(filename: string, data: unknown): void {
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}
