export function cn(...parts: Array<string | false | null | undefined>): string {
  return parts.filter(Boolean).join(" ");
}

export function initials(name?: string): string {
  if (!name) return "?";
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase())
    .join("");
}

export function formatDate(value?: string | null, withTime = false): string {
  if (!value) return "—";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
    ...(withTime ? { hour: "2-digit", minute: "2-digit" } : {}),
  });
}

export function relativeTime(value?: string | null): string {
  if (!value) return "—";
  const then = new Date(value).getTime();
  if (Number.isNaN(then)) return value;
  const diff = Date.now() - then;
  const mins = Math.round(diff / 60000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins}m ago`;
  const hours = Math.round(mins / 60);
  if (hours < 24) return `${hours}h ago`;
  const days = Math.round(hours / 24);
  if (days < 30) return `${days}d ago`;
  return formatDate(value);
}

export function scoreTone(score: number): { text: string; ring: string; bar: string } {
  if (score >= 75) return { text: "text-emerald-400", ring: "#34d399", bar: "bg-emerald-400" };
  if (score >= 60) return { text: "text-brand-300", ring: "#46a6ff", bar: "bg-brand-400" };
  if (score >= 45) return { text: "text-amber-400", ring: "#fbbf24", bar: "bg-amber-400" };
  return { text: "text-rose-400", ring: "#fb7185", bar: "bg-rose-400" };
}

export function statusTone(status: string): string {
  switch (status) {
    case "sent":
      return "bg-emerald-500/15 text-emerald-300 border-emerald-500/30";
    case "approved":
      return "bg-brand-500/15 text-brand-300 border-brand-500/30";
    case "pending_approval":
      return "bg-amber-500/15 text-amber-300 border-amber-500/30";
    case "rejected":
    case "failed":
      return "bg-rose-500/15 text-rose-300 border-rose-500/30";
    case "suppressed":
      return "bg-slate-500/15 text-slate-300 border-slate-500/30";
    case "verified_active":
      return "bg-emerald-500/15 text-emerald-300 border-emerald-500/30";
    case "hiring_announcement":
      return "bg-amber-500/15 text-amber-300 border-amber-500/30";
    default:
      return "bg-slate-500/15 text-slate-300 border-slate-500/30";
  }
}

export function prettyStatus(status: string): string {
  return (status || "")
    .replace(/_/g, " ")
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

export const HIRING_STATUS_LABELS: Record<string, string> = {
  ACTIVE_JOB_FOUND: "Verified opening",
  PUBLIC_HIRING_SIGNAL_FOUND: "Hiring signal",
  HIRING_SIGNAL_FOUND: "Hiring signal",
  NO_PUBLIC_OPENING_FOUND: "No public opening",
  VERIFICATION_INCOMPLETE: "Verification incomplete",
  VERIFICATION_REQUIRED: "Verification incomplete",
};

export function hiringTone(status: string): string {
  switch (status) {
    case "ACTIVE_JOB_FOUND":
      return "border-emerald-500/30 bg-emerald-500/10 text-emerald-300";
    case "PUBLIC_HIRING_SIGNAL_FOUND":
    case "HIRING_SIGNAL_FOUND":
      return "border-amber-500/30 bg-amber-500/10 text-amber-300";
    case "NO_PUBLIC_OPENING_FOUND":
      return "border-slate-500/30 bg-slate-500/10 text-slate-300";
    default:
      return "border-brand-500/30 bg-brand-500/10 text-brand-300";
  }
}

export const QUALITY_LABELS: Record<string, string> = {
  excellent: "Excellent fit",
  strong: "Strong fit",
  moderate: "Moderate fit",
  weak: "Weak fit",
  not_relevant: "Not relevant",
  unrated: "Unrated",
};

export function qualityTone(tier: string): string {
  switch (tier) {
    case "excellent":
      return "border-emerald-500/30 bg-emerald-500/10 text-emerald-300";
    case "strong":
      return "border-brand-500/30 bg-brand-500/10 text-brand-300";
    case "moderate":
      return "border-amber-500/30 bg-amber-500/10 text-amber-300";
    case "weak":
      return "border-slate-500/30 bg-slate-500/10 text-slate-300";
    case "not_relevant":
      return "border-rose-500/30 bg-rose-500/10 text-rose-300";
    default:
      return "border-slate-500/30 bg-slate-500/10 text-slate-300";
  }
}

export const RECOMMENDATION_LABELS: Record<string, string> = {
  recommended: "Recommended",
  caution: "Caution",
  rejected: "Not relevant",
};

export function recommendationTone(status: string): string {
  switch (status) {
    case "recommended":
      return "border-emerald-500/30 bg-emerald-500/10 text-emerald-300";
    case "caution":
      return "border-amber-500/30 bg-amber-500/10 text-amber-300";
    case "rejected":
      return "border-rose-500/30 bg-rose-500/10 text-rose-300";
    default:
      return "border-slate-500/30 bg-slate-500/10 text-slate-300";
  }
}

export const CONTACT_STATUS_LABELS: Record<string, string> = {
  VERIFIED_PUBLIC_EMAIL: "Verified public email",
  UNVERIFIED_EMAIL: "Unverified email",
  CONTACT_FORM_AVAILABLE: "Contact form available",
  PROFESSIONAL_PROFILE_AVAILABLE: "Professional profile available",
  PROFILE_ONLY: "Professional profile available",
  CONTACT_NOT_FOUND: "Contact not found",
};

export function contactTone(status: string): string {
  switch (status) {
    case "VERIFIED_PUBLIC_EMAIL":
      return "border-emerald-500/30 bg-emerald-500/10 text-emerald-300";
    case "UNVERIFIED_EMAIL":
      return "border-amber-500/30 bg-amber-500/10 text-amber-300";
    case "CONTACT_FORM_AVAILABLE":
    case "PROFESSIONAL_PROFILE_AVAILABLE":
    case "PROFILE_ONLY":
      return "border-brand-500/30 bg-brand-500/10 text-brand-300";
    default:
      return "border-slate-500/30 bg-slate-500/10 text-slate-300";
  }
}

export function splitList(value: string): string[] {
  return value
    .split(",")
    .map((v) => v.trim())
    .filter(Boolean);
}
