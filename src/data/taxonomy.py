"""Canonical technology names, categories, and alias normalization.

The Stack Overflow survey answer strings are mostly clean ("Python", "Rust",
"PostgreSQL") but drift across years ("React.js" vs "React", "Node.js" vs "Node",
casing, ".NET" variants). We normalize raw strings to a single canonical label and
attach a category. Only technologies in CANON are tracked — anything else is dropped
so the ranking stays signal, not noise.

Categories: language | web | database | cloud | mlops | tool
"""
from __future__ import annotations

import re

# canonical name -> (category, [aliases as lowercase, punctuation-stripped])
CANON: dict[str, tuple[str, list[str]]] = {
    # ---- languages ----
    "Python": ("language", ["python"]),
    "JavaScript": ("language", ["javascript", "js"]),
    "TypeScript": ("language", ["typescript", "ts"]),
    "Rust": ("language", ["rust"]),
    "Go": ("language", ["go", "golang"]),
    "Java": ("language", ["java"]),
    "C#": ("language", ["c#", "csharp"]),
    "C++": ("language", ["c++", "cpp"]),
    "C": ("language", ["c"]),
    "Kotlin": ("language", ["kotlin"]),
    "Swift": ("language", ["swift"]),
    "PHP": ("language", ["php"]),
    "Ruby": ("language", ["ruby"]),
    "Scala": ("language", ["scala"]),
    "Dart": ("language", ["dart"]),
    "Elixir": ("language", ["elixir"]),
    "Zig": ("language", ["zig"]),
    "Julia": ("language", ["julia"]),
    "Haskell": ("language", ["haskell"]),
    "R": ("language", ["r"]),
    "Lua": ("language", ["lua"]),
    "Perl": ("language", ["perl"]),
    "SQL": ("language", ["sql"]),
    "Bash/Shell": ("language", ["bash/shell", "bash", "shell", "bash/shell/powershell", "powershell"]),
    "Clojure": ("language", ["clojure"]),
    "F#": ("language", ["f#", "fsharp"]),
    "Objective-C": ("language", ["objective-c", "objectivec"]),
    "Assembly": ("language", ["assembly"]),
    "Groovy": ("language", ["groovy"]),
    "Erlang": ("language", ["erlang"]),
    "Crystal": ("language", ["crystal"]),
    "Nim": ("language", ["nim"]),
    "Solidity": ("language", ["solidity"]),

    # ---- web / app frameworks ----
    "Node.js": ("web", ["nodejs", "node", "node.js"]),
    "React": ("web", ["react", "reactjs", "react.js"]),
    "Angular": ("web", ["angular", "angularjs", "angular.js", "angular2+"]),
    "Vue.js": ("web", ["vuejs", "vue", "vue.js"]),
    "Svelte": ("web", ["svelte"]),
    "Next.js": ("web", ["nextjs", "next.js"]),
    "Express": ("web", ["express", "express.js"]),
    "Django": ("web", ["django"]),
    "Flask": ("web", ["flask"]),
    "FastAPI": ("web", ["fastapi"]),
    "Spring": ("web", ["spring", "spring boot", "spring boot/spring"]),
    "ASP.NET": ("web", ["asp.net", "aspnet", "asp.net core", "asp.net core "]),
    "Laravel": ("web", ["laravel"]),
    "Ruby on Rails": ("web", ["ruby on rails", "rails"]),
    "jQuery": ("web", ["jquery"]),
    "Flutter": ("web", ["flutter"]),
    "React Native": ("web", ["react native"]),
    "Blazor": ("web", ["blazor"]),
    "Deno": ("web", ["deno"]),
    "Nuxt.js": ("web", ["nuxtjs", "nuxt.js", "nuxt"]),
    "Phoenix": ("web", ["phoenix"]),
    "htmx": ("web", ["htmx"]),
    "Symfony": ("web", ["symfony"]),

    # ---- databases ----
    "PostgreSQL": ("database", ["postgresql", "postgres"]),
    "MySQL": ("database", ["mysql"]),
    "SQLite": ("database", ["sqlite"]),
    "MongoDB": ("database", ["mongodb", "mongo"]),
    "Redis": ("database", ["redis"]),
    "Microsoft SQL Server": ("database", ["microsoft sql server", "sql server", "mssql"]),
    "MariaDB": ("database", ["mariadb"]),
    "Elasticsearch": ("database", ["elasticsearch"]),
    "Oracle": ("database", ["oracle"]),
    "DynamoDB": ("database", ["dynamodb"]),
    "Cassandra": ("database", ["cassandra"]),
    "Firebase": ("database", ["firebase", "firebase realtime database"]),
    "Supabase": ("database", ["supabase"]),
    "Snowflake": ("database", ["snowflake"]),
    "Cosmos DB": ("database", ["cosmos db", "cosmosdb"]),
    "Neo4j": ("database", ["neo4j"]),
    "ClickHouse": ("database", ["clickhouse"]),
    "DuckDB": ("database", ["duckdb"]),

    # ---- cloud / platforms ----
    "AWS": ("cloud", ["aws", "amazon web services"]),
    "Microsoft Azure": ("cloud", ["microsoft azure", "azure"]),
    "Google Cloud": ("cloud", ["google cloud", "google cloud platform", "gcp"]),
    "Vercel": ("cloud", ["vercel"]),
    "Netlify": ("cloud", ["netlify"]),
    "Heroku": ("cloud", ["heroku"]),
    "DigitalOcean": ("cloud", ["digitalocean", "digital ocean"]),
    "Cloudflare": ("cloud", ["cloudflare"]),
    "Fly.io": ("cloud", ["fly.io"]),

    # ---- mlops / data / infra frameworks ----
    "TensorFlow": ("mlops", ["tensorflow"]),
    "PyTorch": ("mlops", ["pytorch", "torch"]),
    "Keras": ("mlops", ["keras"]),
    "scikit-learn": ("mlops", ["scikit-learn", "sklearn"]),
    "Pandas": ("mlops", ["pandas"]),
    "NumPy": ("mlops", ["numpy"]),
    "Spark": ("mlops", ["spark", "apache spark"]),
    "Hugging Face Transformers": ("mlops", ["hugging face transformers", "transformers", "hugging face"]),
    "Apache Kafka": ("mlops", ["apache kafka", "kafka"]),
    "Airflow": ("mlops", ["airflow", "apache airflow"]),
    "LangChain": ("mlops", ["langchain"]),
    "OpenCV": ("mlops", ["opencv"]),
    "Ray": ("mlops", ["ray"]),

    # ---- tools / devops ----
    "Docker": ("tool", ["docker"]),
    "Kubernetes": ("tool", ["kubernetes", "k8s"]),
    "Git": ("tool", ["git"]),
    "Terraform": ("tool", ["terraform"]),
    "Ansible": ("tool", ["ansible"]),
    "npm": ("tool", ["npm"]),
    "Webpack": ("tool", ["webpack"]),
    "Vite": ("tool", ["vite"]),
    "Pulumi": ("tool", ["pulumi"]),
    "Podman": ("tool", ["podman"]),
    "GitHub Actions": ("tool", ["github actions"]),
    "Yarn": ("tool", ["yarn"]),
    "Homebrew": ("tool", ["homebrew"]),
    "Unity 3D": ("tool", ["unity 3d", "unity"]),
    "Unreal Engine": ("tool", ["unreal engine", "unreal"]),
}


def _norm(s: str) -> str:
    """Lowercase, strip whitespace, collapse internal spaces. Keep . # + / chars."""
    return re.sub(r"\s+", " ", s.strip().lower())


# build reverse alias -> canonical lookup
_ALIAS: dict[str, str] = {}
for _canon, (_cat, _aliases) in CANON.items():
    _ALIAS[_norm(_canon)] = _canon
    for _a in _aliases:
        _ALIAS[_norm(_a)] = _canon

CATEGORY = {name: cat for name, (cat, _a) in CANON.items()}
CATEGORIES = ["language", "web", "database", "cloud", "mlops", "tool"]


def canonicalize(raw: str) -> str | None:
    """Map a raw survey answer to a canonical tech name, or None if untracked."""
    if not raw:
        return None
    return _ALIAS.get(_norm(raw))


def category_of(name: str) -> str:
    return CATEGORY.get(name, "tool")
