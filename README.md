# FolderCity

FolderCity shows a code base as a 3D city: **folders are platforms, files are buildings.** You can scan a folder or a public GitHub repo, look around, ask questions about the code and see where the risky spots are.

> **Live demo:** _add the link of your Vercel site here_
>
> _Add a screenshot or GIF of the city here (for example `docs/screenshot.png`)._

## What you can do

- **Walk through the city.** Bigger files are taller, folders are nested platforms, far folders merge into blocks so large repos stay readable.
- **Read the code.** Click a building to see the file with syntax colors, jump to functions, or open it in fullscreen.
- **Ask the assistant.** Questions like "Where is the email validated?" are answered with references to real files and lines.
- **See the architecture.** Switch on layers for API routes, databases, external services, servers and the presumed data paths.
- **Find risky code.** A findings layer marks files with security problems in red. It combines a linter with own rules.
- **Try it without uploading anything.** Two demo projects open with one click.

## How it is built

```mermaid
flowchart LR
    Browser["Browser<br/>Next.js, React Three Fiber"] -- "scan result" --> API["FastAPI backend"]
    Browser -- "static JSON" --> Demos["Demo cities<br/>frontend/public/demos"]
    API --> Layout["City layout<br/>(squarified treemap)"]
    API --> Analysis["Deterministic analysis<br/>tree-sitter, import graph, rules, Ruff"]
    API --> AI["AI layer<br/>embeddings + Gemini"]
    AI --> DB[("PostgreSQL + pgvector")]
    Analysis -. "reads only results" .-> AI
```

- **One shared data model (`CityModel`).** The JSON schema in `schema/` is the source of truth for the backend (Pydantic) and the frontend (TypeScript). The demos use the same JSON.
- **Analysis and AI are strictly separate.** The code in `backend/app/analysis` never imports from `backend/app/ai`, and a test checks it.
- **Foreign code is never executed.** Uploaded or cloned repos are only read as text and analysed statically.
- **Complex layers are off by default.** You switch them on yourself.

## Run it locally

You need Docker. Copy `.env.example` to `.env` and add your own `LLM_API_KEY` if you want the assistant to answer with an AI model (without it, search still works).

```bash
docker compose up --build
```

- Frontend: http://localhost:3000
- Backend health check: http://localhost:8000/health

Tests:

```bash
cd backend && pip install -r requirements-dev.txt && pytest
cd frontend && npm install && npm test
```

## How good is it?

- **Assistant:** 10 of 10 test questions find the right file (`cd backend && py -m app.ai.evaluate`). That is a small test on a small repo, not a general promise.
- **Findings:** 76 test cases (vulnerable code and safe code) run in `backend/tests/test_detection_quality.py`. Besides that, the findings were checked by hand on public repos (Express, Flask, Fastify, Django, pydantic and others) to remove false alarms. In those clean repos only low-priority findings remain, which are not colored red.

## What it can and cannot do

**It can**
- Scan folders (in your browser) and public GitHub repos up to 600 files.
- Read Python, JavaScript, TypeScript, C#, Java, C and C++ structure (functions, classes, imports).
- Find API routes, databases, external services and containers with simple rules.
- Find common security problems: SQL built from text, hard-coded secrets, unsafe `eval`/`exec`/`pickle`/`yaml`, missing escaping in templates, request data that reaches files, web addresses, commands or HTML (in Python and JavaScript, inside one function or file).

**It cannot**
- Find logic bugs such as broken access control or business-logic mistakes.
- Follow data across many files. The data-flow rules work inside one function (Python) or one file (JavaScript).
- Prove that something is a bug. Findings are hints from a linter and simple rules.
- Fix code. It only shows problems, it never changes your files.
- Replace a security review.

The architecture layers and data paths are presumptions based on patterns, not a real trace of the running system.

## Deploy

See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md): frontend on Vercel, backend on Render (Docker), database on Neon.

## Demo projects

The demo cities were built from these public projects, both under the MIT license:

- [dvpwa](https://github.com/anxolerd/dvpwa) by Oleksandr Kovalchuk (an intentionally insecure web app)
- [microblog](https://github.com/miguelgrinberg/microblog) by Miguel Grinberg

Rebuild them with `cd backend && py scripts/make_demos.py <folder with checkouts>`.
