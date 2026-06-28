"""JD-derived constants for the Senior AI Engineer — Founding Team role at Redrob AI.

Single source of truth for everything the JD encodes:
- core/nice-to-have skill vocabularies (with synonyms)
- title allow- and deny-lists (deny is the trap-decoy guard)
- preferred locations
- experience window
- industry and career-pattern preferences
"""

# ---------------------------------------------------------------------------
# Skills — "Things you absolutely need" from the JD
# ---------------------------------------------------------------------------
# Each entry: canonical key -> set of lowercased synonyms/tokens to match against
# skill names, summary, and career descriptions.

CORE_SKILLS = {
    "embeddings_retrieval": {
        "embeddings", "embedding", "sentence-transformers", "sentence transformers",
        "sbert", "bge", "e5", "openai embeddings", "text-embedding", "dense retrieval",
        "semantic search", "semantic retrieval",
    },
    "vector_db": {
        "pinecone", "weaviate", "qdrant", "milvus", "opensearch", "elasticsearch",
        "elastic search", "faiss", "vector db", "vector database", "vector search",
        "hybrid search", "hybrid retrieval", "annoy", "hnsw",
    },
    "python": {"python", "python3", "py"},
    "ranking_search": {
        "ranking", "ranker", "search", "recsys", "recommendation", "recommender",
        "information retrieval", "ir", "learning to rank", "ltr", "bm25",
        "personalization", "matching",
    },
    "evaluation": {
        "ndcg", "mrr", "map@k", "mean average precision", "recall@k", "precision@k",
        "a/b test", "ab test", "a/b testing", "ab testing", "offline evaluation",
        "online evaluation", "eval framework", "evaluation framework", "experimentation",
    },
}

# ---------------------------------------------------------------------------
# Skills — "Things we'd like you to have"
# ---------------------------------------------------------------------------
NICE_SKILLS = {
    "llm_finetune": {
        "lora", "qlora", "peft", "fine-tuning", "fine tuning", "finetuning",
        "instruction tuning", "rlhf", "dpo", "supervised fine-tuning", "sft",
    },
    "ltr_models": {
        "xgboost", "lightgbm", "catboost", "gradient boosting", "neural ranking",
        "listnet", "lambdamart", "lambda mart",
    },
    "hrtech": {
        "hr-tech", "hrtech", "recruiting", "talent", "ats", "marketplace",
        "two-sided market", "matching platform",
    },
    "distributed": {
        "distributed", "spark", "ray", "kubernetes", "k8s", "triton",
        "tensorrt", "onnx", "inference optimization", "model serving", "scaling",
    },
    "oss": {"open source", "open-source", "oss", "github", "contributor", "maintainer"},
    "llm_general": {
        "llm", "large language model", "transformer", "huggingface", "hugging face",
        "langchain", "llamaindex", "rag", "retrieval augmented generation",
    },
}

# Flattened lookup for the coarse TF-IDF / BM25 vocabulary
ALL_KEYWORDS = set()
for group in (CORE_SKILLS, NICE_SKILLS):
    for terms in group.values():
        ALL_KEYWORDS.update(terms)

# ---------------------------------------------------------------------------
# Titles
# ---------------------------------------------------------------------------
# Lowercased substring tokens. A title matches if any token is in the title text.

TITLE_ALLOW = {
    "ml engineer", "machine learning engineer", "ai engineer",
    "applied scientist", "applied ml", "applied ai",
    "data scientist", "research engineer", "research scientist",
    "nlp engineer", "ir engineer", "search engineer", "search & ranking",
    "ranking engineer", "recommendation engineer", "recommendations engineer",
    "ml platform", "ml infra", "ml infrastructure", "ai infrastructure",
    "staff engineer", "principal engineer", "senior engineer",
    "software engineer, ml", "software engineer - ml", "swe, ml",
    "data engineer",
    "backend engineer",
}

# Active negative signal — these titles appear as top picks in sample_submission.csv
# precisely because they're decoys (perfect-on-paper but off-track).
TITLE_DENY = {
    "hr manager", "human resources", "recruiter",
    "accountant", "accounts", "finance manager", "audit",
    "graphic designer", "ui designer", "ux designer", "visual designer",
    "civil engineer", "mechanical engineer", "electrical engineer",
    "chemical engineer", "structural engineer",
    "sales executive", "sales manager", "business development",
    "marketing manager", "content writer", "copywriter", "seo",
    "project manager", "program manager", "scrum master",
    "operations manager", "operations executive", "supply chain",
    "teacher", "professor", "lecturer",
    "doctor", "nurse", "pharmacist",
    "lawyer", "advocate", "paralegal",
    "chef", "waiter", "cashier", "retail",
    "customer support", "customer service", "call center",
    "executive assistant", "secretary", "office administrator",
}

# ---------------------------------------------------------------------------
# Geography
# ---------------------------------------------------------------------------
PREFERRED_COUNTRY = "india"

LOCATION_TIER_1 = {"pune", "noida"}                    # explicit JD preference
LOCATION_TIER_2 = {"hyderabad", "mumbai", "delhi",     # "welcome to apply"
                   "delhi ncr", "gurgaon", "gurugram", "new delhi"}
LOCATION_TIER_3 = {"bangalore", "bengaluru", "chennai", # other tier-1 Indian metros
                   "kolkata", "ahmedabad"}

# ---------------------------------------------------------------------------
# Experience
# ---------------------------------------------------------------------------
EXPERIENCE_PEAK = (5.0, 9.0)        # full credit inside this band
EXPERIENCE_SOFT = (3.0, 12.0)       # linear falloff to zero outside this band

NOTICE_PERIOD_SWEET = 30            # days; JD says <30 preferred
NOTICE_PERIOD_HARD_CAP = 90         # days; beyond this the bar gets much higher

# ---------------------------------------------------------------------------
# Industry / company patterns
# ---------------------------------------------------------------------------
# Lowercased substring tokens.
PRODUCT_INDUSTRY_HINTS = {
    "saas", "product", "ai", "ml", "software product",
    "fintech", "e-commerce", "ecommerce", "edtech", "healthtech",
    "internet", "consumer internet", "platform", "marketplace",
    "hr-tech", "hrtech", "recruiting", "talent",
}

SERVICES_PENALTY_COMPANIES = {
    "tcs", "tata consultancy", "infosys", "wipro", "accenture",
    "cognizant", "capgemini", "tech mahindra", "hcl", "mindtree",
    "ltimindtree", "lti", "mphasis", "deloitte", "kpmg", "ey", "pwc",
}

# ---------------------------------------------------------------------------
# Disqualifier hints (from JD's explicit "we will not move forward")
# ---------------------------------------------------------------------------
PURE_RESEARCH_HINTS = {
    "phd student", "postdoc", "research fellow", "academic researcher",
    "research assistant", "graduate researcher",
}
