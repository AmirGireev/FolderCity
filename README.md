# FolderCity

FolderCity shows a code base as a 3D city: folders are platforms, files are buildings. Scan a folder or a public GitHub repo, look around, ask questions about the code and see risky spots in red.

**Live demo:** _add your link here_

## Run it

Copy `.env.example` to `.env` (add your `LLM_API_KEY` for the AI chat), then:

```bash
docker compose up --build
```

Open http://localhost:3000.

## Tests

```bash
cd backend && pip install -r requirements-dev.txt && pytest
cd frontend && npm install && npm test
```

## What it can and cannot do

- It reads code as text and never runs it. It finds common security problems (SQL from text, hard-coded secrets, unsafe `eval`, missing escaping and more). These are hints, not proof.
- It does not find logic bugs and does not fix code.
- The chat found the right file for 10 of 10 test questions (`cd backend && py -m app.ai.evaluate`). That is a small test.


## Demo projects (MIT license)

[dvpwa](https://github.com/anxolerd/dvpwa) and [microblog](https://github.com/miguelgrinberg/microblog).
