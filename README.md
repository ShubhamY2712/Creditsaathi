# CreditSaathi — Prototype Build Guide

**Fair credit for every Indian.** CreditSaathi is an AI credit-scoring prototype that shows, one applicant at a time, where it decides better than traditional bureau-score lending. It is the final-year project of Shubham Nitin Yawalkar, Greeshma Wasnik, Sukhada Patidar and Samarth Jadhav (B.Tech AI & Data Science, Ajeenkya DY Patil University), guided by Dr. Dipika Birari.

This README is the **build guide for the team**. Read it top to bottom once, then use the section for your part.

| Part | Folder | Status | Owner |
|---|---|---|---|
| ML model (CreditSaathi Risk Model v1.0) | `ml/` | ✅ Done | Shubham |
| Backend (FastAPI) | `backend/` | ✅ Done | Team |
| Frontend (Next.js) | `frontend/` | ✅ Done | Team |
| Data | `data/` | Raw CSV not in Git (Kaggle licence) | — |

**Contents**
1. [What we are building](#1-what-we-are-building)
2. [Rules for the whole prototype](#2-rules-for-the-whole-prototype)
3. [Tech stack](#3-tech-stack)
4. [How the parts connect](#4-how-the-parts-connect)
5. [What we ask the applicant (the form)](#5-what-we-ask-the-applicant-the-form)
6. [Backend guide](#6-backend-guide)
7. [Frontend guide](#7-frontend-guide)
8. [Design system (fonts, colours, components)](#8-design-system)
9. [Running it on the laptop](#9-running-it-on-the-laptop)
10. [Testing and the "done" checklist](#10-testing-and-the-done-checklist)
11. [Prompts to give ChatGPT / Cursor / Copilot](#11-prompts-for-chatgpt-cursor-copilot)
12. [Panel demo script](#12-panel-demo-script)

---

## 1. What we are building

A small web app used **only by our team and the panel**. Someone types in an applicant's details from their own credit report and loan quote. The app shows two decisions side by side:

- **Traditional** — a normal bank rule (bureau score cut-off).
- **CreditSaathi** — our ML model's score (300–900) and decision.

Each decision comes with a plain-language **"why"** note. Across all entered applicants, the app shows totals ("Traditional approved 6 of 20, CreditSaathi 14 of 20"), a fairness check by group, and a transfer-learning view for self-employed applicants.

**The six features**

| # | Feature | Page | What it does |
|---|---|---|---|
| 1 | Enter applicant | `/` | 4-step form (applicant, loan, KYC, credit history) |
| 2 | Score comparison with "why" | `/applicants/[id]` | Traditional vs CreditSaathi for one applicant, each with a reason note |
| 3 | Saved applicants | `/applicants` | List of everyone entered, with both decisions; open, edit, delete |
| 4 | Overview | `/overview` | Totals: approved by each system, applicants with no credit history, and who CreditSaathi approved but Traditional declined |
| 5 | Fairness audit | `/fairness` | The same totals split by group, with a click-through to each applicant |
| 6 | Transfer learning | `/transfer` | Self-employed applicants only: Traditional vs "CreditSaathi trained on 500 self-employed records" vs "CreditSaathi with transfer" |

**Not in scope** (do not build): login or roles, borrower portal, admin, CSV upload, Account Aggregator consent, loan lifecycle, notifications, PDF export, Hindi/Marathi, dark mode.

## 2. Rules for the whole prototype

1. **Its only purpose** is to show that CreditSaathi decides better than traditional lending, applicant by applicant.
2. **Every number on screen comes only from applicants entered in the app.** Never show dataset statistics.
3. **No hardcoded scores.** Every score is computed by the model when the applicant is saved or edited. Two different applicants must get two different scores.
4. **Age, state, gender and homemaker are used only for the fairness audit**, never by the model. The bureau score is used only by the Traditional rule.
5. **No login.** Enter real people's details only with their consent.
6. **Vehicle loans only.** The model learned from two-wheeler loans: 98% were between ₹26,529 and ₹95,391. The scorer still returns its out-of-range `warnings` in the API, but the app does not show them (Shubham's decision, 30 Nov 2026). Above about ₹1 lakh the score stops changing; say so if the panel asks.
7. **Must run fully on the laptop without internet** (projector demo).
8. **Never re-implement the ML logic.** The backend calls `ml/artifacts/scorer.py`; thresholds, cut-offs and file names come from `ml/artifacts/config.json`.

## 3. Tech stack

All choices below are approved. Don't swap them without asking Shubham.

| Layer | Use | Why |
|---|---|---|
| Frontend | **Next.js 16.4** (App Router, **TypeScript**), version 16.4.5 or later | One framework for pages and routing |
| Styling | **Tailwind CSS** + **shadcn/ui** components | Fast, consistent UI; we own the component code |
| Font | **IBM Plex Sans** via `@fontsource/ibm-plex-sans` (self-hosted) | Clear bank-like look, good ₹ sign; works offline |
| Forms | **React Hook Form** + **Zod** | Step-by-step form with validation |
| Data fetching | **TanStack Query** | Caching and refresh after save/edit/delete |
| API types | **openapi-typescript** (generated from FastAPI's `/openapi.json`) | Frontend types always match the backend |
| Backend | **FastAPI** on **Python 3.12**, **Pydantic v2**, **SQLModel** | Python, so it can call the ML scorer directly |
| Model runtime | `xgboost-cpu`, `numpy`, `pandas` (see `ml/requirements.txt`) | Same versions the model was trained with |
| Database | **SQLite** file on the laptop | No server needed; works offline |
| Optional online copy | Vercel (frontend) + Postgres on Supabase free tier | Only if we decide to deploy; the laptop is the main demo |
| Tests | **pytest** (backend), **Playwright** (frontend end-to-end) | |
| Code | This one GitHub repo: `frontend/`, `backend/`, `ml/` | |

## 4. How the parts connect

```
 Browser (Next.js, localhost:3000)
   │  form values (JSON)                     ▲ applicant record with both decisions + why notes
   ▼                                         │
 FastAPI backend (localhost:8000) ───────────┘
   │ 1. validate input (Pydantic)
   │ 2. result = Scorer().score(form)   ← ml/artifacts/scorer.py (loads the 3 model files once at startup)
   │ 3. save inputs + results in SQLite (table: applicants)
   ▼
 SQLite file  backend/creditsaathi.db
```

The ML team's contract is fully described in [`ml/README.md`](ml/README.md). Results and limits of the model are in [`ml/reports/MODEL_CARD.md`](ml/reports/MODEL_CARD.md).

**Repo layout to follow**

```
creditsaathi/
├── frontend/                 Next.js app
│   ├── app/                  pages: /, /applicants, /applicants/[id], /overview, /fairness, /transfer
│   ├── components/           ApplicantForm, DecisionCard, WhyNote, ApplicantTable, CountTable, GroupDrilldown, TransferRow
│   ├── lib/api.ts            fetch helpers + generated types
│   └── tests/                Playwright tests
├── backend/
│   ├── app/main.py           FastAPI app, CORS, startup (load Scorer once)
│   ├── app/db.py             SQLite engine + session
│   ├── app/models.py         Applicant table (SQLModel)
│   ├── app/schemas.py        request/response models (Pydantic)
│   ├── app/routes/           applicants.py, summaries.py (overview, fairness, transfer), meta.py
│   ├── app/groups.py         age group, fairness-group logic (audit only)
│   ├── requirements.txt
│   └── tests/                pytest
├── ml/                       done — do not change without Shubham
└── data/                     how to get the L&T data (CSV not in Git)
```

## 5. What we ask the applicant (the form)

**As built (30 Nov 2026).** The form now reads like a real loan application. Field names and checks live in `backend/app/schemas.py` (API) and `frontend/components/ApplicantForm.tsx` (form); loan types, occupations and documents are listed in `backend/app/application.py` and mirrored in `frontend/lib/application.ts`. `GET /meta/fields` still returns `ml/artifacts/features.json`, the model's own inputs.

**Step 1 — Applicant and income:** full name, date of birth, state, gender, homemaker (these four are fairness-audit only), occupation (9 options, mapped to the model's Salaried / Self-employed / Not stated), employer or business name, years in this work, monthly take-home income.

**Step 2 — Loan:** loan type (two-wheeler, car, used vehicle, home, loan against property, gold, consumer durable, personal, education, business), what it is for, amount, the security for the loan and its value, and tenure in months. The applicant does not choose the interest rate or the EMI: the rate is set from the loan type, the security and the CIBIL score (co-applicant's score if the applicant has none), and the EMI follows from amount, rate and tenure. The form shows rate, EMI, loan-to-value and EMIs as a share of income as you type.

| Loan type | Security taken | Max loan-to-value | Rate (% a year) | Tenure (months) |
|---|---|---|---|---|
| Two-wheeler | the vehicle | 95% | 9.5–24 | 12–60 |
| Car | the car | 100% of on-road price | 7.45–14 | 12–96 |
| Used vehicle | the vehicle | 80% of valuation | 10.6–18 | 12–60 |
| Home | the home | 90% up to ₹30 lakh, 80% to ₹75 lakh, 75% above (RBI) | 7.5–13.2 | 60–360 |
| Loan against property | residential / commercial property | 70% / 55% | 8.6–14 / 9.5–15 | 12–180 |
| Gold | gold jewellery | 85% up to ₹2.5 lakh, 80% to ₹5 lakh, 75% above (RBI, from 1 Apr 2026) | 9–24 | 3–36 |
| Consumer durable | the product | 90% | 12–26 | 3–24 |
| Personal (always secured here) | FD 90%, LIC policy 90% of surrender value, shares or funds 50%, gold, or a house 70% | as listed | FD 7.5–9.5, policy 9–12, shares 9.5–14 | 6–60 |
| Education | none up to ₹7.5 lakh (CGFSEL guarantee); property or FD above | 70% / 90% | 8–14 unsecured | 12–180 |
| Business | none (CGTMSE guarantee), stock or machinery 75%, commercial property 55% | as listed | 14–24 unsecured, 11–18 on stock | 12–84 |

Where a rate sits in its range: CIBIL 800+ near the bottom (5%), 750–799 at 15%, 700–749 at 35%, 650–699 at 60%, below 650 at 85%, no score at the middle. Tenure must also end by the age lenders use: 60 for salaried, 65 for self-employed and others, 75 for retired applicants, 70 for loans against property. Loans against gold, deposits, policies or shares are repaid from the security and have no age cap; for students the parent co-applicant repays. Figures are from published lender terms in November 2026 (RBI repo rate 5.50%): SBI and HDFC home loans, BankBazaar car and two-wheeler tables, SBI auto loans, SBI and IIFL loan against property, RBI gold-lending directions, CGFSEL education-loan rules, and bank loan-against-FD terms.

**Step 3 — Documents:** identity and address proof (PAN with its number, Aadhaar with its last 4 digits only, voter ID, driving licence, passport) and income proof (salary slips, Form 16, ITR, bank statement, GST or Udyam registration).

**Step 4 — Credit report** (typed from the applicant's CIBIL report): consent to a bureau check, no-credit-history switch, CIBIL score; accounts in the applicant's name and as co-applicant or guarantor (total, open, overdue now, current balance, sanctioned, disbursed, EMI); repayment record (missed payments in 6 months, 30+ days late in 12 months, 90+ days late in 24 months, written off or settled); oldest and average account age; accounts opened in 6 months; enquiries.

**How the model sees it.** The model learned from two-wheeler loans, where the loan is a share of the vehicle's price. Every loan type is passed the same way: the value of its security is the model's asset value, so a ₹1.5 lakh loan against a ₹2 lakh FD is 75% loan-to-value. Loans with no security (education up to ₹7.5 lakh, guaranteed business loans) count as 100% loan-to-value. The "why" notes name the real security ("fixed deposit value of …") or say "no collateral against the loan".

**Co-applicant** (shares the loan and repays from the first EMI; income counts towards affordability). Required for students and education loans, optional otherwise. Their KYC and credit report are entered too, and the model scores them as a borrower of the same loan. Both systems can lend on the co-applicant when the applicant falls short of that system's rule, the co-applicant passes it (Traditional: CIBIL 700+, or salaried with PAN; CreditSaathi: model score 760+), their own income covers their EMIs plus this one (50% limit) and their credit report passes the same bureau checks.

**Guarantor** (pays only if the borrower defaults; income is not added to affordability). Offered on every loan, required where banks ask for one: when the applicant has no credit history (and no co-applicant with one) or no income proof. Not required for loans against gold, deposits, policies, shares or the vehicle or product bought, education loans up to ₹7.5 lakh (CGFSEL) or collateral-free business loans (CGTMSE / Mudra). The guarantor's credit report is entered and scored by the model. A required guarantor must pass that system's rule and be able to pay the EMI from their own income, or both systems decline. A guarantor can also support a borderline applicant: Traditional when the applicant has no score or CIBIL 650+; CreditSaathi when the score is 720+ (the same guardrail as the cash-flow route).

**Homemakers with an income** say where it comes from (home business, tuition, SHG activity, rent, pension, interest, money from family) and how it arrives (bank, UPI, cash, cheque). Work done from home counts as self-employment for the model; rent agreement and pension order count as income proof.

**Transfer models** use the same routes and bank checks as the main model. The Transfer learning page also shows "score alone": applicants whose score clears that model's own line (771, 784), which is the comparison in the paper.

**Education loans** (IBA model education loan scheme): course, institute, India or abroad, course length, total cost, scholarship and admission letter. No admission letter: both decline. The student's share (margin) is nil up to ₹4 lakh, then 5% of the cost in India and 15% abroad, and a scholarship counts towards it. Repayment starts after the course plus one year, with simple interest until then, over up to 15 years. No collateral up to ₹7.5 lakh (CGFSEL guarantee); a parent co-applicant is required.

**Business owners and professionals:** annual turnover, GST registration and months filed in the last 12, average bank balance and bounced cheques or EMIs in 6 months, read from the bank statement and GST returns the applicant shares through an Account Aggregator (RBI added GSTN as a data provider in November 2022). Required for business loans.
- Traditional, for business loans, also declines when the business is under 3 years old or there are no ITRs for 2 years (Bajaj Finance, IDFC First, Shriram Finance terms).
- CreditSaathi's cash-flow route: a business owner or professional scoring 720–759 is approved when the business is at least 2 years old, the bank statement shows no bounced payments in 6 months and an average balance above the new EMI, and GST returns were filed for all 12 months (if registered). The 2-year minimum is the lowest published lender vintage; 720 and the other thresholds are our own, chosen to be strict. **This route is a lending-policy rule, not validated on repayment data:** a score of 720 means about a 30% chance of missing the first EMI against 23.3% at the 760 line, so these approvals carry more risk than the equal-risk comparison. In the paper, GST and bank-statement data appear only in the simulation.

**Fields by type of work.** The form asks only what applies:
- **Every applicant:** income, plus job, business or college name, and years in the work, labelled for each kind of work.
- **Farmers:** a Farm section (land in acres, owned or leased, crops or livestock, Kisan Credit Card).
- **Business owners and professionals:** business details.
- **Homemakers with an income:** where the income comes from.
- **Income proof:** the list matches the work (salary slips and Form 16; ITR and GST; land record and KCC passbook; platform payout statements; pension order; rent agreement).
- **Students:** the co-applicant's income proof.
- **Co-applicant and guarantor:** the credit report is asked for in step 4 with the applicant's. It has the same summary lines a CIBIL report shows: score, accounts, current balance, sanctioned amount, overdue accounts, DPD 30+/90+, settled or written-off accounts, account age and enquiries. The disbursed amount is not on a CIBIL report, so the form no longer asks for it; the model receives the sanctioned amount in its place.

**Reasons and how to improve** (`backend/app/explain.py`). Each decision lists its reasons in plain words, and a decline lists what to do next, tailored to the applicant's work and the loan type:
- documents to bring;
- a smaller amount that fits the 50% EMI limit;
- a longer tenure within the age limit;
- a bigger down payment or more security;
- card use under 30%;
- fewer enquiries;
- clearing overdue or settled accounts;
- Mudra for young businesses;
- a co-applicant or guarantor.

Traditional lists only what its rule declines on. CreditSaathi translates the model's notes and the cash-flow check.

**Lending checks on top of the score** (`apply_policy` in `backend/app/application.py`):
- Both systems decline if all EMIs would take more than 50% of take-home income, or if any account was written off or settled.
- Traditional also needs income proof, no payment 90+ days late in 24 months and at most one 30+ days late in 12 months, on top of the CIBIL 700 rule.
- CreditSaathi's shown score is always the model's; when a check declines an applicant above the approval line, the "why" note says which check.

## 6. Backend guide

### 6.1 Setup

```bash
cd backend
python -m venv .venv && .venv\Scripts\activate        # Windows (macOS/Linux: source .venv/bin/activate)
pip install fastapi "uvicorn[standard]" sqlmodel pydantic -r ../ml/requirements.txt
```

### 6.2 Load the model once

```python
# backend/app/main.py
import sys
from pathlib import Path
ML = Path(__file__).resolve().parents[2] / "ml" / "artifacts"
sys.path.insert(0, str(ML))
from scorer import Scorer          # ml/artifacts/scorer.py

scorer = Scorer()                  # loads all 3 models + config at startup
```

Call `scorer.score(form_dict)` on every create and edit. Allow CORS from `http://localhost:3000`.

### 6.3 Endpoints

| Method + path | What it does | Feature |
|---|---|---|
| `GET /health` | `{"status": "ok", "model_name": ..., "model_version": ...}` | — |
| `GET /meta/fields` | Returns `ml/artifacts/features.json` as is (fields with name, label, step, type, unit, min, max, help, options, used_by) | 1 |
| `POST /applicants` | Validate → `scorer.score(form)` → save → return the full record | 1, 2, 6 |
| `GET /applicants?search=` | List, newest first; search by `name_tag` | 3 |
| `GET /applicants/{id}` | One applicant with all decisions and notes | 2 |
| `PUT /applicants/{id}` | Replace inputs → re-score → save | 3 |
| `DELETE /applicants/{id}` | Remove | 3 |
| `GET /overview` | Totals over all applicants (see 6.5) | 4 |
| `GET /fairness` | Totals per group, plus applicant ids per group | 5 |
| `GET /transfer` | Self-employed applicants with three decisions each, plus totals | 6 |

**Example: `POST /applicants`** (a test applicant, not a real person)

```json
{
  "name_tag": "Test - Ravi K", "date_of_birth": "1999-04-12", "state": "Maharashtra",
  "gender": "Man", "homemaker": false, "employment_type": "Self-employed",
  "loan_amount": 60000, "asset_cost": 80000,
  "aadhaar": true, "pan": true, "voter_id": false, "driving_licence": true, "passport": false,
  "no_credit_history": true, "bureau_score": null,
  "pri_total_loans": 0, "pri_active_loans": 0, "pri_overdue_loans": 0, "pri_outstanding": 0,
  "pri_sanctioned": 0, "pri_disbursed": 0, "pri_emi": 0,
  "sec_total_loans": 0, "sec_active_loans": 0, "sec_overdue_loans": 0, "sec_outstanding": 0,
  "sec_sanctioned": 0, "sec_disbursed": 0, "sec_emi": 0,
  "new_loans_6m": 0, "missed_payment_loans_6m": 0,
  "avg_loan_age_months": 0, "credit_history_months": 0, "enquiries": 0
}
```

What `scorer.score()` returns for it (real output of the model):

```json
{
  "model_name": "CreditSaathi Risk Model v1.0", "model_version": "1.0",
  "traditional": {"approved": false,
    "why": "Declined: no bureau score, and the rule approves applicants without a score only if they are salaried with PAN (not salaried)."},
  "creditsaathi": {"pd": 0.1765, "score": 794, "approved": true,
    "why": {"summary": "Approved: score 794 is at or above the approval line of 760.",
            "raised_score": ["driving licence provided", "PAN provided", "Aadhaar provided"],
            "lowered_score": ["no past loans as main borrower, so a thin record", "no loan history to show settled borrowing"],
            "text": "Approved: score 794 is at or above the approval line of 760. What raised the score: ..."}},
  "transfer": {
    "se_only":       {"pd": 0.2591, "score": 745, "approved": false, "why": {"summary": "Declined: score 745 is below the approval line of 771.", "...": "..."}},
    "with_transfer": {"pd": 0.188,  "score": 787, "approved": true,  "why": {"summary": "Approved: score 787 is at or above the approval line of 784.", "...": "..."}}
  },
  "warnings": []
}
```

The API response for an applicant = `id`, `name_tag`, `inputs`, `audit`, the fields above, `created_at`, `updated_at`.

### 6.4 Database — one table `applicants`

| Column | Content |
|---|---|
| `id` (int, primary key), `name_tag` | Identifier and the name or tag entered |
| `inputs` (JSON) | All model fields from steps 2–4 plus `employment_type`, `no_credit_history`, `bureau_score` |
| `audit` (JSON) | `date_of_birth`, `state`, `gender`, `homemaker` |
| `cs_pd`, `cs_score`, `cs_decision` (bool), `cs_why` (JSON) | CreditSaathi result |
| `trad_decision` (bool), `trad_why` (text) | Traditional result |
| `transfer` (JSON, nullable) | Self-employed only: both transfer results |
| `warnings` (JSON list) | Out-of-range warnings from the model |
| `model_name`, `model_version`, `created_at`, `updated_at` | Version used and timestamps |

### 6.5 Summaries (computed from saved applicants only)

**`GET /overview`**
```json
{"total": 20,
 "approved": {"traditional": 6, "creditsaathi": 14},
 "no_credit_history": {"total": 9, "traditional": 1, "creditsaathi": 6},
 "cs_approved_trad_declined": {"count": 8, "ids": [3, 5, 9]}}
```

**`GET /fairness`** — groups (an applicant can be in several):

| Group key | Rule |
|---|---|
| `under_30` / `age_30_plus` | Age from `date_of_birth` on the day of the request |
| `salaried` / `self_employed` / `employment_not_stated` | `employment_type` |
| `no_credit_history` | `no_credit_history` is true |
| `women` / `men` | `gender` (skip "Other" and "Prefer not to say" unless that group has entries) |
| `homemakers` | `homemaker` is true |

Each group returns `{"key", "label", "count", "traditional_approved", "creditsaathi_approved", "ids"}`.

**`GET /transfer`** — self-employed applicants only: each row has `id`, `name_tag`, Traditional, `se_only`, `with_transfer` (decision, score, why). Also return totals: `{"n": 8, "traditional": 1, "se_only": 3, "with_transfer": 6}`.

### 6.6 Validation and errors

- Use Pydantic types with the min/max from `features.json`. Reject `asset_cost` ≤ 0, `loan_amount` ≤ 0, and an unknown `employment_type` with **422** and a clear message (e.g. *"Asset cost must be more than ₹0"*).
- If `no_credit_history` is true, ignore the credit-history values sent and use 0 (the scorer already does this).
- `404` for an unknown id. Never return a stack trace to the browser.

## 7. Frontend guide

### 7.1 Setup

```bash
npx create-next-app@latest frontend --typescript --tailwind --app --eslint
cd frontend
npx shadcn@latest init
npx shadcn@latest add button card input select switch table badge dialog form tabs separator sonner
npm i @tanstack/react-query react-hook-form zod @hookform/resolvers @fontsource/ibm-plex-sans lucide-react
npm i -D openapi-typescript @playwright/test
npx openapi-typescript http://localhost:8000/openapi.json -o lib/api-types.ts   # run while the backend is up
```

Make sure `next` in `package.json` is **16.4.5 or later**. The browser always calls `/api/...` on the same site and `next.config.ts` forwards it to the backend. Set the backend address in `frontend/.env.local` only if it isn't `http://localhost:8000`: `BACKEND_URL=http://localhost:8000`.

**As built:** the UI components are small hand-written Tailwind components in `frontend/components/` (the shadcn registry wasn't reachable from the build machine); they follow section 8 exactly.

### 7.2 Layout

A **left sidebar** with the logo and pages in this order: Enter applicant, Saved applicants, Overview, Fairness audit, Transfer learning. Content on the right, max width about 1120 px, left-aligned.

```
┌──────────────┬──────────────────────────────────────────────────────┐
│ CreditSaathi │  Page title                                          │
│ Fair credit  │  One-line explanation of the page                    │
│ for every    │                                                      │
│ Indian       │  ┌──────────────────────┐ ┌──────────────────────┐   │
│              │  │ Traditional          │ │ CreditSaathi         │   │
│ ▸ Enter      │  │ Bureau score: none   │ │ 794 / 900            │   │
│   applicant  │  │ ✗ Declined           │ │ ✓ Approved           │   │
│ ▸ Saved      │  └──────────────────────┘ └──────────────────────┘   │
│ ▸ Overview   │  Why Traditional declined: ...                       │
│ ▸ Fairness   │  Why CreditSaathi approved: ...                      │
│ ▸ Transfer   │                                                      │
│              │                                                      │
│ Model v1.0   │                                                      │
└──────────────┴──────────────────────────────────────────────────────┘
```

Show `CreditSaathi Risk Model v1.0` (from `GET /health`) small at the bottom of the sidebar.

### 7.3 Pages

| Route | Page | Must have |
|---|---|---|
| `/` | Enter applicant | 4-step form with a step indicator (Applicant → Loan → KYC → Credit history), Back / Next, "Score applicant" on the last step. After saving, go to `/applicants/[id]` |
| `/applicants` | Saved applicants | Search box, table: name, group tags (e.g. "Under 30 · Self-employed"), Traditional decision, CreditSaathi decision, Open, Edit, Delete (with a confirm dialog) |
| `/applicants/[id]` | Score comparison | Header line: name · age · employment · loan ₹ on vehicle ₹ (LTV %). Two DecisionCards side by side, then the two WhyNotes. Show `warnings` in a yellow notice above the cards. Edit button opens the same form pre-filled |
| `/overview` | Overview | "Applicants entered: N", a CountTable (Approved, No credit history), and "Approved by CreditSaathi but declined by Traditional: X applicants → see list" |
| `/fairness` | Fairness audit | CountTable per group; clicking a group opens GroupDrilldown (its applicants with both decisions and notes). Fixed note: *"CreditSaathi never uses age, state, gender or homemaker status to decide. They are used only for this check."* |
| `/transfer` | Transfer learning | Short intro, then one TransferRow per self-employed applicant (three decisions), expandable to three why notes, and a totals line: "Traditional 1 of 8 · Self-employed only 3 of 8 · With transfer 6 of 8" |

### 7.4 Components

| Component | Purpose |
|---|---|
| `ApplicantForm` | 4-step form built from `GET /meta/fields`; Zod validation from each field's min/max; "No credit history" switch disables step-4 inputs; production note on step 4; LTV shown live |
| `DecisionCard` | One system's result: title, score (or "Bureau score: none"), and the decision badge |
| `DecisionBadge` | ✓ Approved (green) or ✗ Declined (red), always icon + word |
| `WhyNote` | "Why CreditSaathi approved: …" — summary line, then "What raised the score" and "What lowered it" as short lists |
| `ApplicantTable` | Saved list with search, Open, Edit, Delete |
| `CountTable` | "X of N" totals for the Overview, Fairness and Transfer pages |
| `GroupDrilldown` | Applicants in one fairness group with both decisions and notes |
| `TransferRow` | Three decisions for one self-employed applicant, expandable to three notes |

### 7.5 Formatting rules

- **Money:** Indian grouping, `new Intl.NumberFormat("en-IN", {style: "currency", currency: "INR", maximumFractionDigits: 0})` → `₹4,80,000`.
- **Months:** show "1 yr 4 mo"; the form takes years + months and sends total months.
- **Scores:** whole numbers with tabular figures (`font-variant-numeric: tabular-nums`), e.g. `794 / 900`.
- **Totals:** always "X of N", never only a percentage.
- **Dates:** `12 Apr 1999`.
- **Copy:** sentence case, plain words, active buttons ("Score applicant", "Save changes", "Delete applicant"). Errors say what is wrong and how to fix it. Empty states invite action: *"No applicants yet. Enter the first applicant to see results here."*

## 8. Design system

Approved by Shubham. Use these tokens everywhere; don't hardcode other colours.

### 8.1 Colours

| Token | Hex | Use |
|---|---|---|
| `primary` | `#8B1E1E` (maroon) | Main buttons, active sidebar item, logo |
| `secondary` | `#2F3C7E` (indigo) | Links, CreditSaathi card heading and score |
| `accent` | `#C9A227` (gold) | Thin highlight bars and focus accents only — **never for text** (too light on white) |
| `card` | `#F7F4EC` (cream) | Card and sidebar background |
| `text` | `#2B2B2B` | Body text |
| `border` | `#E3D9C6` | Card borders, table lines, inputs |
| `page` | `#FFFFFF` | Page background |
| `approved` | `#1B7F3B` on `#E8F5EC` | Approved badge |
| `declined` | `#B42318` on `#FDECEA` | Declined badge |
| `warning` | `#8A5A00` on `#FFF4D6` | Out-of-range loan notice |

Light theme only (projectors wash out dark mode). Approved and Declined are **always** an icon plus a word, never colour alone.

```css
/* frontend/app/globals.css (Tailwind v4 style) */
@import "@fontsource/ibm-plex-sans/400.css";
@import "@fontsource/ibm-plex-sans/500.css";
@import "@fontsource/ibm-plex-sans/600.css";

@theme {
  --font-sans: "IBM Plex Sans", system-ui, sans-serif;
  --color-primary: #8B1E1E;
  --color-secondary: #2F3C7E;
  --color-accent: #C9A227;
  --color-card: #F7F4EC;
  --color-text: #2B2B2B;
  --color-border: #E3D9C6;
  --color-approved: #1B7F3B;
  --color-approved-bg: #E8F5EC;
  --color-declined: #B42318;
  --color-declined-bg: #FDECEA;
  --color-warning: #8A5A00;
  --color-warning-bg: #FFF4D6;
}
```

### 8.2 Type (IBM Plex Sans only)

| Role | Size / weight |
|---|---|
| Page title | 28 px / 600 |
| Section heading | 20 px / 600 |
| Body, form labels, table text | 16 px / 400 (labels 500) |
| Help text, captions | 14 px / 400 |
| Score on a DecisionCard | 48 px / 600, tabular figures |

Line height 1.5 for body text. Keep lines under about 80 characters. No all-caps labels.

### 8.3 Spacing, shape, motion

- **Spacing:** 4 px base (4, 8, 12, 16, 24, 32, 48).
- **Shape:**
  - Cards: 8 px corners, 1 px `border`, no drop shadows.
  - Inputs and buttons: 6 px corners.
  - Badges: 999 px corners (pill).
- **Signature element:** the side-by-side **Traditional vs CreditSaathi** cards. Traditional uses a plain border. CreditSaathi uses an indigo heading and a 3 px gold bar on top. This is the screen the panel will remember, so keep everything around it quiet.
- **Motion:** only when the user acts (step change, row expand, toast after save). No page-load animations. Respect `prefers-reduced-motion`.
- **Accessibility:**
  - Visible focus ring (2 px indigo).
  - Every input has a label.
  - Errors are shown in text, not colour only.
- **Projector check:** test at 1366×768 and 1920×1080.

### 8.4 Logo

A text wordmark: **CreditSaathi** in maroon, 22 px / 600, with the tagline *Fair credit for every Indian* below it in 13 px text colour. No image logo needed.

## 9. Running it on the laptop

```bash
# Terminal 1 — backend
cd backend
.venv\Scripts\activate
uvicorn app.main:app --reload --port 8000        # API docs: http://localhost:8000/docs

# Terminal 2 — frontend
cd frontend
npm run dev                                      # app: http://localhost:3000
```

Before the panel: run `npm run build && npm start` once while online. Then check the whole flow with Wi-Fi off.

**Sample applicants:** `python backend/seed_samples.py http://localhost:8000` adds 10 made-up applicants (not real people) covering salaried, self-employed, no credit history, low and high bureau scores, women and homemakers.

**Tests:** `cd backend && pytest` (12 checks). With both servers running: `cd frontend && npx playwright test` (set `CHROME_PATH` if Playwright's own browser isn't installed).

**Online copy (Vercel):** two Vercel projects from this repo.
- Backend: root directory = repo root. `index.py` and the root `requirements.txt` deploy FastAPI with Vercel's FastAPI preset. Set `DATABASE_URL` to a Postgres database (the laptop uses SQLite).
- Frontend: root directory = `frontend/`. Set `BACKEND_URL` to the backend project's URL.

## 10. Testing and the "done" checklist

**Backend (pytest)**
- Create → get → edit → delete an applicant. Editing re-scores, so the score changes when inputs change.
- Two different applicants get different scores.
- Changing only `bureau_score`, `date_of_birth`, `state`, `gender` or `homemaker` never changes the CreditSaathi score.
- Overview, fairness and transfer totals match the saved applicants.
- A loan above ₹95,391 returns a warning.
- The ML checks: `pytest ml/tests` (26 checks, already passing).

**Frontend (Playwright):** fill the form → see the result → check that it appears in Saved, Overview, Fairness and (if self-employed) Transfer.

**Done when**
- [ ] All six pages work end to end on the laptop with Wi-Fi off
- [ ] Every number comes from entered applicants; nothing hardcoded
- [ ] "Why" notes show for every decision (Traditional, CreditSaathi, and both transfer models)
- [ ] Out-of-range warning shows for big loans
- [ ] Colours, font and badges match section 8; works at 1366×768
- [ ] Model name and version visible in the sidebar
- [ ] `pytest` and Playwright pass
- [ ] README updated with who built what

## 11. Prompts for ChatGPT, Cursor, Copilot

Give the AI **one step at a time**, check the result runs, then move on.

- **ChatGPT** can't see the repo. Paste the files it needs: this README's sections 5–8, `ml/README.md`, and `ml/artifacts/features.json`.
- **Cursor / Copilot** can read the repo. Point them at these files instead of pasting.

### Prompt 0 — paste first, in every new chat

```text
You are helping build the CreditSaathi prototype, a final-year project.
Read the project rules below and follow them exactly.
- Stack: Next.js 16.4 (App Router, TypeScript) + Tailwind + shadcn/ui + React Hook Form + Zod + TanStack Query
  for the frontend; FastAPI (Python 3.12, Pydantic v2, SQLModel, SQLite) for the backend.
- The ML model is already built. Never re-implement scoring, thresholds or "why" notes:
  the backend must call Scorer().score(form) from ml/artifacts/scorer.py.
- No login, no extra features beyond what I ask, no dataset statistics on screen, no hardcoded scores.
- Age, state, gender and homemaker are audit-only; the model never uses them.
- Coding rules: write the simplest code that works, only change what the task needs, don't add
  unrequested features or abstractions, and if something is unclear ask me before guessing.
- After each step, tell me exactly which files you created or changed and how to run/test them.
[Paste README sections 5-8 here, plus ml/README.md and ml/artifacts/features.json]
```

### Backend prompts

```text
B1. Create the backend skeleton in backend/: app/main.py (FastAPI, CORS for http://localhost:3000,
load Scorer from ml/artifacts once at startup as shown in README 6.2), app/db.py (SQLite file
backend/creditsaathi.db with SQLModel), requirements.txt. Add GET /health returning status,
model_name and model_version from scorer.config. Give me the run command.
```
```text
B2. Add the applicants table exactly as README 6.4 and Pydantic request/response schemas for the form
fields in README section 5 (use min/max from features.json). Add GET /meta/fields returning
ml/artifacts/features.json unchanged.
```
```text
B3. Add POST /applicants, GET /applicants?search=, GET /applicants/{id}, PUT /applicants/{id},
DELETE /applicants/{id} as in README 6.3. POST and PUT must call scorer.score(form) and store every
result field. Return 422 with a clear message for bad input and 404 for an unknown id.
```
```text
B4. Add GET /overview, GET /fairness and GET /transfer exactly as README 6.5, computed only from
saved applicants. Age is calculated from date_of_birth on the day of the request.
```
```text
B5. Write pytest tests for README section 10 (backend list) using FastAPI's TestClient and a
temporary SQLite database. Run them and fix any failure.
```

### Frontend prompts

```text
F1. Create the Next.js app in frontend/ with the setup in README 7.1. Add the design tokens and
IBM Plex Sans from README 8.1-8.2 in app/globals.css. Build the app shell from README 7.2: left
sidebar with the text logo (README 8.4), the five page links, and the model name from GET /health
at the bottom. Light theme only.
```
```text
F2. Build lib/api.ts with TanStack Query hooks for every endpoint in README 6.3, typed with the types
generated by openapi-typescript. Read the base URL from NEXT_PUBLIC_API_URL.
```
```text
F3. Build ApplicantForm (README 7.3 "/" and 7.4): 4 steps generated from GET /meta/fields,
React Hook Form + Zod with each field's min/max, live LTV, the "No credit history" switch that
zeroes and disables step-4 fields, years+months inputs sent as total months, the step-4 production
note. On submit POST /applicants and go to /applicants/[id].
```
```text
F4. Build /applicants/[id] with DecisionCard, DecisionBadge and WhyNote (README 7.3, 7.4, 8.3):
two cards side by side, warnings notice, Edit button that reuses ApplicantForm with PUT.
Money in Indian format (README 7.5).
```
```text
F5. Build /applicants (ApplicantTable with search, Open, Edit, Delete with confirm), /overview
(CountTable), /fairness (CountTable + GroupDrilldown, fixed audit note) and /transfer (TransferRow
with expandable notes and totals) exactly as README 7.3.
```
```text
F6. Add Playwright tests for README section 10 (frontend). Check the layout at 1366x768 and 1920x1080
and fix anything that overflows.
```

**Check every AI answer against section 10 before moving on.** If the AI adds features we didn't ask for (login, charts of the dataset, dark mode), remove them.

## 12. Panel demo script

1. **Overview first:** "Every number here comes from applicants we enter now. No dataset numbers."
2. **Enter a self-employed applicant with no credit history**, like Test – Ravi K above, using a real person's details only with their consent. Traditional declines; CreditSaathi approves. Read both "why" notes.
3. **Enter a salaried applicant with a good bureau score:** both approve. CreditSaathi is not "approve everyone".
4. **Enter one with overdue loans and many enquiries:** CreditSaathi declines and says why.
5. **Show Fairness:** totals by age, employment, gender and homemaker.
6. **Show Transfer:** for self-employed applicants, learning from salaried borrowers changes decisions.
7. **If asked about limits:**
   - The model is trained on real L&T two-wheeler loans (233,154 borrowers).
   - Its accuracy is modest: AUC about 0.63, against 0.535 for the bureau score.
   - UPI, GST and income data need consented Account Aggregator data, which is future work.
   - Details are in `ml/reports/MODEL_CARD.md`.

---

**Data:** `data/README.md` explains how to get the L&T data. The raw CSV is never pushed to Git (Kaggle licence).
