import { FormEvent, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { BadgeCheck, Mail, MailX, Search, ShieldQuestion, UserPlus, Users } from "lucide-react";
import { useApi } from "../hooks/useApi";
import { errorMessage, get, post } from "../lib/api";
import { useToast } from "../context/ToastContext";
import { cn, contactTone, CONTACT_STATUS_LABELS, prettyStatus } from "../lib/format";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorState,
  Field,
  Modal,
  PageHeader,
  SkeletonCards,
} from "../components/ui";

const VERIFICATION_TONE: Record<string, string> = {
  VERIFIED: "border-emerald-500/40 bg-emerald-500/10 text-emerald-300",
  PARTIALLY_VERIFIED: "border-amber-500/40 bg-amber-500/10 text-amber-300",
  UNVERIFIED: "border-slate-600/60 bg-ink-800 text-slate-400",
};

export default function FoundersPage() {
  const toast = useToast();
  const navigate = useNavigate();
  const [q, setQ] = useState("");
  const [hasEmail, setHasEmail] = useState(false);
  const [verifiedOnly, setVerifiedOnly] = useState(false);
  const [matchedOnly, setMatchedOnly] = useState(false);
  const [confirming, setConfirming] = useState<any | null>(null);
  const [suppressing, setSuppressing] = useState<any | null>(null);
  const [busy, setBusy] = useState("");

  const { data, loading, error, reload } = useApi<any>(
    () =>
      get("/founders", {
        q: q || undefined,
        has_email: hasEmail || undefined,
        verified_only: verifiedOnly || undefined,
        matched_only: matchedOnly || undefined,
        page_size: 60,
      }),
    [q, hasEmail, verifiedOnly, matchedOnly],
  );

  const draft = async (founder: any) => {
    setBusy(`email-${founder.id}`);
    try {
      const res = await post<any>("/emails/generate", {
        startup_id: founder.startup_id,
        founder_id: founder.id,
        mode: "founder_outreach",
      });
      if (res.draft) navigate(`/email-studio/${res.draft.id}`);
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy("");
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title="Founder Contacts"
        description="Only publicly listed or personally verified addresses are stored. We never guess or pattern-build emails."
      />

      <Card className="p-4">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-end">
          <div className="flex-1">
            <Field label="Search">
              <div className="relative">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
                <input
                  className="input pl-9"
                  value={q}
                  onChange={(e) => setQ(e.target.value)}
                  placeholder="Name, role or company"
                />
              </div>
            </Field>
          </div>
          <label className="flex items-center gap-2 pb-2 text-sm text-slate-300">
            <input
              type="checkbox"
              checked={hasEmail}
              onChange={(e) => setHasEmail(e.target.checked)}
              className="h-4 w-4 rounded border-ink-600 bg-ink-900"
            />
            Has verified email
          </label>
          <label className="flex items-center gap-2 pb-2 text-sm text-slate-300">
            <input
              type="checkbox"
              checked={verifiedOnly}
              onChange={(e) => setVerifiedOnly(e.target.checked)}
              className="h-4 w-4 rounded border-ink-600 bg-ink-900"
            />
            Verified only
          </label>
          <label className="flex items-center gap-2 pb-2 text-sm text-slate-300">
            <input
              type="checkbox"
              checked={matchedOnly}
              onChange={(e) => setMatchedOnly(e.target.checked)}
              className="h-4 w-4 rounded border-ink-600 bg-ink-900"
            />
            Matched startups only
          </label>
        </div>
      </Card>

      {loading && !data ? (
        <SkeletonCards count={6} />
      ) : error && !data ? (
        <ErrorState message={error} onRetry={reload} />
      ) : !data?.items?.length ? (
        <EmptyState
          icon={Users}
          title="No founders discovered yet"
          description="Run research from a startup detail page to scan public team pages, or add a founder's verified email yourself."
        />
      ) : (
        <>
          <p className="text-xs text-slate-500">{data.total} contacts</p>
          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
            {data.items.map((f: any) => (
              <Card key={f.id} className="flex flex-col gap-3">
                <div className="flex items-start gap-3">
                  <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-brand-500 to-violet-600 text-xs font-bold text-white">
                    {f.name?.slice(0, 2).toUpperCase()}
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-1.5">
                      <p className="truncate text-sm font-semibold text-slate-100">{f.name}</p>
                      <span
                        className={cn(
                          "shrink-0 rounded-full border px-1.5 py-0.5 text-[9px] uppercase tracking-wide",
                          VERIFICATION_TONE[f.verification_status] || VERIFICATION_TONE.UNVERIFIED,
                        )}
                        title={`Identity evidence: ${f.evidence_url || "none recorded"}`}
                      >
                        {(f.verification_status || "UNVERIFIED").replace("_", " ")}
                      </span>
                    </div>
                    <p className="truncate text-xs text-slate-500">{f.designation}</p>
                    {f.startup && (
                      <Link to={`/startups/${f.startup_id}`} className="truncate text-[11px] text-brand-300 hover:text-brand-200">
                        {f.startup.name}
                      </Link>
                    )}
                    <p className="truncate text-[10px] text-slate-600">
                      source: {f.discovery_source || f.startup?.discovery_source || "unknown"}
                    </p>
                    <div className="mt-1 flex flex-wrap gap-x-1.5 gap-y-0.5 text-[9px] text-slate-500">
                      <span>identity: {f.identity_verification_status || f.verification_status || "UNVERIFIED"}</span>
                      <span>· designation: {f.designation_verification_status || "UNVERIFIED"}</span>
                      <span>· profile: {f.profile_verification_status || "NOT_FOUND"}</span>
                      <span>· email: {f.email_verification_status || "unavailable"}</span>
                      {f.extraction_method && <span>· via {f.extraction_method}</span>}
                    </div>
                  </div>
                  {f.email_available ? (
                    <BadgeCheck className="h-4 w-4 text-emerald-400" />
                  ) : (
                    <ShieldQuestion className="h-4 w-4 text-slate-500" />
                  )}
                </div>

                <div className="rounded-xl border border-ink-700/60 px-3 py-2">
                  <div className="mb-1.5 flex flex-wrap items-center gap-1.5">
                    <span className={cn("rounded-full border px-2 py-0.5 text-[10px]", contactTone(f.contact_status))}>
                      {CONTACT_STATUS_LABELS[f.contact_status] || f.contact_status}
                    </span>
                  </div>
                  {f.email_available ? (
                    <>
                      <p className="truncate text-xs text-slate-200">{f.public_email}</p>
                      <p className="mt-0.5 text-[10px] text-slate-500">
                        {prettyStatus(f.email_verification_status)} · {f.email_source || "public source"}
                      </p>
                    </>
                  ) : (
                    <p className="text-[11px] text-slate-500">
                      {f.unverified_email
                        ? `Publicly seen but association unverified: ${f.unverified_email}`
                        : "No verified public email. Use a legitimate fallback channel below."}
                    </p>
                  )}
                  {f.evidence_excerpt && (
                    <p className="mt-1 line-clamp-2 text-[10px] italic leading-relaxed text-slate-500">
                      “{f.evidence_excerpt.slice(0, 140)}…”
                    </p>
                  )}
                  <div className="mt-1.5 flex flex-wrap gap-2 text-[10px]">
                    {(f.contact_form_url || f.contact_page_url) && (
                      <a
                        href={f.contact_form_url || f.contact_page_url}
                        target="_blank"
                        rel="noreferrer"
                        className="text-brand-300 hover:text-brand-200"
                      >
                        Open contact page
                      </a>
                    )}
                    {f.public_profile_url && (
                      <a
                        href={f.public_profile_url}
                        target="_blank"
                        rel="noreferrer"
                        className="text-brand-300 hover:text-brand-200"
                      >
                        Professional profile
                      </a>
                    )}
                    {(f.evidence_url || f.source_urls?.length > 0) && (
                      <a
                        href={f.evidence_url || f.source_urls[0]}
                        target="_blank"
                        rel="noreferrer"
                        className="text-slate-500 hover:text-slate-300"
                        title={f.evidence_excerpt || "Source page for this founder"}
                      >
                        Evidence
                      </a>
                    )}
                  </div>
                </div>

                <div className="mt-auto flex flex-wrap gap-2">
                  <Button
                    size="sm"
                    icon={Mail}
                    onClick={() => draft(f)}
                    loading={busy === `email-${f.id}`}
                  >
                    Draft outreach
                  </Button>
                  <Button size="sm" variant="outline" icon={UserPlus} onClick={() => setConfirming(f)}>
                    {f.email_available ? "Update email" : "Add email"}
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    icon={MailX}
                    className="ml-auto text-slate-500 hover:text-rose-300"
                    onClick={() => setSuppressing(f)}
                  >
                    Suppress
                  </Button>
                </div>
              </Card>
            ))}
          </div>
        </>
      )}

      <ConfirmEmailModal
        founder={confirming}
        onClose={() => setConfirming(null)}
        onSaved={() => {
          setConfirming(null);
          void reload();
        }}
      />
      <SuppressModal
        founder={suppressing}
        onClose={() => setSuppressing(null)}
        onSaved={() => {
          setSuppressing(null);
          void reload();
        }}
      />
    </div>
  );
}

function ConfirmEmailModal({ founder, onClose, onSaved }: { founder: any; onClose: () => void; onSaved: () => void }) {
  const toast = useToast();
  const [email, setEmail] = useState("");
  const [source, setSource] = useState("");
  const [confirm, setConfirm] = useState(false);
  const [loading, setLoading] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      await post(`/founders/${founder.id}/email`, { email, source_url: source, confirm_public: confirm });
      toast.success("Verified email saved");
      onSaved();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <Modal
      open={Boolean(founder)}
      title={`Email for ${founder?.name || "founder"}`}
      onClose={onClose}
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>
            Cancel
          </Button>
          <Button onClick={submit} loading={loading} disabled={!email.includes("@") || !confirm}>
            Save verified email
          </Button>
        </>
      }
    >
      <form onSubmit={submit} className="space-y-3">
        <Field label="Email address">
          <input className="input" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
        </Field>
        <Field label="Where you found it" hint="A public profile, team page, or a direct confirmation from the person.">
          <input className="input" value={source} onChange={(e) => setSource(e.target.value)} placeholder="https://…" />
        </Field>
        <label className="flex items-start gap-2 text-xs text-slate-400">
          <input
            type="checkbox"
            checked={confirm}
            onChange={(e) => setConfirm(e.target.checked)}
            className="mt-0.5 h-4 w-4 rounded border-ink-600 bg-ink-900"
          />
          I confirm this address is publicly listed or was personally verified. It was not guessed.
        </label>
      </form>
    </Modal>
  );
}

function SuppressModal({ founder, onClose, onSaved }: { founder: any; onClose: () => void; onSaved: () => void }) {
  const toast = useToast();
  const [reason, setReason] = useState("asked not to be contacted");
  const [loading, setLoading] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      await post(`/founders/${founder.id}/suppress`, {
        email: founder.public_email || undefined,
        reason,
      });
      toast.info("Address added to your suppression list");
      onSaved();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <Modal
      open={Boolean(founder)}
      title={`Suppress ${founder?.name || "contact"}`}
      onClose={onClose}
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>
            Cancel
          </Button>
          <Button variant="danger" onClick={submit} loading={loading}>
            Suppress address
          </Button>
        </>
      }
    >
      <form onSubmit={submit} className="space-y-3">
        <p className="text-sm text-slate-400">
          Suppressed addresses are never contacted, across every draft and campaign.
        </p>
        <Field label="Reason">
          <input className="input" value={reason} onChange={(e) => setReason(e.target.value)} />
        </Field>
        {!founder?.public_email && (
          <p className="text-xs text-amber-300">This founder has no stored address; suppression will record their current email only.</p>
        )}
      </form>
    </Modal>
  );
}
