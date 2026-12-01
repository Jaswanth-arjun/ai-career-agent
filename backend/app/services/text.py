"""Text intelligence primitives: skill taxonomy, normalisation, similarity.

Everything here is deterministic and offline. It powers the heuristic fallback
engine and gives the LLM prompts clean, canonical input.
"""
from __future__ import annotations

import hashlib
import html as html_lib
import json
import math
import re
import unicodedata
from collections import Counter
from typing import Iterable

# --------------------------------------------------------------------------- #
# Skill taxonomy
# --------------------------------------------------------------------------- #
# canonical -> (category, [aliases])
SKILL_TAXONOMY: dict[str, tuple[str, list[str]]] = {
    # Languages
    "Python": ("language", ["python3", "py"]),
    "Java": ("language", ["java8", "java 8", "java11", "java 11", "java17", "java 17", "core java"]),
    "JavaScript": ("language", ["js", "javascript es6", "es6", "ecmascript"]),
    "TypeScript": ("language", ["ts", "typescript4", "typescript 5"]),
    "C": ("language", ["c language", "ansi c"]),
    "C++": ("language", ["cpp", "c plus plus", "cplusplus"]),
    "C#": ("language", ["csharp", "c sharp", "dotnet c#"]),
    "Go": ("language", ["golang"]),
    "Rust": ("language", ["rustlang"]),
    "Kotlin": ("language", []),
    "Swift": ("language", []),
    "PHP": ("language", ["php8", "php 8"]),
    "Ruby": ("language", ["ruby on rails", "rails"]),
    "Scala": ("language", []),
    "R": ("language", ["r language"]),
    "Dart": ("language", []),
    "SQL": ("language", ["t-sql", "pl/sql", "ansi sql"]),
    "Bash": ("language", ["shell scripting", "shell", "zsh"]),
    "Solidity": ("language", []),
    # Frontend
    "React": ("frontend", ["reactjs", "react.js", "react js", "react hooks"]),
    "Next.js": ("frontend", ["nextjs", "next js"]),
    "Vue.js": ("frontend", ["vue", "vuejs", "vue 3"]),
    "Angular": ("frontend", ["angularjs", "angular 2+"]),
    "Svelte": ("frontend", ["sveltekit"]),
    "HTML": ("frontend", ["html5"]),
    "CSS": ("frontend", ["css3"]),
    "Tailwind CSS": ("frontend", ["tailwind", "tailwindcss"]),
    "Redux": ("frontend", ["redux toolkit"]),
    "Vite": ("frontend", []),
    "Webpack": ("frontend", []),
    "jQuery": ("frontend", []),
    "Bootstrap": ("frontend", []),
    "Material UI": ("frontend", ["mui", "material-ui"]),
    "Figma": ("design", []),
    # Backend / frameworks
    "Spring Boot": ("backend", ["springboot", "spring", "spring mvc", "spring framework"]),
    "Spring Security": ("backend", []),
    "Hibernate": ("backend", ["jpa", "spring data jpa"]),
    "Node.js": ("backend", ["nodejs", "node", "node js"]),
    "Express.js": ("backend", ["express", "expressjs"]),
    "NestJS": ("backend", ["nest.js"]),
    "Django": ("backend", []),
    "Flask": ("backend", []),
    "FastAPI": ("backend", ["fast api"]),
    "REST API": ("backend", ["rest", "restful", "rest apis", "restful apis", "rest api design"]),
    "GraphQL": ("backend", ["graph ql", "apollo"]),
    "gRPC": ("backend", []),
    "Microservices": ("architecture", ["micro services", "microservice architecture"]),
    "WebSockets": ("backend", ["websocket", "socket.io"]),
    "Celery": ("backend", []),
    "RabbitMQ": ("infrastructure", []),
    "Kafka": ("infrastructure", ["apache kafka"]),
    # Mobile
    "Android": ("mobile", ["android sdk", "android studio"]),
    "Flutter": ("mobile", []),
    "React Native": ("mobile", ["reactnative"]),
    "iOS": ("mobile", ["ios development", "swiftui"]),
    # Databases
    "PostgreSQL": ("database", ["postgres", "psql", "postgresql 15"]),
    "MySQL": ("database", ["mariadb"]),
    "MongoDB": ("database", ["mongo"]),
    "Redis": ("database", []),
    "SQLite": ("database", []),
    "Oracle Database": ("database", ["oracle", "plsql"]),
    "Elasticsearch": ("database", ["elastic search", "opensearch"]),
    "Supabase": ("database", []),
    "Firebase": ("database", ["firestore"]),
    "DynamoDB": ("database", ["dynamo db"]),
    "Neo4j": ("database", ["graph database"]),
    "pgvector": ("database", ["pg vector", "vector database"]),
    "Pinecone": ("database", ["vector db"]),
    "Qdrant": ("database", []),
    # Cloud / DevOps
    "AWS": ("cloud", ["amazon web services", "ec2", "s3", "lambda", "aws lambda", "amazon s3"]),
    "Azure": ("cloud", ["microsoft azure"]),
    "Google Cloud": ("cloud", ["gcp", "google cloud platform", "bigquery"]),
    "Docker": ("devops", ["dockerfile", "containerization"]),
    "Kubernetes": ("devops", ["k8s", "eks", "helm"]),
    "Terraform": ("devops", ["iac", "infrastructure as code"]),
    "CI/CD": ("devops", ["continuous integration", "continuous deployment", "github actions", "jenkins", "gitlab ci"]),
    "Nginx": ("devops", []),
    "Linux": ("devops", ["ubuntu", "unix", "debian"]),
    "Vercel": ("devops", []),
    "Render": ("devops", []),
    "Heroku": ("devops", []),
    "Git": ("tooling", ["github", "gitlab", "version control"]),
    "Prometheus": ("devops", ["grafana", "observability"]),
    # Data / ML / AI
    "Machine Learning": ("ai", ["ml", "supervised learning", "machine-learning"]),
    "Deep Learning": ("ai", ["dl", "neural networks", "cnn", "rnn"]),
    "Natural Language Processing": ("ai", ["nlp", "text mining", "spacy", "nltk"]),
    "Computer Vision": ("ai", ["opencv", "cv", "image processing"]),
    "LLM": ("ai", ["large language model", "large language models", "gpt", "llm applications"]),
    "RAG": ("ai", ["retrieval augmented generation", "retrieval-augmented generation", "vector search"]),
    "Prompt Engineering": ("ai", ["prompting", "prompt design"]),
    "AI Agents": ("ai", ["agentic ai", "ai agent", "agents", "autonomous agents"]),
    "LangChain": ("ai", ["lang chain"]),
    "LlamaIndex": ("ai", ["llama index"]),
    "OpenAI API": ("ai", ["openai", "gpt-4", "chatgpt api"]),
    "TensorFlow": ("ai", ["tf", "keras"]),
    "PyTorch": ("ai", ["torch"]),
    "scikit-learn": ("ai", ["sklearn", "scikit learn"]),
    "Pandas": ("data", ["dataframes"]),
    "NumPy": ("data", ["numpy arrays"]),
    "Data Analysis": ("data", ["data analytics", "eda", "exploratory data analysis"]),
    "Data Engineering": ("data", ["etl", "elt", "data pipelines", "airflow"]),
    "Power BI": ("data", ["powerbi"]),
    "Tableau": ("data", []),
    "Excel": ("data", ["advanced excel", "ms excel"]),
    # Testing / quality
    "Unit Testing": ("testing", ["pytest", "junit", "jest", "vitest", "unittest"]),
    "Selenium": ("testing", ["webdriver"]),
    "Playwright": ("testing", []),
    "Cypress": ("testing", []),
    # Product / business
    "Product Management": ("product", ["product owner", "roadmap"]),
    "Agile": ("process", ["scrum", "kanban", "sprint planning"]),
    "Technical Writing": ("communication", ["documentation", "docs"]),
    "System Design": ("architecture", ["distributed systems", "scalable systems"]),
    "OOP": ("fundamentals", ["object oriented programming", "object-oriented design"]),
    "Data Structures": ("fundamentals", ["dsa", "algorithms", "data structures and algorithms"]),
    "Operating Systems": ("fundamentals", []),
    "Computer Networks": ("fundamentals", ["networking", "tcp/ip"]),
    "DBMS": ("fundamentals", ["database management systems", "database design"]),
    "Security": ("security", ["cybersecurity", "appsec", "owasp", "authentication", "oauth"]),
    "Blockchain": ("emerging", ["web3", "smart contracts", "ethereum"]),
    "IoT": ("emerging", ["internet of things", "embedded"]),
}

_ALIAS_TO_CANONICAL: dict[str, str] = {}
for _canon, (_cat, _aliases) in SKILL_TAXONOMY.items():
    _ALIAS_TO_CANONICAL[_canon.lower()] = _canon
    for _a in _aliases:
        _ALIAS_TO_CANONICAL.setdefault(_a.lower(), _canon)


def normalize_skill(name: str) -> str:
    return re.sub(r"[^a-z0-9+#.]", "", (name or "").lower())


def canonical_skill(name: str) -> str:
    key = (name or "").strip().lower()
    if key in _ALIAS_TO_CANONICAL:
        return _ALIAS_TO_CANONICAL[key]
    compact = re.sub(r"\s+", " ", key)
    if compact in _ALIAS_TO_CANONICAL:
        return _ALIAS_TO_CANONICAL[compact]
    return (name or "").strip()


def skill_category(name: str) -> str:
    canon = canonical_skill(name)
    entry = SKILL_TAXONOMY.get(canon)
    return entry[0] if entry else "general"


def _skill_regex(alias: str) -> re.Pattern[str]:
    escaped = re.escape(alias)
    return re.compile(rf"(?<![a-z0-9+#]){escaped}(?![a-z0-9+#])", re.IGNORECASE)


_SKILL_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (canon, _skill_regex(alias))
    for alias, canon in _ALIAS_TO_CANONICAL.items()
    if len(alias) >= 2
]


def extract_skills(text: str, limit: int = 80) -> list[str]:
    """Detect canonical skills in free text, ordered by frequency of mention."""
    if not text:
        return []
    counts: Counter[str] = Counter()
    lowered = text.lower()
    for canon, pattern in _SKILL_PATTERNS:
        hits = len(pattern.findall(lowered))
        if hits:
            counts[canon] += hits
    ordered = [s for s, _ in counts.most_common(limit)]
    return ordered


# --------------------------------------------------------------------------- #
# Normalisation helpers
# --------------------------------------------------------------------------- #
def strip_html(html: str) -> str:
    if not html:
        return ""
    text = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", html)
    text = re.sub(r"(?i)<br\s*/?>", "\n", text)
    text = re.sub(r"(?i)</(p|div|li|h[1-6]|tr|section|article|header|footer)>", "\n", text)
    text = re.sub(r"<[^>]+>", " ", text)
    # Decode every HTML entity, including numeric forms (&#38;, &#x27;) that a
    # hand-written replacement table misses. This is what makes "Founder &#38;
    # CEO" and "Siping &#8220;Spin&#8221; Wang" readable before name matching.
    text = html_lib.unescape(text)
    # U+FFFD appears when a source page was decoded with the wrong charset.
    text = text.replace("\ufffd", " ").replace("\u200b", "").replace("\u00a0", " ")
    return normalize_whitespace(text)


def normalize_whitespace(text: str) -> str:
    if not text:
        return ""
    text = unicodedata.normalize("NFKC", text)
    text = re.sub(r"[ \t\u00a0]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def truncate(text: str, limit: int = 4000) -> str:
    if not text:
        return ""
    if len(text) <= limit:
        return text
    return text[: limit - 3].rstrip() + "..."


def slugify(value: str) -> str:
    value = unicodedata.normalize("NFKD", value or "").encode("ascii", "ignore").decode("ascii")
    value = re.sub(r"[^\w\s-]", "", value.lower())
    value = re.sub(r"[\s_-]+", "-", value).strip("-")
    return value[:200] or "unknown"


def domain_from_url(url: str) -> str:
    if not url:
        return ""
    m = re.search(r"https?://([^/]+)", url.strip(), re.IGNORECASE)
    host = m.group(1) if m else url.strip().split("/")[0]
    host = host.lower().split(":")[0]
    if host.startswith("www."):
        host = host[4:]
    return host


def content_hash(*parts: str) -> str:
    h = hashlib.sha256()
    for p in parts:
        h.update((p or "").encode("utf-8", errors="ignore"))
        h.update(b"\x00")
    return h.hexdigest()


EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
URL_RE = re.compile(r"https?://[^\s<>\"')\]]+")


def extract_emails(text: str) -> list[str]:
    found = EMAIL_RE.findall(text or "")
    seen: list[str] = []
    for e in found:
        e = e.strip(".,;:").lower()
        if e.endswith((".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg")):
            continue
        if e not in seen:
            seen.append(e)
    return seen


def extract_urls(text: str) -> list[str]:
    out: list[str] = []
    for u in URL_RE.findall(text or ""):
        u = u.rstrip(".,;:")
        if u not in out:
            out.append(u)
    return out


def is_likely_personal_email(email: str) -> bool:
    generic = {
        "info", "hello", "contact", "support", "sales", "admin", "team", "careers",
        "jobs", "hr", "press", "privacy", "legal", "noreply", "no-reply", "billing",
        "help", "feedback", "security", "abuse", "webmaster", "postmaster",
        # Role mailboxes: reachable, but not a named person's address.
        "founder", "founders", "office", "enquiries", "inquiries", "partners",
        "media", "marketing", "accounts", "finance", "recruiting", "talent",
        "engineering", "developers", "opensource", "community", "newsletter",
        "events", "apply", "general", "mail", "email", "inbox", "hi", "ask",
    }
    local = (email or "").split("@")[0].lower()
    return local not in generic and not local.startswith(("noreply", "no-reply", "donotreply"))


# --------------------------------------------------------------------------- #
# Embeddings (deterministic hashing vectoriser, offline)
# --------------------------------------------------------------------------- #
STOPWORDS = {
    "the", "a", "an", "and", "or", "but", "if", "then", "than", "that", "this", "these", "those",
    "is", "are", "was", "were", "be", "been", "being", "to", "of", "in", "on", "at", "by", "for",
    "with", "about", "as", "from", "into", "through", "during", "before", "after", "above", "below",
    "up", "down", "out", "off", "over", "under", "again", "further", "once", "here", "there", "when",
    "where", "why", "how", "all", "any", "both", "each", "few", "more", "most", "other", "some",
    "such", "no", "nor", "not", "only", "own", "same", "so", "too", "very", "can", "will", "just",
    "should", "now", "we", "you", "your", "our", "their", "its", "it", "they", "them", "he", "she",
    "his", "her", "i", "me", "my", "us", "who", "whom", "which", "what", "while", "also", "using",
    "used", "use", "work", "working", "worked", "experience", "experienced", "role", "team", "join",
}

_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9+#.\-]{1,40}")


def tokenize(text: str, keep_stopwords: bool = False) -> list[str]:
    tokens = _TOKEN_RE.findall((text or "").lower())
    if keep_stopwords:
        return tokens
    return [t for t in tokens if t not in STOPWORDS and len(t) > 1]


def _hash_index(token: str, dim: int, salt: str = "") -> int:
    digest = hashlib.blake2b(f"{salt}{token}".encode("utf-8"), digest_size=8).digest()
    return int.from_bytes(digest, "big") % dim


def hashing_embedding(text: str, dim: int | None = None) -> list[float]:
    """Feature-hashed bag of words + bigrams, L2 normalised.

    This is a real lexical embedding (not random), so cosine similarity between
    two documents is meaningful. It is used when no embedding API is configured.
    """
    from app.core.config import settings

    dim = dim or settings.embedding_dim
    vec = [0.0] * dim
    tokens = tokenize(text)
    if not tokens:
        return vec
    for tok in tokens:
        vec[_hash_index(tok, dim, "u")] += 1.0
    for a, b in zip(tokens, tokens[1:]):
        vec[_hash_index(f"{a}_{b}", dim, "b")] += 0.5
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [round(v / norm, 6) for v in vec]


def _as_vector(value: object) -> list[float]:
    """Coerce a stored embedding into floats, tolerating JSON-encoded rows.

    Embeddings live in a JSON column, and some rows were written as a JSON
    string instead of a list. Iterating such a string fed characters to
    ``float('[')``, which raised inside matching and silently aborted a whole
    recalculation.
    """
    if value is None:
        return []
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except (TypeError, ValueError):
            return []
    if not isinstance(value, (list, tuple)):
        return []
    out: list[float] = []
    for item in value:
        try:
            out.append(float(item))
        except (TypeError, ValueError):
            return []
    return out


def cosine(a: Iterable[float] | None, b: Iterable[float] | None) -> float:
    va = _as_vector(a)
    vb = _as_vector(b)
    if not va or not vb or len(va) != len(vb):
        return 0.0
    dot = sum(x * y for x, y in zip(va, vb))
    na = math.sqrt(sum(x * x for x in va))
    nb = math.sqrt(sum(y * y for y in vb))
    if na == 0 or nb == 0:
        return 0.0
    return float(max(0.0, min(1.0, dot / (na * nb))))


def jaccard(a: Iterable[str], b: Iterable[str]) -> float:
    sa, sb = {str(x).lower() for x in a if x}, {str(x).lower() for x in b if x}
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


def keyword_overlap_score(candidate_text: str, target_text: str, max_terms: int = 40) -> float:
    """IDF-lite overlap: how much of the target's distinctive vocabulary is covered."""
    target_tokens = [t for t in tokenize(target_text) if len(t) > 3]
    if not target_tokens:
        return 0.0
    freq = Counter(target_tokens)
    terms = [t for t, _ in freq.most_common(max_terms)]
    cand = set(tokenize(candidate_text))
    if not cand:
        return 0.0
    hits = sum(1 for t in terms if t in cand)
    return hits / len(terms)


# --------------------------------------------------------------------------- #
# Domain extraction
# --------------------------------------------------------------------------- #
SENIORITY_PATTERNS = [
    ("intern", r"\b(intern|internship|trainee|apprentice)\b"),
    ("junior", r"\b(junior|entry[- ]level|fresher|graduate)\b"),
    ("mid", r"\b(mid[- ]level|associate|engineer ii|sde[- ]?2)\b"),
    ("senior", r"\b(senior|sr\.?|lead|staff|principal|architect|manager|head of|director|vp)\b"),
]

EMPLOYMENT_PATTERNS = [
    ("internship", r"\b(intern|internship)\b"),
    ("full_time", r"\b(full[- ]time|permanent)\b"),
    ("part_time", r"\b(part[- ]time)\b"),
    ("contract", r"\b(contract|contractor|freelance|temporary)\b"),
]


def detect_seniority(text: str) -> str:
    lowered = (text or "").lower()
    for label, pattern in SENIORITY_PATTERNS:
        if re.search(pattern, lowered):
            return label
    return "unspecified"


def detect_employment_type(text: str) -> str:
    lowered = (text or "").lower()
    for label, pattern in EMPLOYMENT_PATTERNS:
        if re.search(pattern, lowered):
            return label
    return ""


def is_remote(text: str) -> bool:
    return bool(re.search(r"\b(remote|work from home|wfh|distributed team|anywhere)\b", (text or "").lower()))


def location_match(preferred: list[str], job_location: str, job_remote: bool = False) -> float:
    """0..1 location compatibility."""
    if not preferred:
        return 0.6
    if job_remote and any("remote" in p.lower() for p in preferred):
        return 1.0
    loc = (job_location or "").lower()
    if not loc:
        return 0.5 if job_remote else 0.35
    for pref in preferred:
        p = pref.lower().strip()
        if not p:
            continue
        if p in loc or loc in p:
            return 1.0
        # city aliases
        aliases = {
            "bangalore": ["bengaluru", "blr"],
            "bengaluru": ["bangalore", "blr"],
            "hyderabad": ["hyd", "secunderabad"],
            "mumbai": ["bombay"],
            "delhi": ["new delhi", "ncr", "gurgaon", "gurugram", "noida"],
            "chennai": ["madras"],
            "pune": ["poona"],
        }
        for canon, alts in aliases.items():
            if p in (canon, *alts) and any(a in loc for a in (canon, *alts)):
                return 1.0
    if job_remote:
        return 0.75
    return 0.2
