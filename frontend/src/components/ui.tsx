import { AlertCircle, ArrowRight, Inbox, LoaderCircle, RefreshCw } from "lucide-react";
import type { ButtonHTMLAttributes, ReactNode } from "react";
import { Link } from "react-router-dom";
import { formatFactValue, humanizeKey } from "../lib/format";
import type { AssuranceStatus, FindingStatus, ProcessStatus, Severity, Verdict } from "../types";

export type Tone = "neutral" | "dark" | "info" | "success" | "warning" | "danger" | "critical";

const toneClasses: Record<Tone, string> = {
  neutral: "border-line bg-mist text-ink-700",
  dark: "border-ink bg-ink text-white",
  info: "border-accent-line bg-accent-soft text-accent",
  success: "border-success-line bg-success-soft text-success",
  warning: "border-warning-line bg-warning-soft text-warning",
  danger: "border-danger-line bg-danger-soft text-danger",
  critical: "border-critical-line bg-critical-soft text-critical",
};

const dotClasses: Record<Tone, string> = {
  neutral: "bg-ink-400",
  dark: "bg-white",
  info: "bg-accent",
  success: "bg-success",
  warning: "bg-warning",
  danger: "bg-danger",
  critical: "bg-critical",
};

export function Badge({
  tone = "neutral",
  dot = false,
  children,
  className = "",
  title,
}: {
  tone?: Tone;
  dot?: boolean;
  children: ReactNode;
  className?: string;
  title?: string;
}) {
  return (
    <span
      title={title}
      className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-md border px-2 py-0.5 text-[11px] font-medium leading-5 ${toneClasses[tone]} ${className}`}
    >
      {dot ? <span className={`h-1.5 w-1.5 shrink-0 rounded-full ${dotClasses[tone]}`} aria-hidden="true" /> : null}
      {children}
    </span>
  );
}

export function assuranceTone(status: AssuranceStatus): Tone {
  switch (status) {
    case "verified":
      return "success";
    case "action_required":
      return "danger";
    case "closed_with_exceptions":
      return "warning";
    default:
      return "neutral";
  }
}

export function AssuranceBadge({
  status,
  label,
  className = "",
}: {
  status: AssuranceStatus;
  label: string;
  className?: string;
}) {
  return (
    <Badge tone={assuranceTone(status)} dot className={className}>
      {label}
    </Badge>
  );
}

export function ProcessBadge({ status, label }: { status: ProcessStatus; label: string }) {
  return (
    <Badge tone={status === "completed" ? "neutral" : "warning"} dot>
      {label}
    </Badge>
  );
}

export function severityTone(severity: Severity): Tone {
  switch (severity) {
    case "critical":
      return "critical";
    case "high":
      return "danger";
    case "medium":
      return "warning";
    case "low":
      return "info";
    default:
      return "neutral";
  }
}

export function SeverityBadge({ severity, label }: { severity: Severity; label?: string }) {
  return (
    <Badge tone={severityTone(severity)} dot>
      {label ?? severity}
    </Badge>
  );
}

export function FindingStatusBadge({ status, label }: { status: FindingStatus; label: string }) {
  const tone: Tone =
    status === "resolved"
      ? "success"
      : status === "dismissed"
        ? "neutral"
        : status === "acknowledged"
          ? "info"
          : status === "escalated"
            ? "warning"
            : status === "reopened"
              ? "warning"
              : "danger";
  return (
    <Badge tone={tone} dot>
      {label}
    </Badge>
  );
}

export function VerdictBadge({ verdict, label }: { verdict: Verdict; label: string }) {
  const tone: Tone =
    verdict === "pass"
      ? "success"
      : verdict === "fail"
        ? "danger"
        : verdict === "unable_to_evaluate"
          ? "warning"
          : "neutral";
  return (
    <Badge tone={tone} dot>
      {label}
    </Badge>
  );
}

export function EvaluatorBadge({ type }: { type: string }) {
  const semantic = type === "semantic";
  return (
    <Badge tone={semantic ? "info" : "neutral"} className="font-mono text-[10px] tracking-tight">
      {semantic ? "SEMANTIC" : "RULE"}
    </Badge>
  );
}

type ButtonVariant = "primary" | "secondary" | "ghost" | "danger";
type ButtonSize = "sm" | "md" | "lg";

const variantClasses: Record<ButtonVariant, string> = {
  primary: "border border-ink bg-ink text-white hover:bg-ink-700",
  secondary: "border border-ink-200 bg-paper text-ink hover:bg-mist",
  ghost: "border border-transparent bg-transparent text-ink-600 hover:bg-mist hover:text-ink",
  danger: "border border-danger-line bg-paper text-danger hover:bg-danger-soft",
};

const sizeClasses: Record<ButtonSize, string> = {
  sm: "h-8 gap-1.5 px-3 text-xs",
  md: "h-9 gap-2 px-3.5 text-[13px]",
  lg: "h-10 gap-2 px-4 text-sm",
};

export function Button({
  variant = "secondary",
  size = "md",
  loading = false,
  className = "",
  children,
  disabled,
  type = "button",
  ...rest
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: ButtonVariant;
  size?: ButtonSize;
  loading?: boolean;
}) {
  return (
    <button
      type={type}
      disabled={disabled || loading}
      className={`inline-flex items-center justify-center whitespace-nowrap rounded-md font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${variantClasses[variant]} ${sizeClasses[size]} ${className}`}
      {...rest}
    >
      {loading ? <LoaderCircle className="h-3.5 w-3.5 animate-spin" aria-hidden="true" /> : null}
      {children}
    </button>
  );
}

export function LinkButton({
  to,
  children,
  variant = "secondary",
  size = "md",
  className = "",
}: {
  to: string;
  children: ReactNode;
  variant?: ButtonVariant;
  size?: ButtonSize;
  className?: string;
}) {
  return (
    <Link
      to={to}
      className={`inline-flex items-center justify-center whitespace-nowrap rounded-md font-medium transition-colors ${variantClasses[variant]} ${sizeClasses[size]} ${className}`}
    >
      {children}
    </Link>
  );
}

export function Card({
  children,
  className = "",
  as: Tag = "section",
}: {
  children: ReactNode;
  className?: string;
  as?: "section" | "div" | "article";
}) {
  return <Tag className={`rounded-lg border border-line bg-paper shadow-card ${className}`}>{children}</Tag>;
}

export function PageHeader({
  eyebrow,
  title,
  description,
  actions,
}: {
  eyebrow?: string;
  title: string;
  description?: ReactNode;
  actions?: ReactNode;
}) {
  return (
    <header className="mb-6 flex flex-col gap-4 border-b border-line pb-6 sm:flex-row sm:items-end sm:justify-between">
      <div className="min-w-0">
        {eyebrow ? <p className="label-caps mb-2">{eyebrow}</p> : null}
        <h1 className="text-[28px] font-semibold leading-tight tracking-[-0.02em] text-ink sm:text-[32px]">
          {title}
        </h1>
        {description ? <div className="mt-2 max-w-3xl text-sm leading-6 text-ink-500">{description}</div> : null}
      </div>
      {actions ? <div className="flex shrink-0 flex-wrap items-center gap-2">{actions}</div> : null}
    </header>
  );
}

export function SectionHeading({
  title,
  description,
  actions,
  className = "",
}: {
  title: string;
  description?: ReactNode;
  actions?: ReactNode;
  className?: string;
}) {
  return (
    <div className={`flex flex-wrap items-start justify-between gap-3 ${className}`}>
      <div className="min-w-0">
        <h2 className="text-[15px] font-semibold tracking-[-0.01em] text-ink">{title}</h2>
        {description ? <p className="mt-1 max-w-2xl text-[13px] leading-5 text-ink-500">{description}</p> : null}
      </div>
      {actions ? <div className="flex flex-wrap items-center gap-2">{actions}</div> : null}
    </div>
  );
}

const alertToneClasses: Record<Tone, string> = {
  neutral: "border-line bg-mist text-ink-700",
  dark: "border-ink bg-ink text-white",
  info: "border-accent-line bg-accent-soft text-ink-700",
  success: "border-success-line bg-success-soft text-ink-700",
  warning: "border-warning-line bg-warning-soft text-ink-700",
  danger: "border-danger-line bg-danger-soft text-ink-700",
  critical: "border-critical-line bg-critical-soft text-ink-700",
};

const alertTitleClasses: Record<Tone, string> = {
  neutral: "text-ink",
  dark: "text-white",
  info: "text-accent",
  success: "text-success",
  warning: "text-warning",
  danger: "text-danger",
  critical: "text-critical",
};

export function Alert({
  tone = "neutral",
  title,
  children,
  action,
  className = "",
}: {
  tone?: Tone;
  title?: ReactNode;
  children?: ReactNode;
  action?: ReactNode;
  className?: string;
}) {
  return (
    <div className={`rounded-lg border px-4 py-3 text-[13px] leading-5 ${alertToneClasses[tone]} ${className}`} role={tone === "danger" ? "alert" : undefined}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          {title ? <div className={`font-semibold ${alertTitleClasses[tone]}`}>{title}</div> : null}
          {children ? <div className={title ? "mt-1 text-ink-600" : "text-ink-600"}>{children}</div> : null}
        </div>
        {action ? <div className="shrink-0">{action}</div> : null}
      </div>
    </div>
  );
}

export function Spinner({ className = "h-4 w-4" }: { className?: string }) {
  return <LoaderCircle className={`animate-spin ${className}`} aria-hidden="true" />;
}

export function PageLoading({ label = "Loading" }: { label?: string }) {
  return (
    <div className="space-y-5" role="status" aria-live="polite">
      <div className="space-y-3 border-b border-line pb-6">
        <div className="h-3 w-24 animate-pulse rounded bg-line" />
        <div className="h-8 w-72 max-w-full animate-pulse rounded bg-line" />
        <div className="h-4 w-[32rem] max-w-full animate-pulse rounded bg-line-soft" />
      </div>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {[0, 1, 2, 3].map((item) => (
          <div key={item} className="h-28 animate-pulse rounded-lg border border-line bg-mist" />
        ))}
      </div>
      <div className="h-64 animate-pulse rounded-lg border border-line bg-mist" />
      <span className="sr-only">{label}</span>
    </div>
  );
}

export function ErrorState({
  message,
  onRetry,
  title = "This view could not be loaded",
}: {
  message: string;
  onRetry?: () => void;
  title?: string;
}) {
  return (
    <div className="rounded-lg border border-danger-line bg-danger-soft px-5 py-6" role="alert">
      <div className="flex items-start gap-3">
        <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-danger" aria-hidden="true" />
        <div className="min-w-0 flex-1">
          <h2 className="text-sm font-semibold text-danger">{title}</h2>
          <p className="mt-1 text-[13px] leading-5 text-ink-600">{message}</p>
          {onRetry ? (
            <Button variant="secondary" size="sm" className="mt-4" onClick={onRetry}>
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              Try again
            </Button>
          ) : null}
        </div>
      </div>
    </div>
  );
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center px-6 py-12 text-center">
      <span className="mb-3 inline-flex h-9 w-9 items-center justify-center rounded-full border border-line bg-mist text-ink-400">
        <Inbox className="h-4 w-4" aria-hidden="true" />
      </span>
      <p className="text-sm font-semibold text-ink">{title}</p>
      {description ? <p className="mt-1 max-w-md text-[13px] leading-5 text-ink-500">{description}</p> : null}
      {action ? <div className="mt-4">{action}</div> : null}
    </div>
  );
}

export function Facts({
  data,
  exclude = [],
  emptyLabel = "No additional data recorded.",
}: {
  data: Record<string, unknown> | null | undefined;
  exclude?: string[];
  emptyLabel?: string;
}) {
  const entries = Object.entries(data ?? {}).filter(([key]) => !exclude.includes(key));
  if (entries.length === 0) return <p className="text-[13px] text-ink-500">{emptyLabel}</p>;
  return (
    <dl className="divide-y divide-line-soft">
      {entries.map(([key, value]) => {
        const text = formatFactValue(value);
        return (
          <div key={key} className="grid gap-1 py-2.5 first:pt-0 last:pb-0 sm:grid-cols-[180px_minmax(0,1fr)] sm:gap-4">
            <dt className="text-xs font-medium text-ink-500">{humanizeKey(key)}</dt>
            <dd className="break-words text-[13px] leading-5 text-ink-800">{text || "—"}</dd>
          </div>
        );
      })}
    </dl>
  );
}

export function InlineLink({ to, children, className = "" }: { to: string; children: ReactNode; className?: string }) {
  return (
    <Link
      to={to}
      className={`inline-flex items-center gap-1 font-medium text-accent underline decoration-accent/30 underline-offset-4 transition-colors hover:decoration-accent ${className}`}
    >
      {children}
    </Link>
  );
}

export function ArrowLink({ to, children, className = "" }: { to: string; children: ReactNode; className?: string }) {
  return (
    <Link
      to={to}
      className={`group inline-flex items-center gap-1.5 text-[13px] font-medium text-accent hover:text-ink ${className}`}
    >
      {children}
      <ArrowRight className="h-3.5 w-3.5 transition-transform group-hover:translate-x-0.5" aria-hidden="true" />
    </Link>
  );
}
