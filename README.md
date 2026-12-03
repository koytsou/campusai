# CampusAI — AI Student Support Platform

![FastAPI](https://img.shields.io/badge/FastAPI-0.128-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-16-000000?style=for-the-badge&logo=nextdotjs&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-5-3178C6?style=for-the-badge&logo=typescript&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16%20%2B%20pgvector-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)
![OpenAI](https://img.shields.io/badge/OpenAI-RAG%20%2B%20LLM-412991?style=for-the-badge&logo=openai&logoColor=white)
![Status](https://img.shields.io/badge/Status-BSc%20Thesis%20(85%2F100)-4c1?style=for-the-badge)

CampusAI is a full stack platform that helps university students with their studies. An AI assistant answers questions about courses, ECTS, prerequisites and study programmes using **Retrieval-Augmented Generation (RAG)** over the university's own documents, so answers are grounded in real academic material instead of the model's general knowledge. The platform also tracks progress, recommends next courses and career paths, and generates **personalised revision quizzes** that target each student's weak topics.

Built as my BSc (Hons) Computer Science thesis at the University of East London / Metropolitan College (2026).

---

## ✨ Features

**For students**
- 💬 **AI study assistant** with RAG: answers come from course material and syllabi, with the source documents shown
- 🛡 **Hallucination control**: strict prompts and a `NO_INFO` rule, so the assistant says it does not know instead of inventing answers
- 🧠 **Intent detection** (with Greek text normalisation) and deterministic answers for progress, prerequisites, attempts and study plans, no LLM call needed
- 📝 **Quiz generation** per course with `easy / medium / hard / auto` difficulty; `auto` adapts to past attempts and prerequisite grades
- 🔁 **Revision quizzes** built from the topics the student got wrong (score < 60%)
- 📊 **Dashboard** with ECTS, GPA, programme completion and weak topics
- 🎯 **Course and career recommendations** based on enrolments, grades and a skill profile
- 📄 **Document upload & chat**: ask questions about your own PDF, PPTX or TXT files

**For administrators**
- 🏫 Manage universities, departments, programmes, courses and prerequisites (with a prerequisite graph view)
- 📚 Upload course material, which is automatically extracted, chunked and embedded
- 👥 Manage users and roles

---

## 🛠 Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python, FastAPI, SQLAlchemy 2, Alembic, Pydantic |
| AI | OpenAI API: `text-embedding-3-small` embeddings, `gpt-4o-mini` chat |
| Database | PostgreSQL 16 with **pgvector** (cosine similarity search) |
| Frontend | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS 4 |
| State & data | Zustand, TanStack React Query |
| Auth | JWT access tokens, rotating refresh tokens, role-based access control |
| Testing | pytest |
| Infrastructure | Docker Compose (database) |

---

## 🏛 Architecture

![Architecture](docs/images/arch.png)

```
Next.js client  ──REST──▶  FastAPI routers  ──▶  domain services  ──▶  PostgreSQL + pgvector
 (React Query,              (auth, chat, quiz,     (chat, materials,
  Zustand)                   courses, admin...)     career, skills)  ──▶  OpenAI API
```

### RAG pipeline

![RAG pipeline](docs/images/rag.png)

1. **Upload**: an admin uploads course material (PDF, PPTX, TXT)
2. **Extract**: text is extracted with `pypdf` / `python-pptx`
3. **Chunk**: text is split into 900-character chunks with a 120-character overlap
4. **Embed**: each chunk gets a 1536-dimension OpenAI embedding, stored in pgvector
5. **Retrieve**: the student's question is embedded and the closest chunks are found with cosine distance, filtered by course, programme and department
6. **Answer**: the LLM answers only from the retrieved context, adding the student's progress, eligibility and weak topics, and returns the sources

### Request flow

![Sequence diagram](docs/images/seq.png)

---

## 📈 Evaluation

Results from the thesis evaluation:

| Metric | Result |
|---|---|
| Relevant chatbot answers | **27/30 (90%)** |
| Hallucination rate | **2/30 (6.7%)** |
| Quizzes generated as valid JSON | **19/20 (95%)** |
| Revision quizzes targeting real weak topics | **13/15 (86.7%)** |
| Average chatbot response time | **2.1 s** |
| Unit tests passing | **20/20 (100%)** |

---

## 📁 Project Structure

```
campusai/
├── apps/
│   ├── backend/
│   │   ├── app/
│   │   │   ├── core/          # config, DB session, JWT/security, RBAC, OpenAI clients
│   │   │   ├── models/        # SQLAlchemy models (users, courses, documents, quizzes, skills...)
│   │   │   ├── routers/       # REST endpoints (auth, chat, quiz, courses, programs, admin...)
│   │   │   ├── schemas/       # Pydantic request/response models
│   │   │   └── services/      # chat (intents, RAG, LLM), materials, career, skills
│   │   ├── alembic/           # database migrations
│   │   ├── scripts/           # seed data
│   │   └── tests/             # pytest unit tests
│   └── frontend/
│       ├── app/
│       │   ├── (public)/login
│       │   └── (protected)/   # dashboard, chat, courses, quiz, career, programs, admin
│       └── src/
│           ├── components/    # chat UI, shared components
│           └── lib/           # API client, auth store, React Query provider
├── docs/                      # diagrams, poster, database schema
└── docker-compose.yml         # PostgreSQL + pgvector
```

---

## 🔐 Authentication & Security

- Passwords hashed with PBKDF2 (passlib)
- Short-lived JWT access tokens that carry the user's role
- Refresh tokens stored **hashed**, with expiry, revocation and rotation on `/auth/refresh`
- `require_role` dependency protects admin endpoints; extra ownership checks on programme data
- LLM output for quizzes is validated as JSON before it is saved

---

## 🚀 Getting Started

**Requirements:** Python 3.11+, Node.js 20+, Docker, an OpenAI API key.

### 1. Database

```bash
docker compose up -d
```

This starts PostgreSQL 16 with pgvector on `localhost:5432` (user, password and database: `campusai`).

### 2. Backend

```bash
cd apps/backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env             # then add your OpenAI API key
alembic upgrade head             # create the tables
uvicorn app.main:app --reload    # http://localhost:8000/docs
```

The full schema is also available in [`docs/schema.sql`](docs/schema.sql).

### 3. Frontend

```bash
cd apps/frontend
npm install
cp .env.example .env.local
npm run dev                      # http://localhost:3000
```

### 4. Tests

```bash
cd apps/backend
pytest
```

---

## 🔭 Future Improvements

- Use the refresh token flow in the frontend and store tokens in HttpOnly cookies
- Rate limiting, structured logging and monitoring
- Approximate nearest neighbour (HNSW) index for faster vector search at scale
- Background jobs for document processing
- Split the large chat and recommendation routers into smaller services

---

## 🎓 Academic Context

BSc (Hons) Computer Science thesis, University of East London in partnership with Metropolitan College, Athens (2026). Graded **85/100**. The project poster is available in [`docs/CampusAI_Poster.pdf`](docs/CampusAI_Poster.pdf).

## 👤 Author

**Giorgos Koutsogiannopoulos** · [GitHub](https://github.com/koytsou) · [LinkedIn](https://www.linkedin.com/in/giorgoskoytso)
