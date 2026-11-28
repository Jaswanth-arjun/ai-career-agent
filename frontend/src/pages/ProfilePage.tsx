import { ChangeEvent, FormEvent, useEffect, useRef, useState } from "react";
import {
  BadgeCheck,
  BookOpen,
  Briefcase,
  FileUp,
  Github,
  Linkedin,
  Save,
  Sparkles,
  Target,
  Upload,
  UserRound,
} from "lucide-react";
import { useApi } from "../hooks/useApi";
import { api, errorMessage, get, post, put } from "../lib/api";
import type { Profile, Settings } from "../lib/types";
import { useToast } from "../context/ToastContext";
import { splitList, formatDate } from "../lib/format";
import {
  Badge,
  Button,
  Card,
  CardTitle,
  ErrorState,
  Field,
  PageHeader,
  Progress,
  Skeleton,
  Tabs,
} from "../components/ui";

interface ProfileResponse {
  profile: Profile;
  settings: Settings;
}

export default function ProfilePage() {
  const toast = useToast();
  const { data, loading, error, reload } = useApi<ProfileResponse>(() => get("/profile"), []);
  const [tab, setTab] = useState("details");
  const [saving, setSaving] = useState("");
  const [form, setForm] = useState<Record<string, any>>({});
  const [skillsText, setSkillsText] = useState("");
  const [prefs, setPrefs] = useState({
    preferred_roles: "",
    preferred_locations: "",
    employment_types: "",
    min_match_score: 50,
    remote_only: false,
  });
  const [linkedinUrl, setLinkedinUrl] = useState("");
  const resumeRef = useRef<HTMLInputElement>(null);
  const linkedinRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!data) return;
    const p = data.profile;
    setForm({
      full_name: p.full_name || "",
      headline: p.headline || "",
      summary: p.summary || "",
      about: p.about || "",
      location: p.location || "",
      public_email: p.public_email || "",
      phone: p.phone || "",
      graduation_year: p.graduation_year || "",
      years_experience: p.years_experience || 0,
      linkedin_url: p.linkedin_url || "",
      portfolio_url: p.portfolio_url || "",
      availability: p.availability || "",
      career_goal: p.career_goal || "",
    });
    setSkillsText((p.skills || []).map((s) => s.name).join(", "));
    setLinkedinUrl(p.linkedin_url || "");
    setPrefs({
      preferred_roles: (p.preferred_roles || []).join(", "),
      preferred_locations: (p.preferred_locations || []).join(", "),
      employment_types: (p.employment_types || []).join(", "),
      min_match_score: data.settings?.min_match_score ?? 50,
      remote_only: Boolean(data.settings?.remote_only),
    });
  }, [data]);

  const set = (key: string, value: any) => setForm((f) => ({ ...f, [key]: value }));

  const saveDetails = async (e: FormEvent) => {
    e.preventDefault();
    setSaving("details");
    try {
      await put("/profile", {
        ...form,
        graduation_year: form.graduation_year ? Number(form.graduation_year) : null,
        years_experience: Number(form.years_experience) || 0,
      });
      toast.success("Profile saved");
      await reload();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setSaving("");
    }
  };

  const saveSkills = async () => {
    setSaving("skills");
    try {
      const names = splitList(skillsText);
      await put("/profile/skills", { skills: names.map((name) => ({ name })) });
      toast.success(`${names.length} skills saved`);
      await reload();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setSaving("");
    }
  };

  const savePreferences = async () => {
    setSaving("prefs");
    try {
      await post("/profile/preferences", {
        preferred_roles: splitList(prefs.preferred_roles),
        preferred_locations: splitList(prefs.preferred_locations),
        employment_types: splitList(prefs.employment_types),
        min_match_score: Number(prefs.min_match_score),
        remote_only: prefs.remote_only,
      });
      toast.success("Preferences saved and matches recalculated");
      await reload();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setSaving("");
    }
  };

  const uploadResume = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setSaving("resume");
    try {
      const fd = new FormData();
      fd.append("file", file);
      const res = await api.post("/profile/resume", fd, { headers: { "Content-Type": "multipart/form-data" } });
      toast.success(
        `Resume parsed (${res.data.ai_mode} mode, ${res.data.characters_extracted} characters). Review the extracted details.`,
      );
      await reload();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setSaving("");
      if (resumeRef.current) resumeRef.current.value = "";
    }
  };

  const saveLinkedin = async (e: FormEvent) => {
    e.preventDefault();
    setSaving("linkedin");
    try {
      const res = await post<any>("/profile/linkedin", { linkedin_url: linkedinUrl });
      toast.info(res.message);
      await reload();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setSaving("");
    }
  };

  const uploadLinkedinPdf = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setSaving("linkedin-pdf");
    try {
      const fd = new FormData();
      fd.append("file", file);
      const res = await api.post("/profile/linkedin/upload", fd, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      toast.success(`LinkedIn export parsed (${res.data.ai_mode} mode)`);
      await reload();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setSaving("");
      if (linkedinRef.current) linkedinRef.current.value = "";
    }
  };

  if (loading && !data) {
    return (
      <div className="space-y-4">
        <PageHeader title="My Profile" />
        <Skeleton className="h-40 w-full" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }
  if (error && !data) return <ErrorState message={error} onRetry={reload} />;
  if (!data) return null;

  const p = data.profile;

  return (
    <div className="space-y-6">
      <PageHeader title="My Profile" description="Everything here feeds discovery, matching and outreach. Corrections always win over inferred data." />

      <Card>
        <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
          <div className="flex items-center gap-4">
            <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-brand-500 to-violet-600 text-xl font-bold text-white">
              {(p.full_name || "?").slice(0, 2).toUpperCase()}
            </div>
            <div>
              <h2 className="text-xl font-bold text-slate-50">{p.full_name || "Unnamed profile"}</h2>
              <p className="text-sm text-slate-400">{p.headline || "Add a headline to stand out"}</p>
              <div className="mt-1.5 flex flex-wrap gap-1.5">
                {p.location && <Badge>{p.location}</Badge>}
                {p.graduation_year && <Badge>Class of {p.graduation_year}</Badge>}
                <Badge className="border-brand-500/30 bg-brand-500/10 text-brand-300">
                  {p.ai_mode === "llm" ? "LLM enriched" : "Rules-based"}
                </Badge>
              </div>
            </div>
          </div>
          <div className="w-full max-w-xs">
            <div className="mb-1 flex items-center justify-between text-xs text-slate-400">
              <span>Completeness</span>
              <span>{p.profile_completeness}%</span>
            </div>
            <Progress value={p.profile_completeness} />
            <p className="mt-2 text-[11px] text-slate-500">
              Sources: {(p.data_sources || []).join(", ") || "manual"}
            </p>
          </div>
        </div>
      </Card>

      <Tabs
        items={[
          { key: "details", label: "Details" },
          { key: "skills", label: "Skills", count: p.skills?.length || 0 },
          { key: "preferences", label: "Preferences" },
          { key: "documents", label: "Resume & LinkedIn" },
          { key: "history", label: "Education & experience" },
        ]}
        value={tab}
        onChange={setTab}
      />

      {tab === "details" && (
        <Card>
          <CardTitle>Profile details</CardTitle>
          <form onSubmit={saveDetails} className="grid gap-4 sm:grid-cols-2">
            <Field label="Full name">
              <input className="input" value={form.full_name || ""} onChange={(e) => set("full_name", e.target.value)} />
            </Field>
            <Field label="Headline">
              <input className="input" value={form.headline || ""} onChange={(e) => set("headline", e.target.value)} />
            </Field>
            <Field label="Location">
              <input className="input" value={form.location || ""} onChange={(e) => set("location", e.target.value)} />
            </Field>
            <Field label="Public email">
              <input className="input" value={form.public_email || ""} onChange={(e) => set("public_email", e.target.value)} />
            </Field>
            <Field label="Phone">
              <input className="input" value={form.phone || ""} onChange={(e) => set("phone", e.target.value)} />
            </Field>
            <Field label="Graduation year">
              <input
                className="input"
                type="number"
                value={form.graduation_year || ""}
                onChange={(e) => set("graduation_year", e.target.value)}
              />
            </Field>
            <Field label="Years of experience">
              <input
                className="input"
                type="number"
                step="0.1"
                value={form.years_experience ?? 0}
                onChange={(e) => set("years_experience", e.target.value)}
              />
            </Field>
            <Field label="Availability">
              <input className="input" value={form.availability || ""} onChange={(e) => set("availability", e.target.value)} />
            </Field>
            <Field label="Portfolio URL">
              <input className="input" value={form.portfolio_url || ""} onChange={(e) => set("portfolio_url", e.target.value)} />
            </Field>
            <Field label="Career goal">
              <input className="input" value={form.career_goal || ""} onChange={(e) => set("career_goal", e.target.value)} />
            </Field>
            <div className="sm:col-span-2">
              <Field label="Summary" hint="Factual, specific. This text grounds matching and email generation.">
                <textarea
                  className="input min-h-[90px]"
                  value={form.summary || ""}
                  onChange={(e) => set("summary", e.target.value)}
                />
              </Field>
            </div>
            <div className="sm:col-span-2">
              <Field label="About / longer context">
                <textarea
                  className="input min-h-[90px]"
                  value={form.about || ""}
                  onChange={(e) => set("about", e.target.value)}
                />
              </Field>
            </div>
            <div className="sm:col-span-2 flex justify-end">
              <Button type="submit" icon={Save} loading={saving === "details"}>
                Save profile
              </Button>
            </div>
          </form>
        </Card>
      )}

      {tab === "skills" && (
        <div className="grid gap-4 lg:grid-cols-3">
          <Card className="lg:col-span-2">
            <CardTitle>Skills</CardTitle>
            <Field label="Comma separated" hint="Skills marked verified come from GitHub evidence; inferred ones are labelled.">
              <textarea
                className="input min-h-[120px]"
                value={skillsText}
                onChange={(e) => setSkillsText(e.target.value)}
              />
            </Field>
            <div className="mt-3 flex justify-end">
              <Button icon={Save} onClick={saveSkills} loading={saving === "skills"}>
                Save skills
              </Button>
            </div>
          </Card>
          <Card>
            <CardTitle>Skill evidence</CardTitle>
            <div className="flex flex-wrap gap-1.5">
              {(p.skills || []).map((skill) => (
                <span
                  key={skill.id}
                  title={`Source: ${(skill.evidence_sources || []).join(", ")}`}
                  className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-1 text-[11px] ${
                    skill.verified
                      ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                      : "border-slate-500/30 bg-slate-500/10 text-slate-300"
                  }`}
                >
                  {skill.verified && <BadgeCheck className="h-3 w-3" />}
                  {skill.name}
                </span>
              ))}
              {(!p.skills || p.skills.length === 0) && <p className="text-sm text-slate-500">No skills yet.</p>}
            </div>
          </Card>
        </div>
      )}

      {tab === "preferences" && (
        <Card>
          <CardTitle>Matching preferences</CardTitle>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Preferred roles">
              <input
                className="input"
                value={prefs.preferred_roles}
                onChange={(e) => setPrefs((v) => ({ ...v, preferred_roles: e.target.value }))}
              />
            </Field>
            <Field label="Preferred locations">
              <input
                className="input"
                value={prefs.preferred_locations}
                onChange={(e) => setPrefs((v) => ({ ...v, preferred_locations: e.target.value }))}
              />
            </Field>
            <Field label="Employment types">
              <input
                className="input"
                value={prefs.employment_types}
                onChange={(e) => setPrefs((v) => ({ ...v, employment_types: e.target.value }))}
              />
            </Field>
            <Field label="Minimum match score" hint="Matches below this threshold are hidden by default.">
              <input
                className="input"
                type="number"
                min={0}
                max={100}
                value={prefs.min_match_score}
                onChange={(e) => setPrefs((v) => ({ ...v, min_match_score: Number(e.target.value) }))}
              />
            </Field>
            <label className="flex items-center gap-2 text-sm text-slate-300">
              <input
                type="checkbox"
                checked={prefs.remote_only}
                onChange={(e) => setPrefs((v) => ({ ...v, remote_only: e.target.checked }))}
                className="h-4 w-4 rounded border-ink-600 bg-ink-900"
              />
              Remote only
            </label>
          </div>
          <div className="mt-4 flex justify-end">
            <Button icon={Target} onClick={savePreferences} loading={saving === "prefs"}>
              Save & recalculate
            </Button>
          </div>
        </Card>
      )}

      {tab === "documents" && (
        <div className="grid gap-4 lg:grid-cols-2">
          <Card>
            <CardTitle>Resume</CardTitle>
            <p className="text-sm text-slate-400">
              {p.has_resume ? `Current file: ${p.resume_filename || "uploaded"}` : "No resume on file."}
            </p>
            <p className="mt-1 text-[11px] text-slate-500">PDF, DOCX, TXT or MD up to 10 MB. Parsed locally; nothing is sent to LinkedIn.</p>
            <input ref={resumeRef} type="file" accept=".pdf,.docx,.txt,.md" className="hidden" onChange={uploadResume} />
            <Button className="mt-4" icon={Upload} onClick={() => resumeRef.current?.click()} loading={saving === "resume"}>
              Upload resume
            </Button>
          </Card>

          <Card>
            <CardTitle>LinkedIn</CardTitle>
            <form onSubmit={saveLinkedin} className="space-y-3">
              <Field label="Profile URL" hint="We only probe the public page. Full details come from your PDF export.">
                <input
                  className="input"
                  value={linkedinUrl}
                  onChange={(e) => setLinkedinUrl(e.target.value)}
                  placeholder="https://www.linkedin.com/in/…"
                />
              </Field>
              <div className="flex flex-wrap gap-2">
                <Button type="submit" variant="secondary" icon={Linkedin} loading={saving === "linkedin"}>
                  Save URL
                </Button>
                <input ref={linkedinRef} type="file" accept=".pdf" className="hidden" onChange={uploadLinkedinPdf} />
                <Button
                  type="button"
                  variant="outline"
                  icon={FileUp}
                  onClick={() => linkedinRef.current?.click()}
                  loading={saving === "linkedin-pdf"}
                >
                  Upload PDF export
                </Button>
              </div>
            </form>
          </Card>
        </div>
      )}

      {tab === "history" && (
        <div className="grid gap-4 lg:grid-cols-2">
          <Card>
            <CardTitle>Education</CardTitle>
            {p.education?.length ? (
              <div className="space-y-3">
                {p.education.map((e) => (
                  <div key={e.id} className="flex gap-3">
                    <BookOpen className="mt-0.5 h-4 w-4 shrink-0 text-brand-300" />
                    <div>
                      <p className="text-sm font-medium text-slate-100">{e.institution}</p>
                      <p className="text-xs text-slate-400">
                        {[e.degree, e.field_of_study].filter(Boolean).join(", ")}
                        {e.start_year || e.end_year ? ` · ${e.start_year || "?"}–${e.end_year || "?"}` : ""}
                      </p>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-sm text-slate-500">Upload a resume to extract education automatically.</p>
            )}
          </Card>
          <Card>
            <CardTitle>Experience</CardTitle>
            {p.experiences?.length ? (
              <div className="space-y-3">
                {p.experiences.map((e) => (
                  <div key={e.id} className="flex gap-3">
                    <Briefcase className="mt-0.5 h-4 w-4 shrink-0 text-brand-300" />
                    <div>
                      <p className="text-sm font-medium text-slate-100">
                        {e.title} · {e.company}
                      </p>
                      <p className="text-xs text-slate-400">
                        {e.employment_type} {formatDate(e.start_date)} – {e.is_current ? "Present" : formatDate(e.end_date)}
                      </p>
                      {e.description && <p className="mt-1 text-xs text-slate-400">{e.description}</p>}
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-sm text-slate-500">No experience captured yet.</p>
            )}
          </Card>
          {p.analysis && (
            <Card className="lg:col-span-2">
              <CardTitle>Profile analysis</CardTitle>
              <div className="grid gap-4 md:grid-cols-3">
                <div>
                  <p className="mb-1 text-xs font-semibold uppercase text-slate-500">Suggested roles</p>
                  <ul className="space-y-1 text-sm text-slate-300">
                    {(p.analysis.suggested_roles || []).map((r: string) => (
                      <li key={r}>• {r}</li>
                    ))}
                  </ul>
                </div>
                <div>
                  <p className="mb-1 text-xs font-semibold uppercase text-slate-500">Strengths</p>
                  <ul className="space-y-1 text-sm text-slate-300">
                    {(p.analysis.strengths || []).map((r: string) => (
                      <li key={r}>• {r}</li>
                    ))}
                  </ul>
                </div>
                <div>
                  <p className="mb-1 text-xs font-semibold uppercase text-slate-500">Gaps</p>
                  <ul className="space-y-1 text-sm text-slate-300">
                    {(p.analysis.gaps || []).map((r: string) => (
                      <li key={r}>• {r}</li>
                    ))}
                  </ul>
                </div>
              </div>
            </Card>
          )}
        </div>
      )}
    </div>
  );
}
