# Mortgage AI — Start Guide

## What Is This?

A demo mortgage lending system with AI agents. It covers the full loan lifecycle — from a prospect asking "can I afford a house?" to an underwriter approving it and a CEO reviewing analytics. Five personas, each with their own dashboard and AI chat assistant.

---

## Step 1 — Start the Containers (Docker)

Open a terminal in the project root and run:

```powershell
docker compose --profile auth up -d
```

This starts:
- PostgreSQL (database)
- S4 (file storage)
- Keycloak (login/auth) on port 8080
- MCP Risk Server

Wait about 60 seconds for Keycloak to fully boot before logging in.

---

## Step 2 — Start the API Server

Open a new terminal, go to `packages/api`, and run:

```powershell
cd packages/api
uv run uvicorn src.main:app --reload --host 0.0.0.0 --port 8000
```

API will be available at: http://localhost:8000
API docs (Swagger): http://localhost:8000/docs

---

## Step 3 — Start the UI

Open another terminal, go to `packages/ui`, and run:

```powershell
cd packages/ui
npm run dev:vite
```

UI will be available at: http://localhost:3000

---

## Step 4 — Check AUTH Mode

Open `.env` in the project root.

**With real login (Keycloak running):**
```
AUTH_DISABLED=false
```

**Without login (dev shortcut, skip to any persona directly):**
```
AUTH_DISABLED=true
```

> If you change this value, restart the API server.

---

## Step 5 — Log In

Go to http://localhost:3000

You will be redirected to the Keycloak login screen. Use one of the persona accounts below.

---

## Persona Logins

| Persona | Email | Password | Dashboard URL |
|---|---|---|---|
| Borrower | `sarah.mitchell@example.com` | `demo` | http://localhost:3000/borrower |
| Loan Officer | `james.torres@example.com` | `demo` | http://localhost:3000/loan-officer |
| Loan Officer | `sarah.patel@example.com` | `demo` | http://localhost:3000/loan-officer |
| Loan Officer | `marcus.williams@example.com` | `demo` | http://localhost:3000/loan-officer |
| Underwriter | `maria.chen@example.com` | `demo` | http://localhost:3000/underwriter |
| CEO | `david.park@example.com` | `demo` | http://localhost:3000/ceo |
| Admin | `admin@example.com` | `admin` | http://localhost:8000/admin |

> The login form requires the full email (e.g. `sarah.mitchell@example.com`), not just the username.

> If `AUTH_DISABLED=true`, skip login entirely — just navigate directly to the URL above.

---

## What Each Persona Can Do

### Prospect (no login needed)
URL: http://localhost:3000

- Browse mortgage products (30-year fixed, FHA, VA, etc.)
- Use the affordability calculator
- Chat with the public AI assistant

**Try asking:** "What mortgage can I afford on an $80k salary with 10% down?"

---

### Borrower — sarah.mitchell
URL: http://localhost:3000/borrower

- Chat with the borrower AI assistant
- Check application status
- Upload documents (W-2, pay stubs, bank statements)
- Acknowledge disclosures
- Respond to conditions set by the underwriter

**Try asking:** "What's the status of my application?" or "I need to upload my W-2."

---

### Loan Officer — james.torres / sarah.patel / marcus.williams
URL: http://localhost:3000/loan-officer

- View full pipeline sorted by urgency score
- Click any application to see detail + timeline
- Draft borrower communications with AI help
- Search the compliance knowledge base
- Submit applications to underwriting

**Try asking:** "Give me a summary of my pipeline" or "Which applications need attention today?"

---

### Underwriter — maria.chen
URL: http://localhost:3000/underwriter

- Review queue of applications ready for underwriting
- Run compliance checks (ECOA, ATR/QM, TRID rules)
- Get AI-generated risk assessment
- Issue conditions (e.g. "need 2 more months of bank statements")
- Render final decision: approve / deny / conditional approval

**Try asking:** "Run a compliance check on application #1" or "What are the risk factors for this loan?"

---

### CEO — david.park
URL: http://localhost:3000/ceo

- Analytics dashboard: pipeline summary, denial trends, LO performance
- Model monitoring: AI latency, token usage, error rates
- Audit trail: tamper-evident log of every decision
- Chat assistant (SSNs and account numbers are automatically masked)

**Try asking:** "Show me denial trends this month" or "Which loan officer has the best approval rate?"

---

## Full Loan Flow (End-to-End Demo)

Walk through this sequence to see the full lifecycle:

1. **Prospect** — Go to http://localhost:3000, ask the chat about affordability
2. **Borrower** (sarah.mitchell) — Chat to submit an application and upload documents
3. **Loan Officer** (james.torres) — Review the pipeline, open the application, submit to underwriting
4. **Underwriter** (maria.chen) — Run compliance check, issue conditions or approve
5. **Borrower** (sarah.mitchell) — Respond to any conditions
6. **Underwriter** (maria.chen) — Clear conditions, render final decision
7. **CEO** (david.park) — View the audit trail and analytics on the closed loan

---

## Useful URLs

| What | URL |
|---|---|
| UI | http://localhost:3000 |
| API | http://localhost:8000 |
| API Docs (Swagger) | http://localhost:8000/docs |
| Admin Dashboard | http://localhost:8000/admin |
| Keycloak Admin | http://localhost:8080 (admin / admin) |

---

## Seed Demo Data (if dashboards are empty)

If you open the app and pipelines are blank, populate demo data:

```powershell
curl -X POST http://localhost:8000/api/admin/seed
```

Or open http://localhost:8000/docs, find `POST /api/admin/seed`, and click Execute.

---

## Stop Everything

```powershell
docker compose --profile auth down
```

Then close the API and UI terminal windows.
