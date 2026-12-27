---
description: Architecture, daily CI/CD pipeline, local execution (Windows/macOS), and security rules for 1Z0-830 Java SE 21 exam simulator.
---

# 1Z0-830 Java SE 21 Exam Simulator (`ocp830`) — Project Rules

## Current State & Deployment
- **Repo**: `https://github.com/LouisYouYou/ocp830`
- **Production URL**: `https://ocp830.vercel.app/`
- **CI/CD**: `.github/workflows/daily-exam.yml` runs daily at 06:00 Asia/Taipei (`cron: "0 22 * * *"`) and on push to `main` (Tavily search → Gemini generation → JDK 21 sandbox verification → `build_static.py` → Vercel production deploy).

## Key Files
- `generator.py`: Searches CodeRanch / selikoff.net / Medium via Tavily, extracts 1Z0-830 trends, generates 30 original questions via Gemini structured JSON schema.
- `verifier.py`: Compiles and runs each question's Java code against local/CI JDK 21 in a sandboxed process (15s timeout), feeds mismatches back to Gemini once, drops unverified items.
- `build_static.py`: Runs full pipeline and outputs static site to `public/` for Vercel.
- `server.py` + `static/index.html`: Local exam server on port `8830`.
- `seed_questions.json`: Fallback 15 JDK-21-verified questions.

## Cross-Platform Local Run (Windows & macOS)
1. Requires **Python 3.10+** and **JDK 21+** (`brew install openjdk@21` on macOS).
2. Copy `.env.example` to `.env` and fill `GEMINI_API_KEY` and `TAVILY_API_KEY` (optional `GEMINI_MODEL`).
3. **macOS / Linux**:
   ```bash
   python3 -m venv .venv && source .venv/bin/activate
   pip install -r requirements.txt
   python3 server.py
   ```
4. **Windows**: run `start.bat` or `.venv\Scripts\python server.py`.
5. Open `http://localhost:8830`.

## Guardrails
- **NEVER** commit `.env`, `.venv/`, `data/`, or `public/`.
- **NEVER** scrape braindump/leaked exam sites; keep Tavily domain filters restricted to legitimate study sources.
- Verify Actions status with `gh run list -R LouisYouYou/ocp830 --limit 5` after pushing changes to `generator.py`, `verifier.py`, or `build_static.py`.
