import { FormEvent, useState } from "react";
import { Link } from "react-router-dom";
import {
  BadgeCheck,
  Briefcase,
  Building2,
  ExternalLink,
  MapPin,
  Plus,
  Rocket,
  Search,
  Users,
} from "lucide-react";
import { useApi } from "../hooks/useApi";
import { del, errorMessage, get, post } from "../lib/api";
import { useToast } from "../context/ToastContext";
import { cn, formatDate, hiringTone, HIRING_STATUS_LABELS } from "../lib/format";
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

export default function StartupsPage() {
  const toast = useToast();
  const [q, setQ] = useState("");
  const [industry, setIndustry] = useState("");
  const [sort, setSort] = useState("recent");
  const [hiringStatus, setHiringStatus] = useState("");
  const [verifiedOnly, setVerifiedOnly] = useState(false);
  const [page, setPage] = useState(1);
  const [showAdd, setShowAdd] = useState(false);
  const [saving, setSaving] = useState("");

  const { data, loading, error, reload } = useApi<any>(
    () =>
      get("/startups", {
        q: q || undefined,
        industry: industry || undefined,
        sort,
        hiring_status: hiringStatus || undefined,
        verified_only: verifiedOnly || undefined,
        page,
        page_size: 24,
      }),
    [q, industry, sort, hiringStatus, verifiedOnly, page],
  );

  const search = (e: FormEvent) => {
    e.preventDefault();
    setPage(1);
    void reload();
  };

  const discover = async () => {
    setSaving("discover");
    try {
      await post("/startups/discover");
      toast.success("Discovery started. New companies appear as public sources respond.");
      window.setTimeout(() => void reload(), 4000);
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setSaving("");
    }
  };

  const toggleSave = async (startup: any) => {
    try {
      if (startup.saved) {
        await del(`/startups/${startup.id}/save`);
        toast.info(`${startup.name} removed from saved`);
      } else {
        await post(`/startups/${startup.id}/save`);
        toast.success(`${startup.name} saved`);
      }
      void reload();
    } catch (err) {
      toast.error(errorMessage(err));
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title="Startup Discovery"
        description="Companies from public job boards, Hacker News hiring threads, Remotive, Arbeitnow and the YC directory."
        actions={
          <>
            <Button variant="secondary" icon={Plus} onClick={() => setShowAdd(true)}>
              Add manually
            </Button>
            <Button icon={Rocket} onClick={discover} loading={saving === "discover"}>
              Run discovery
            </Button>
          </>
        }
      />

      <Card className="p-4">
        <form onSubmit={search} className="flex flex-col gap-3 lg:flex-row lg:items-end">
          <div className="flex-1">
            <Field label="Search">
              <div className="relative">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
                <input
                  className="input pl-9"
                  value={q}
                  onChange={(e) => setQ(e.target.value)}
                  placeholder="Company, industry or keyword"
                />
              </div>
            </Field>
          </div>
          <div className="w-full lg:w-48">
            <Field label="Industry">
              <select className="input" value={industry} onChange={(e) => setIndustry(e.target.value)}>
                <option value="">All industries</option>
                {(data?.filters?.industries || []).map((i: string) => (
                  <option key={i} value={i}>
                    {i}
                  </option>
                ))}
              </select>
            </Field>
          </div>
          <div className="w-full lg:w-44">
            <Field label="Sort">
              <select className="input" value={sort} onChange={(e) => setSort(e.target.value)}>
                <option value="recent">Most recent</option>
                <option value="match">Best match</option>
                <option value="jobs">Most openings</option>
                <option value="name">Name A–Z</option>
              </select>
            </Field>
          </div>
          <div className="w-full lg:w-52">
            <Field label="Hiring status">
              <select
                className="input"
                value={hiringStatus}
                onChange={(e) => {
                  setHiringStatus(e.target.value);
                  setPage(1);
                }}
              >
                <option value="">Any status</option>
                <option value="ACTIVE_JOB_FOUND">Verified opening</option>
                <option value="PUBLIC_HIRING_SIGNAL_FOUND">Hiring signal</option>
                <option value="NO_PUBLIC_OPENING_FOUND">No public opening</option>
                <option value="VERIFICATION_INCOMPLETE">Verification incomplete</option>
              </select>
            </Field>
          </div>
          <label className="flex items-center gap-2 pb-2 text-sm text-slate-300">
            <input
              type="checkbox"
              checked={verifiedOnly}
              onChange={(e) => setVerifiedOnly(e.target.checked)}
              className="h-4 w-4 rounded border-ink-600 bg-ink-900"
            />
            Verified only
          </label>
          <Button type="submit" variant="secondary">
            Apply
          </Button>
        </form>
      </Card>

      {loading && !data ? (
        <SkeletonCards count={6} />
      ) : error && !data ? (
        <ErrorState message={error} onRetry={reload} />
      ) : !data?.items?.length ? (
        <EmptyState
          icon={Building2}
          title="No startups yet"
          description="Run discovery to pull companies from public job boards, or add one manually."
          action={
            <Button icon={Rocket} onClick={discover} loading={saving === "discover"}>
              Run discovery
            </Button>
          }
        />
      ) : (
        <>
          <div className="flex items-center justify-between text-xs text-slate-500">
            <span>{data.total} companies</span>
            <span>
              Page {data.page} of {data.pages}
            </span>
          </div>
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {data.items.map((s: any) => (
              <Card key={s.id} className="flex flex-col gap-3">
                <div className="flex items-start justify-between gap-3">
                  <div className="flex min-w-0 items-center gap-3">
                    {s.logo_url ? (
                      <img src={s.logo_url} alt="" className="h-10 w-10 rounded-xl bg-ink-800 object-contain p-1" />
                    ) : (
                      <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-ink-800 text-sm font-bold text-brand-300">
                        {s.name?.slice(0, 2).toUpperCase()}
                      </div>
                    )}
                    <div className="min-w-0">
                      <Link to={`/startups/${s.id}`} className="block truncate text-sm font-semibold text-slate-100 hover:text-brand-300">
                        {s.name}
                      </Link>
                      <p className="truncate text-xs text-slate-500">{s.industry || "technology"}</p>
                    </div>
                  </div>
                  {typeof s.match_score === "number" && (
                    <Badge
                      className={cn(
                        s.match_score >= 65
                          ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                          : "border-brand-500/30 bg-brand-500/10 text-brand-300",
                      )}
                    >
                      {Math.round(s.match_score)}% fit
                    </Badge>
                  )}
                </div>

                <p className="line-clamp-3 text-xs leading-relaxed text-slate-400">{s.description || s.product || "No description captured yet."}</p>

                <div className="flex flex-wrap gap-1.5">
                  {(s.technologies || []).slice(0, 5).map((t: string) => (
                    <span key={t} className="rounded-full bg-ink-800 px-2 py-0.5 text-[10px] text-slate-300">
                      {t}
                    </span>
                  ))}
                </div>

                <div className="mt-auto flex flex-wrap items-center gap-3 border-t border-ink-700/60 pt-3 text-[11px] text-slate-500">
                  <span className={cn("rounded-full border px-2 py-0.5 text-[10px]", hiringTone(s.hiring_status))}>
                    {HIRING_STATUS_LABELS[s.hiring_status] || s.hiring_status}
                  </span>
                  {s.location && (
                    <span className="flex items-center gap-1">
                      <MapPin className="h-3 w-3" /> {s.location}
                    </span>
                  )}
                  <span className="flex items-center gap-1">
                    <Briefcase className="h-3 w-3" /> {s.active_job_count}
                  </span>
                  <span className="flex items-center gap-1">
                    <Users className="h-3 w-3" /> {s.verified_contact_count}
                  </span>
                  {s.verification_status?.startsWith("verified") && (
                    <span className="flex items-center gap-1 text-emerald-400">
                      <BadgeCheck className="h-3 w-3" /> verified
                    </span>
                  )}
                  {s.website && (
                    <a href={s.website} target="_blank" rel="noreferrer" className="ml-auto text-slate-500 hover:text-brand-300">
                      <ExternalLink className="h-3.5 w-3.5" />
                    </a>
                  )}
                </div>

                <div className="flex gap-2">
                  <Link to={`/startups/${s.id}`} className="flex-1">
                    <Button size="sm" variant="secondary" className="w-full">
                      View details
                    </Button>
                  </Link>
                  <Button
                    size="sm"
                    variant={s.saved ? "success" : "outline"}
                    onClick={() => toggleSave(s)}
                  >
                    {s.saved ? "Saved" : "Save"}
                  </Button>
                </div>
                <p className="text-[10px] text-slate-600">Added {formatDate(s.created_at)} · {s.discovery_source}</p>
              </Card>
            ))}
          </div>

          <div className="flex items-center justify-center gap-2">
            <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
              Previous
            </Button>
            <span className="text-xs text-slate-500">
              {page} / {data.pages}
            </span>
            <Button variant="outline" size="sm" disabled={page >= data.pages} onClick={() => setPage((p) => p + 1)}>
              Next
            </Button>
          </div>
        </>
      )}

      <AddStartupModal open={showAdd} onClose={() => setShowAdd(false)} onCreated={() => { setShowAdd(false); void reload(); }} />
    </div>
  );
}

function AddStartupModal({
  open,
  onClose,
  onCreated,
}: {
  open: boolean;
  onClose: () => void;
  onCreated: () => void;
}) {
  const toast = useToast();
  const [form, setForm] = useState({
    name: "",
    website: "",
    industry: "",
    description: "",
    location: "",
    careers_url: "",
    research_now: true,
  });
  const [loading, setLoading] = useState(false);
  const set = (k: string, v: any) => setForm((f) => ({ ...f, [k]: v }));

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      const res = await post<any>("/startups/manual", form);
      toast.success(res.created ? "Startup added" : "Existing startup updated");
      onCreated();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <Modal
      open={open}
      title="Add a startup"
      onClose={onClose}
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>
            Cancel
          </Button>
          <Button onClick={submit} loading={loading} disabled={!form.name.trim()}>
            Add startup
          </Button>
        </>
      }
    >
      <form onSubmit={submit} className="grid gap-3 sm:grid-cols-2">
        <Field label="Name *">
          <input className="input" value={form.name} onChange={(e) => set("name", e.target.value)} required />
        </Field>
        <Field label="Website">
          <input className="input" value={form.website} onChange={(e) => set("website", e.target.value)} placeholder="https://" />
        </Field>
        <Field label="Industry">
          <input className="input" value={form.industry} onChange={(e) => set("industry", e.target.value)} />
        </Field>
        <Field label="Location">
          <input className="input" value={form.location} onChange={(e) => set("location", e.target.value)} />
        </Field>
        <div className="sm:col-span-2">
          <Field label="Careers URL">
            <input className="input" value={form.careers_url} onChange={(e) => set("careers_url", e.target.value)} />
          </Field>
        </div>
        <div className="sm:col-span-2">
          <Field label="Description">
            <textarea className="input min-h-[80px]" value={form.description} onChange={(e) => set("description", e.target.value)} />
          </Field>
        </div>
        <label className="flex items-center gap-2 text-sm text-slate-300 sm:col-span-2">
          <input
            type="checkbox"
            checked={form.research_now}
            onChange={(e) => set("research_now", e.target.checked)}
            className="h-4 w-4 rounded border-ink-600 bg-ink-900"
          />
          Research the website now (detect ATS, jobs and founders)
        </label>
      </form>
    </Modal>
  );
}
