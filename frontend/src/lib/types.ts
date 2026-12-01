export interface User {
  id: string;
  email: string;
  full_name: string;
  is_admin: boolean;
  onboarding_completed: boolean;
  onboarding_step: number;
  created_at?: string;
  last_login_at?: string;
}

export interface MeResponse {
  user: User;
  has_profile: boolean;
  profile_completeness: number;
  github_connected: boolean;
  gmail_connected: boolean;
  unread_notifications: number;
  ai_mode: "llm" | "heuristic";
}

export interface Skill {
  id: string;
  name: string;
  category: string;
  proficiency: string;
  verified: boolean;
  confidence: number;
  evidence_sources: string[];
}

export interface Education {
  id: string;
  institution: string;
  degree: string;
  field_of_study: string;
  start_year?: number | null;
  end_year?: number | null;
  grade: string;
  source: string;
}

export interface Experience {
  id: string;
  company: string;
  title: string;
  employment_type: string;
  location: string;
  start_date?: string | null;
  end_date?: string | null;
  is_current: boolean;
  description: string;
  highlights: string[];
  technologies: string[];
}

export interface Profile {
  id: string;
  full_name: string;
  headline: string;
  summary: string;
  about: string;
  location: string;
  linkedin_url: string;
  linkedin_source?: string;
  linkedin_session_connected?: boolean;
  linkedin_last_scan_at?: string | null;
  linkedin_scan_ok?: boolean | null;
  portfolio_url: string;
  public_email: string;
  phone: string;
  graduation_year?: number | null;
  years_experience: number;
  seniority: string;
  career_goal: string;
  preferred_roles: string[];
  preferred_locations: string[];
  employment_types: string[];
  availability: string;
  resume_filename: string;
  has_resume: boolean;
  data_sources: string[];
  profile_completeness: number;
  analysis?: any;
  ai_mode: string;
  skills: Skill[];
  education: Education[];
  experiences: Experience[];
  certifications: any[];
}

export interface Settings {
  discovery_frequency: string;
  min_match_score: number;
  preferred_locations: string[];
  preferred_roles: string[];
  employment_types: string[];
  remote_only: boolean;
  notify_high_match: boolean;
  notify_new_jobs: boolean;
  notify_email_ready: boolean;
  notify_replies: boolean;
  notify_email_channel: boolean;
  auto_generate_emails: boolean;
  auto_send_outreach: boolean;
  auto_generate_min_score: number;
  email_signature: string;
  timezone: string;
  daily_scan_hour: number;
  daily_email_limit: number;
  llm_temperature: number;
}

export interface Startup {
  public_email?: string;
  email_source?: string;
  id: string;
  name: string;
  slug: string;
  website: string;
  domain: string;
  logo_url: string;
  industry: string;
  description: string;
  product: string;
  location: string;
  company_stage: string;
  company_size: string;
  technologies: string[];
  careers_url: string;
  ats_type: string;
  discovery_source: string;
  verification_status: string;
  hiring_status: string;
  website_verified: boolean;
  last_job_check_at?: string;
  opening_checks?: Array<{ source: string; url: string; outcome: string; detail: string; checked_at: string }>;
  source_urls: string[];
  last_researched_at?: string;
  created_at?: string;
  founder_count: number;
  founder_discovery_status?: string;
  founder_checked_at?: string | null;
  founder_checked_urls?: string[];
  founder_fetch_log?: Array<{
    url: string;
    final_url?: string;
    status?: number | null;
    ok: boolean;
    error?: string;
    kind?: string;
    fetched_at?: string;
  }>;
  founder_extraction_method?: string;
  verified_contact_count: number;
  active_job_count: number;
  match_score?: number | null;
  saved?: boolean;
  dismissed?: boolean;
  target_market?: string;
  funding_information?: any[];
  recent_launches?: any[];
  growth_signals?: any[];
  hiring_signals?: any[];
  verification_notes?: string;
  founders?: Founder[];
  jobs?: Job[];
  match?: StartupMatch | null;
  job_matches?: any[];
  sources?: any[];
}

export interface Job {
  id: string;
  startup_id: string;
  external_id: string;
  job_title: string;
  company_name: string;
  department: string;
  required_skills: string[];
  preferred_skills: string[];
  experience_required: string;
  employment_type: string;
  location: string;
  is_remote: boolean;
  graduation_eligibility: string;
  application_url: string;
  posted_at?: string;
  last_verified_at?: string;
  status: string;
  verification_method: string;
  source: string;
  source_url: string;
  is_active: boolean;
  job_description?: string;
  match?: JobMatch | null;
  startup?: Startup | null;
}

export interface StartupContactSummary {
  id: string;
  name: string;
  designation: string;
  email: string;
  email_available: boolean;
  contact_status?: string;
  contact_page_url?: string;
  contact_form_url?: string;
  public_profile_url?: string;
}

export interface StartupContacts {
  founders: StartupContactSummary[];
  company_email: string;
  company_email_source?: string;
  verified_emails: string[];
  contactable_founder_count: number;
  has_contact: boolean;
  contact_page_url?: string;
  contact_form_url?: string;
}

export interface StartupMatch {
  id: string;
  startup_id: string;
  score: number;
  subscores: Record<string, number>;
  opportunity_type: "job_match" | "potential_fit";
  potential_role: string;
  relevant_skills: string[];
  relevant_projects: any[];
  potential_contributions: string[];
  supporting_evidence: string[];
  skill_gaps: string[];
  explanation: string;
  has_active_job: boolean;
  active_job_count: number;
  confidence: number;
  status: string;
  is_new: boolean;
  quality_tier: string;
  quality_reasons: string[];
  evidence_gaps: string[];
  calculated_at?: string;
  ai_mode: string;
  startup?: Startup;
  contacts?: StartupContacts;
}

export interface JobMatch {
  id: string;
  job_id: string;
  startup_id: string;
  score: number;
  subscores: Record<string, number>;
  matched_skills: string[];
  missing_skills: string[];
  relevant_projects: any[];
  explanation: string;
  eligibility_notes: string;
  has_vacancy: boolean;
  confidence: number;
  status: string;
  ai_mode: string;
  recommendation_status: string;
  quality_tier: string;
  rejection_reasons: string[];
  recommendation_reasons: string[];
  seniority_level: string;
  role_family: string;
  required_experience_years?: number | null;
  is_technical: boolean;
  is_fresher_friendly: boolean;
  graduation_eligible?: boolean | null;
  location_eligible: boolean;
  employment_category: string;
  job?: Job;
  startup?: Startup;
}

export interface Founder {
  id: string;
  startup_id: string;
  startup_name?: string;
  startup_website?: string;
  discovery_source?: string;
  name: string;
  designation: string;
  company: string;
  company_name?: string;
  official_website?: string;
  evidence_url?: string;
  evidence_excerpt?: string;
  verification_status?: "VERIFIED" | "PARTIALLY_VERIFIED" | "UNVERIFIED";
  identity_verification_status?: "VERIFIED" | "PARTIALLY_VERIFIED" | "UNVERIFIED";
  designation_verification_status?: "VERIFIED" | "PARTIALLY_VERIFIED" | "UNVERIFIED";
  profile_verification_status?: "VERIFIED" | "PARTIALLY_VERIFIED" | "NOT_FOUND";
  extraction_method?: string;
  discovered_at?: string | null;
  last_verified_at?: string | null;
  public_profile_url: string;
  public_email: string;
  email_verification_status: string;
  email_source: string;
  email_available: boolean;
  contact_status: string;
  contact_page_url: string;
  contact_form_url: string;
  unverified_email: string;
  seniority_rank: number;
  source_urls: string[];
  verified: boolean;
  research_notes: string;
  startup?: { id: string; name: string; industry: string; logo_url: string; website: string };
  contacts?: any[];
}

export interface EmailDraft {
  id: string;
  startup_id: string;
  founder_id?: string | null;
  job_id?: string | null;
  mode: "job_opening" | "founder_outreach";
  recipient_email: string;
  recipient_name: string;
  recipient_designation: string;
  company_name: string;
  job_title: string;
  subject: string;
  body?: string;
  status: string;
  ai_mode: string;
  model: string;
  generation_count: number;
  personalization_rationale: string;
  supporting_sources: string[];
  repository_links: any[];
  match_explanation: string;
  evidence_used: string[];
  created_at?: string;
  approved_at?: string;
  sent_at?: string;
  replied_at?: string;
  follow_up_due_at?: string;
  send_error: string;
  is_simulated: boolean;
  gmail_draft_id: string;
  delivery_channel: string;
  contact_status: string;
  contact_page_url: string;
  contact_form_url: string;
  professional_profile_url: string;
  reply_excerpt: string;
  can_send: boolean;
  startup?: any;
  logs?: any[];
}

export interface Notification {
  id: string;
  type: string;
  title: string;
  body: string;
  link: string;
  severity: string;
  is_read: boolean;
  meta?: any;
  created_at?: string;
}

export interface Overview {
  stats: {
    total_startups: number;
    new_startups_this_week: number;
    strong_matches: number;
    active_jobs: number;
    matched_jobs: number;
    potential_opportunities: number;
    verified_contacts: number;
    emails_awaiting_approval: number;
    emails_sent: number;
    recent_replies: number;
    saved_startups: number;
    unread_notifications: number;
  };
  profile: {
    completeness: number;
    skills: number;
    has_resume: boolean;
    github_connected: boolean;
    gmail_connected: boolean;
    preferred_roles: string[];
    preferred_locations: string[];
  };
  latest_discovery: any;
  integrations: Array<{
    name: string;
    state: string;
    configured: boolean;
    last_success_at?: string;
    last_error: string;
    items_last_run: number;
  }>;
  ai: { mode: string; model: string; embeddings: string; note: string };
  top_startup_matches: StartupMatch[];
  contactable_startups?: StartupMatch[];
  top_job_matches: JobMatch[];
  recent_emails: EmailDraft[];
  scheduler: { timezone: string; hour: number; celery_enabled: boolean };
}

export interface Paginated<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}
