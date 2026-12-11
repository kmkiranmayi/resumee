"""Curated technical skill taxonomy, aliases, and career role definitions."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Tuple

SKILL_CATEGORIES: List[str] = [
    "Programming languages",
    "Frontend development",
    "Backend development",
    "Databases",
    "Frameworks and libraries",
    "AI and machine learning",
    "Cloud and DevOps",
    "Developer tools",
    "Computer science fundamentals",
]

# Mapping: canonical skill -> (category, list of lowercase aliases/patterns)
# Short/ambiguous symbols like "C", "R", "Go" use specialized word-boundary matching in analyzer.py.
SKILL_TAXONOMY: Dict[str, Tuple[str, List[str]]] = {
    # 1. Programming languages
    "Python": ("Programming languages", ["python", "python3", "py"]),
    "Java": ("Programming languages", ["java", "jdk", "jvm"]),
    "JavaScript": ("Programming languages", ["javascript", "js", "ecmascript", "es6"]),
    "TypeScript": ("Programming languages", ["typescript", "ts"]),
    "C++": ("Programming languages", ["c++", "cpp"]),
    "C": ("Programming languages", ["c language", "c programming"]),
    "C#": ("Programming languages", ["c#", "csharp"]),
    "Go": ("Programming languages", ["golang", "go language"]),
    "Rust": ("Programming languages", ["rust", "rustlang"]),
    "SQL": ("Programming languages", ["sql", "t-sql", "pl/sql"]),
    "R": ("Programming languages", ["r programming", "r language", "rstudio"]),
    "PHP": ("Programming languages", ["php"]),
    "Kotlin": ("Programming languages", ["kotlin"]),
    "Swift": ("Programming languages", ["swift"]),
    "Bash / Shell": ("Programming languages", ["bash", "shell scripting", "powershell", "zsh"]),

    # 2. Frontend development
    "HTML5": ("Frontend development", ["html", "html5"]),
    "CSS3": ("Frontend development", ["css", "css3", "scss", "sass"]),
    "React": ("Frontend development", ["react", "reactjs", "react.js"]),
    "Next.js": ("Frontend development", ["next.js", "nextjs"]),
    "Angular": ("Frontend development", ["angular", "angularjs"]),
    "Vue.js": ("Frontend development", ["vue", "vue.js", "vuejs"]),
    "Tailwind CSS": ("Frontend development", ["tailwind", "tailwindcss", "tailwind css"]),
    "Bootstrap": ("Frontend development", ["bootstrap"]),
    "Redux": ("Frontend development", ["redux", "redux toolkit"]),
    "Responsive Design": ("Frontend development", ["responsive design", "responsive web", "media queries"]),

    # 3. Backend development
    "Node.js": ("Backend development", ["node.js", "nodejs", "node js"]),
    "Express.js": ("Backend development", ["express", "express.js", "expressjs"]),
    "Django": ("Backend development", ["django"]),
    "Flask": ("Backend development", ["flask"]),
    "FastAPI": ("Backend development", ["fastapi"]),
    "Spring Boot": ("Backend development", ["spring boot", "springboot", "spring framework", "spring mvc"]),
    "ASP.NET Core": ("Backend development", ["asp.net", ".net core", "dotnet"]),
    "REST APIs": ("Backend development", ["rest api", "restful", "rest apis", "restful api"]),
    "GraphQL": ("Backend development", ["graphql"]),
    "Microservices": ("Backend development", ["microservices", "microservice"]),
    "JWT / Auth": ("Backend development", ["jwt", "oauth", "oauth2", "authentication", "rbac"]),

    # 4. Databases
    "PostgreSQL": ("Databases", ["postgresql", "postgres"]),
    "MySQL": ("Databases", ["mysql"]),
    "SQLite": ("Databases", ["sqlite", "sqlite3"]),
    "MongoDB": ("Databases", ["mongodb", "mongo"]),
    "Redis": ("Databases", ["redis"]),
    "Firebase": ("Databases", ["firebase", "firestore"]),
    "Oracle DB": ("Databases", ["oracle db", "oracle database", "oracle sql"]),
    "DynamoDB": ("Databases", ["dynamodb"]),

    # 5. Frameworks and libraries
    "Pandas": ("Frameworks and libraries", ["pandas"]),
    "NumPy": ("Frameworks and libraries", ["numpy"]),
    "Matplotlib": ("Frameworks and libraries", ["matplotlib"]),
    "Seaborn": ("Frameworks and libraries", ["seaborn"]),
    "Plotly": ("Frameworks and libraries", ["plotly"]),
    "Streamlit": ("Frameworks and libraries", ["streamlit"]),
    "Selenium": ("Frameworks and libraries", ["selenium"]),
    "Playwright": ("Frameworks and libraries", ["playwright"]),
    "PyTest": ("Frameworks and libraries", ["pytest"]),
    "JUnit": ("Frameworks and libraries", ["junit"]),
    "Hibernate": ("Frameworks and libraries", ["hibernate", "jpa"]),
    "SQLAlchemy": ("Frameworks and libraries", ["sqlalchemy"]),
    "Pydantic": ("Frameworks and libraries", ["pydantic"]),

    # 6. AI and machine learning
    "Scikit-learn": ("AI and machine learning", ["scikit-learn", "sklearn"]),
    "TensorFlow": ("AI and machine learning", ["tensorflow", "tf"]),
    "PyTorch": ("AI and machine learning", ["pytorch", "torch"]),
    "Keras": ("AI and machine learning", ["keras"]),
    "XGBoost": ("AI and machine learning", ["xgboost"]),
    "NLP": ("AI and machine learning", ["nlp", "natural language processing", "spacy", "nltk", "transformers"]),
    "Computer Vision": ("AI and machine learning", ["computer vision", "opencv", "yolo"]),
    "LLMs / GenAI": ("AI and machine learning", ["llm", "llms", "generative ai", "langchain", "rag", "gemini", "openai"]),
    "Deep Learning": ("AI and machine learning", ["deep learning", "neural network", "cnn", "rnn", "lstm"]),
    "Machine Learning": ("AI and machine learning", ["machine learning", "supervised learning", "classification", "regression"]),
    "Data Analysis": ("AI and machine learning", ["data analysis", "exploratory data analysis", "eda", "data visualization", "power bi", "tableau", "excel"]),

    # 7. Cloud and DevOps
    "AWS": ("Cloud and DevOps", ["aws", "amazon web services", "ec2", "s3", "lambda"]),
    "Azure": ("Cloud and DevOps", ["azure", "microsoft azure"]),
    "Google Cloud (GCP)": ("Cloud and DevOps", ["gcp", "google cloud"]),
    "Docker": ("Cloud and DevOps", ["docker", "containerization"]),
    "Kubernetes": ("Cloud and DevOps", ["kubernetes", "k8s"]),
    "CI/CD": ("Cloud and DevOps", ["ci/cd", "github actions", "jenkins", "gitlab ci"]),
    "Terraform": ("Cloud and DevOps", ["terraform"]),
    "Linux": ("Cloud and DevOps", ["linux", "ubuntu", "centos"]),
    "Nginx": ("Cloud and DevOps", ["nginx"]),

    # 8. Developer tools
    "Git": ("Developer tools", ["git"]),
    "GitHub": ("Developer tools", ["github"]),
    "VS Code": ("Developer tools", ["vs code", "vscode", "visual studio code"]),
    "Postman": ("Developer tools", ["postman"]),
    "Jira": ("Developer tools", ["jira"]),
    "Jupyter": ("Developer tools", ["jupyter", "jupyter notebook", "google colab"]),
    "Maven / Gradle": ("Developer tools", ["maven", "gradle"]),
    "Figma": ("Developer tools", ["figma"]),

    # 9. Computer science fundamentals
    "Data Structures & Algorithms": (
        "Computer science fundamentals",
        ["data structures", "algorithms", "dsa", "leetcode"],
    ),
    "Object-Oriented Programming": (
        "Computer science fundamentals",
        ["oop", "object-oriented", "object oriented"],
    ),
    "DBMS": ("Computer science fundamentals", ["dbms", "database management", "normalization"]),
    "Operating Systems": ("Computer science fundamentals", ["operating systems", "os", "concurrency", "multithreading"]),
    "Computer Networks": ("Computer science fundamentals", ["computer networks", "tcp/ip", "http", "dns", "networking"]),
    "System Design": ("Computer science fundamentals", ["system design", "scalability", "caching", "load balancing"]),
    "Software Testing / QA": (
        "Computer science fundamentals",
        ["unit testing", "integration testing", "qa", "test automation", "tdd", "manual testing", "bug tracking"],
    ),
    "Cybersecurity Fundamentals": (
        "Computer science fundamentals",
        ["cybersecurity", "network security", "owasp", "penetration testing", "vulnerability", "siem", "wireshark", "nmap", "burp suite", "encryption"],
    ),
}

SKILL_DIFFICULTY: Dict[str, str] = {
    "HTML5": "Beginner-Friendly",
    "CSS3": "Beginner-Friendly",
    "Git": "Beginner-Friendly",
    "GitHub": "Beginner-Friendly",
    "SQL": "Beginner-Friendly",
    "SQLite": "Beginner-Friendly",
    "Postman": "Beginner-Friendly",
    "Python": "Beginner-Friendly",
    "Pandas": "Beginner-Friendly",
    "NumPy": "Beginner-Friendly",
    "Bootstrap": "Beginner-Friendly",
    "Linux": "Beginner-Friendly",
    "Flask": "Moderate",
    "Django": "Moderate",
    "FastAPI": "Moderate",
    "React": "Moderate",
    "JavaScript": "Moderate",
    "TypeScript": "Moderate",
    "Node.js": "Moderate",
    "Express.js": "Moderate",
    "PostgreSQL": "Moderate",
    "MySQL": "Moderate",
    "MongoDB": "Moderate",
    "Java": "Moderate",
    "Spring Boot": "Moderate",
    "Docker": "Moderate",
    "CI/CD": "Moderate",
    "REST APIs": "Moderate",
    "PyTest": "Moderate",
    "Selenium": "Moderate",
    "Playwright": "Moderate",
    "Scikit-learn": "Moderate",
    "Data Analysis": "Moderate",
    "Data Structures & Algorithms": "Moderate",
    "Object-Oriented Programming": "Beginner-Friendly",
    "Software Testing / QA": "Beginner-Friendly",
    "Cybersecurity Fundamentals": "Moderate",
    "Machine Learning": "Challenging",
    "Deep Learning": "Challenging",
    "PyTorch": "Challenging",
    "TensorFlow": "Challenging",
    "NLP": "Challenging",
    "LLMs / GenAI": "Challenging",
    "Kubernetes": "Challenging",
    "AWS": "Challenging",
    "Azure": "Challenging",
    "Google Cloud (GCP)": "Challenging",
    "System Design": "Challenging",
    "Microservices": "Challenging",
    "Terraform": "Challenging",
}


@dataclass(frozen=True)
class RoleDefinition:
    """Criteria and skill profile for a supported career role."""

    name: str
    required_skills: List[str]
    preferred_skills: List[str]
    ats_keywords: List[str]
    project_keywords: List[str]
    project_ideas: Dict[str, str]
    summary: str


CAREER_ROLES: Dict[str, RoleDefinition] = {
    "Python Developer": RoleDefinition(
        name="Python Developer",
        required_skills=["Python", "SQL", "Git", "REST APIs", "Object-Oriented Programming"],
        preferred_skills=["Django", "Flask", "FastAPI", "PostgreSQL", "PyTest", "Docker"],
        ats_keywords=["python", "api", "backend", "sql", "git", "pytest", "fastapi", "django", "orm"],
        project_keywords=["api", "backend", "automation", "cli", "scraper", "flask", "django", "fastapi"],
        project_ideas={
            "FastAPI": "Build a RESTful Task & Auth API using FastAPI, Pydantic, SQLite/PostgreSQL, and PyTest.",
            "PyTest": "Add automated unit & integration tests with >80% coverage to an existing Python project.",
            "Docker": "Containerize a Python web service with a multi-stage Dockerfile and docker-compose.",
            "PostgreSQL": "Migrate a local script or app to PostgreSQL using SQLAlchemy ORM and indexed queries.",
        },
        summary="Focuses on clean Python services, APIs, automation, data handling, and automated testing.",
    ),
    "Java Developer": RoleDefinition(
        name="Java Developer",
        required_skills=["Java", "Object-Oriented Programming", "SQL", "Git", "REST APIs"],
        preferred_skills=["Spring Boot", "Hibernate", "Maven / Gradle", "JUnit", "MySQL", "PostgreSQL", "Docker"],
        ats_keywords=["java", "spring boot", "oop", "microservices", "junit", "maven", "sql", "hibernate"],
        project_keywords=["spring", "java", "junit", "hibernate", "jdbc", "rest", "enterprise"],
        project_ideas={
            "Spring Boot": "Create a Spring Boot REST API with JPA/Hibernate, validation, and Swagger docs.",
            "JUnit": "Write JUnit 5 + Mockito service-layer tests for a Java backend module.",
            "MySQL": "Design a normalized relational schema with foreign keys and query optimization.",
        },
        summary="Builds reliable enterprise backends, APIs, and object-oriented systems with Java & Spring.",
    ),
    "Software Developer": RoleDefinition(
        name="Software Developer",
        required_skills=[
            "Data Structures & Algorithms",
            "Object-Oriented Programming",
            "Git",
            "SQL",
            "REST APIs",
        ],
        preferred_skills=["Python", "Java", "JavaScript", "Docker", "PyTest", "System Design", "CI/CD"],
        ats_keywords=["software", "algorithms", "data structures", "git", "testing", "debugging", "agile", "api"],
        project_keywords=["architecture", "full stack", "algorithm", "application", "testing", "performance"],
        project_ideas={
            "Data Structures & Algorithms": "Build a visual pathfinder or search index demonstrating graphs/tries.",
            "CI/CD": "Configure GitHub Actions to run linting and automated tests on every pull request.",
            "Docker": "Package a multi-component application with reproducible local container setup.",
        },
        summary="Generalist software engineering across algorithms, maintainable code, testing, and delivery.",
    ),
    "Frontend Developer": RoleDefinition(
        name="Frontend Developer",
        required_skills=["HTML5", "CSS3", "JavaScript", "React", "Responsive Design", "Git"],
        preferred_skills=["TypeScript", "Next.js", "Tailwind CSS", "Redux", "REST APIs", "Figma"],
        ats_keywords=["frontend", "ui", "ux", "react", "javascript", "typescript", "responsive", "accessibility", "dom"],
        project_keywords=["ui", "dashboard", "responsive", "react", "spa", "frontend", "interface"],
        project_ideas={
            "TypeScript": "Build a typed React + TypeScript dashboard consuming a public REST API.",
            "Tailwind CSS": "Create a responsive multi-view portfolio or e-commerce storefront with Tailwind.",
            "Next.js": "Develop an SSR/SSG web app with Next.js routing and dynamic metadata.",
        },
        summary="Crafts accessible, responsive, high-performance user interfaces and client-side web apps.",
    ),
    "Backend Developer": RoleDefinition(
        name="Backend Developer",
        required_skills=["REST APIs", "SQL", "Git", "JWT / Auth", "Databases"],
        preferred_skills=[
            "Python",
            "Node.js",
            "Java",
            "PostgreSQL",
            "MongoDB",
            "Redis",
            "Docker",
            "FastAPI",
            "Express.js",
            "Spring Boot",
            "System Design",
        ],
        ats_keywords=["backend", "api", "database", "authentication", "caching", "docker", "microservices", "scalability"],
        project_keywords=["api", "server", "database", "authentication", "backend", "queue", "cache"],
        project_ideas={
            "JWT / Auth": "Implement role-based access control (RBAC) with JWT refresh tokens and rate limiting.",
            "Redis": "Add Redis response caching and background job queuing to an API service.",
            "PostgreSQL": "Design transactional endpoints with connection pooling and indexed queries.",
        },
        summary="Designs server-side logic, secure APIs, databases, caching, and scalable service architecture.",
    ),
    "Full Stack Developer": RoleDefinition(
        name="Full Stack Developer",
        required_skills=["HTML5", "CSS3", "JavaScript", "React", "REST APIs", "SQL", "Git"],
        preferred_skills=[
            "TypeScript",
            "Node.js",
            "Express.js",
            "Python",
            "Django",
            "FastAPI",
            "PostgreSQL",
            "MongoDB",
            "Docker",
        ],
        ats_keywords=["full stack", "frontend", "backend", "react", "node", "sql", "api", "deployment"],
        project_keywords=["full stack", "frontend", "backend", "crud", "auth", "database", "deployed"],
        project_ideas={
            "Node.js": "Build an end-to-end React + Node/Express + PostgreSQL app with auth and deployment.",
            "TypeScript": "Share TypeScript API contracts across frontend and backend in one project.",
            "Docker": "Compose frontend, API, and database services with Docker Compose.",
        },
        summary="Delivers complete web applications spanning UI components, APIs, databases, and deployment.",
    ),
    "Web Developer": RoleDefinition(
        name="Web Developer",
        required_skills=["HTML5", "CSS3", "JavaScript", "Responsive Design", "Git"],
        preferred_skills=["React", "Bootstrap", "Tailwind CSS", "Node.js", "REST APIs", "MySQL", "PHP"],
        ats_keywords=["web", "html", "css", "javascript", "responsive", "seo", "cross-browser", "website"],
        project_keywords=["website", "web app", "landing page", "responsive", "cms", "form"],
        project_ideas={
            "REST APIs": "Integrate live third-party weather/news/finance APIs into an interactive web app.",
            "React": "Refactor a multi-page static website into reusable React components.",
            "Responsive Design": "Audit and fix Lighthouse performance, mobile responsiveness, and semantic HTML.",
        },
        summary="Builds websites and interactive browser experiences with modern web standards.",
    ),
    "Data Analyst": RoleDefinition(
        name="Data Analyst",
        required_skills=["SQL", "Python", "Pandas", "Data Analysis", "Excel" if False else "Matplotlib"],
        preferred_skills=["NumPy", "Seaborn", "Plotly", "PostgreSQL", "MySQL", "Streamlit", "Jupyter"],
        ats_keywords=["data analysis", "sql", "kpi", "dashboard", "excel", "tableau", "power bi", "eda", "reporting"],
        project_keywords=["analysis", "dashboard", "eda", "visualization", "metrics", "dataset", "insights"],
        project_ideas={
            "SQL": "Solve multi-table cohort, retention, and funnel queries on a public e-commerce dataset.",
            "Plotly": "Create an interactive KPI analytics dashboard with Streamlit and Plotly.",
            "Data Analysis": "Publish a structured EDA case study with data cleaning, hypothesis checks, and charts.",
        },
        summary="Transforms raw data into actionable insights through SQL, Python, EDA, and dashboards.",
    ),
    "Data Scientist": RoleDefinition(
        name="Data Scientist",
        required_skills=["Python", "SQL", "Pandas", "NumPy", "Scikit-learn", "Machine Learning"],
        preferred_skills=["Matplotlib", "Seaborn", "XGBoost", "Deep Learning", "NLP", "Jupyter", "Data Analysis"],
        ats_keywords=["data science", "machine learning", "statistics", "feature engineering", "modeling", "python", "sql"],
        project_keywords=["prediction", "model", "regression", "classification", "clustering", "feature", "cross-validation"],
        project_ideas={
            "Scikit-learn": "Build an end-to-end churn prediction pipeline with cross-validation and SHAP/feature importance.",
            "XGBoost": "Compare baseline linear models vs XGBoost on tabular data with clear precision/recall metrics.",
            "SQL": "Extract analytical features directly via SQL window functions before model training.",
        },
        summary="Applies statistics, feature engineering, and predictive modeling to solve business problems.",
    ),
    "AI/ML Engineer": RoleDefinition(
        name="AI/ML Engineer",
        required_skills=["Python", "Machine Learning", "Scikit-learn", "Deep Learning", "Git", "REST APIs"],
        preferred_skills=["PyTorch", "TensorFlow", "NLP", "Computer Vision", "LLMs / GenAI", "FastAPI", "Docker"],
        ats_keywords=["machine learning", "deep learning", "pytorch", "tensorflow", "mlops", "llm", "inference", "api"],
        project_keywords=["model", "inference", "pipeline", "neural", "nlp", "vision", "llm", "rag", "deployed"],
        project_ideas={
            "FastAPI": "Serve a trained ML model via FastAPI with input validation and latency logging.",
            "LLMs / GenAI": "Build a Retrieval-Augmented Generation (RAG) document Q&A prototype with evaluation cases.",
            "PyTorch": "Train and evaluate a custom PyTorch classifier with reproducible seed & metrics.",
        },
        summary="Builds, evaluates, and deploys machine learning, deep learning, and generative AI systems.",
    ),
    "Machine Learning Intern": RoleDefinition(
        name="Machine Learning Intern",
        required_skills=["Python", "Pandas", "NumPy", "Scikit-learn", "Machine Learning", "Git"],
        preferred_skills=["Matplotlib", "Jupyter", "PyTorch", "TensorFlow", "NLP", "SQL", "Data Analysis"],
        ats_keywords=["machine learning", "intern", "python", "pandas", "scikit-learn", "classification", "eda"],
        project_keywords=["classification", "regression", "dataset", "accuracy", "notebook", "model", "ml"],
        project_ideas={
            "Scikit-learn": "Complete 2 well-documented ML projects (tabular + text) with train/val/test splits.",
            "Git": "Host clean repositories with README architecture, setup steps, and evaluation plots.",
            "Python": "Package notebook experiments into modular Python scripts.",
        },
        summary="Entry-level ML track emphasizing Python fundamentals, classical ML pipelines, and clean experiments.",
    ),
    "QA Engineer": RoleDefinition(
        name="QA Engineer",
        required_skills=["Software Testing / QA", "Git", "SQL", "Postman", "REST APIs"],
        preferred_skills=["Python", "Java", "Selenium", "Playwright", "PyTest", "JUnit", "CI/CD", "Jira"],
        ats_keywords=["qa", "testing", "automation", "selenium", "playwright", "test cases", "regression", "api testing", "bug"],
        project_keywords=["test", "automation", "qa", "selenium", "playwright", "pytest", "validation"],
        project_ideas={
            "Playwright": "Automate a full E2E login/checkout/search test suite with Playwright and HTML reports.",
            "PyTest": "Write an automated REST API regression suite using PyTest + Requests.",
            "CI/CD": "Run automated test suites in GitHub Actions with failure screenshots/artifacts.",
        },
        summary="Ensures software reliability via test strategy, API verification, and automated E2E suites.",
    ),
    "Cloud Engineer": RoleDefinition(
        name="Cloud Engineer",
        required_skills=["Linux", "Docker", "Git", "CI/CD", "Computer Networks"],
        preferred_skills=["AWS", "Azure", "Google Cloud (GCP)", "Kubernetes", "Terraform", "Bash / Shell", "Python", "Nginx"],
        ats_keywords=["cloud", "aws", "docker", "kubernetes", "terraform", "ci/cd", "linux", "devops", "iac"],
        project_keywords=["deploy", "docker", "cloud", "aws", "ci/cd", "pipeline", "container", "terraform"],
        project_ideas={
            "Docker": "Containerize a multi-service app and automate build/test/push in GitHub Actions.",
            "Terraform": "Provision reproducible cloud storage, networking, and compute with Terraform scripts.",
            "Linux": "Write Bash health-check and automated log rotation/deployment scripts.",
        },
        summary="Automates infrastructure, CI/CD pipelines, containers, and resilient cloud deployments.",
    ),
    "Cybersecurity Analyst": RoleDefinition(
        name="Cybersecurity Analyst",
        required_skills=["Cybersecurity Fundamentals", "Computer Networks", "Linux", "Bash / Shell"],
        preferred_skills=["Python", "SQL", "Git", "Docker", "AWS", "JWT / Auth"],
        ats_keywords=["security", "vulnerability", "owasp", "siem", "wireshark", "nmap", "incident response", "networking"],
        project_keywords=["security", "vulnerability", "scanner", "audit", "owasp", "network", "encryption"],
        project_ideas={
            "Python": "Build a Python log analyzer or port/header security audit CLI tool.",
            "Cybersecurity Fundamentals": "Document an OWASP Top-10 vulnerability remediation lab on a sample app.",
            "Linux": "Practice Linux hardening, firewall rules (ufw/iptables), and SSH key auditing.",
        },
        summary="Protects systems and networks via vulnerability assessment, log monitoring, and secure design.",
    ),
}

# Handle Data Analyst required skills clean list without inline conditional quirk
CAREER_ROLES["Data Analyst"].required_skills[:] = [
    "SQL",
    "Python",
    "Pandas",
    "Data Analysis",
    "Matplotlib",
]
