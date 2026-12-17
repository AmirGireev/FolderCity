# FolderCity

FolderCity shows a code base as a 3D city: folders are platforms, files are buildings. Scan a folder or a public GitHub repo, look around, ask questions about the code and see risky spots in red.

**Live demo:** [Open FolderCity](https://folder-city-two.vercel.app/)

**Built with:** Next.js, Three.js, FastAPI, Python, PostgreSQL

## 1. Code as a 3D city

A code folder or GitHub repo becomes an interactive 3D city that you can explore.

<img src="media/foldercity-city.gif" alt="Orbiting the FolderCity 3D city" width="100%">

## 2. Imports and findings

FolderCity analyzes imports, API routes and database access with tree-sitter. The code is checked for lint and rule findings, and affected buildings are marked in the city.

<img src="media/foldercity-analysis.gif" alt="Import lines and findings shown in the FolderCity 3D city" width="100%">

## 3. AI assistant

An AI assistant based on embeddings and pgvector answers questions about the code.

<img src="media/foldercity-assistant.gif" alt="Asking the FolderCity AI assistant a question about the code" width="100%">

## Demo projects

[dvpwa](https://github.com/anxolerd/dvpwa) and [microblog](https://github.com/miguelgrinberg/microblog).
