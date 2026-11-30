# CreditSaathi

**Fair credit for every Indian.** CreditSaathi is a loan-decision prototype. It puts the usual bank rule ("CIBIL score 700 or more") side by side with a machine-learning model trained on real Indian loans. It shows who each approves, why, and what a declined applicant can do next.

- **Live app:** https://creditsaathi-rho.vercel.app
- **API (with interactive docs at `/docs`):** https://creditsaathi-api-pink.vercel.app

> **Read this first.** Every applicant in the app is fictional, made up to test the system. The model is trained on real repayment data for **two-wheeler loans** only. Other loan types are scored through the value of their security (see [What is real and what is not](#what-is-real-and-what-is-not)).

---

## Contents

1. [The problem](#the-problem)
2. [Using the app](#using-the-app)
3. [How a decision is made](#how-a-decision-is-made)
4. [What the form asks](#what-the-form-asks)
5. [Loan terms](#loan-terms)
6. [Reasons and how to improve](#reasons-and-how-to-improve)
7. [The model and its results](#the-model-and-its-results)
8. [Sample applicants](#sample-applicants)
9. [What is real and what is not](#what-is-real-and-what-is-not)
10. [Running it yourself](#running-it-yourself)
11. [Project structure](#project-structure)
12. [Team](#team)

---

## The problem

Most Indian lenders start with the CIBIL score. Applicants with no score (first-time borrowers, farmers, gig workers, homemakers, small shop owners) are usually declined, whether or not they would repay. In the real loan data this project uses, **half the borrowers had no bureau score**.

CreditSaathi scores the whole application instead:
- the loan and its security;
- documents (KYC);
- the detailed credit report, where one exists;
- a co-applicant or guarantor;
- for businesses, the bank statement and GST returns.

The aim is to approve more people who will repay, **without taking more risk than the bank rule**.

## Using the app

| Page | What it does |
|---|---|
| **Enter applicant** | A four-step loan application: applicant and income, loan, documents, credit report. Both decisions appear on the next screen. |
| **Saved applicants** | Every applicant, with both decisions. Open one to see the full application, both scores, the reasons and how to improve, or to edit and re-score it. |
| **Overview** | Totals: how many applicants each system approves, how they do for applicants with no credit history, and who CreditSaathi approves that Traditional declines. |
| **Fairness audit** | The same totals by group (age, employment, credit history, gender, homemakers, city tier, marital status), with drill-down to the applicants in each group. |
| **Transfer learning** | For self-employed applicants: Traditional, a model trained on only 500 self-employed loans, and the same model after also learning from salaried borrowers. |

**To try it:** open *Enter applicant*, choose an occupation and a loan type, and the form shows only the fields that apply. It works out the interest rate, EMI and loan-to-value as you type. Submit to see both decisions with reasons.

## How a decision is made

### Traditional (the bank rule)
- Approve if the **CIBIL score is 700 or more**. With no score, approve only a **salaried applicant who gives a PAN**.
- Decline anyway if there is:
  - no income proof;
  - a payment 90+ days late in the last 24 months;
  - more than one payment 30+ days late in the last 12 months;
  - a settled or written-off account;
  - EMIs above 50% of income;
  - for business loans, a business under 3 years old or no ITR for 2 years.

### CreditSaathi
- A model (XGBoost, trained on 2.3 lakh real L&T loans) gives the chance of missing the first EMI. It's shown as a **score from 300 to 900** (300 + 600 × (1 − chance of default)).
- The **approval line is 760**. It was set so that the people CreditSaathi approves default no more often than the people the bank rule approves (the *equal-risk* rule). This makes the comparison fair: approving more people at the same risk is the gain. It is not on the same scale as CIBIL's 700.
- The model **never sees** the CIBIL score, age, gender, state, city type or marital status. Those are kept only for the fairness audit.
- The same lending checks apply: EMIs above 50% of income, settled or written-off accounts, and a missing admission letter for education loans all decline.

### Other ways to approval (both systems use them alike)
| Route | When it applies |
|---|---|
| **On the co-applicant** | The applicant falls short. The co-applicant passes the system's rule (CIBIL 700+, or model score 760+), their own income covers the EMIs, and their credit report is clean. |
| **With a guarantor** | The applicant is borderline (Traditional: no score or CIBIL 650+; CreditSaathi: score 720+). The guarantor passes the system's rule and could pay the EMI from their own income. |
| **On cash flow** (CreditSaathi, business owners and professionals) | Score 720–759, business 2+ years old, no bounced payments in 6 months, average balance above the EMI, and GST returns for all 12 months (if registered). |

The **transfer models** use the same routes and checks. Their *score alone* count, shown on the Transfer learning page, is the comparison reported in the paper.

## What the form asks

The form asks only what applies to the applicant's work and the loan type. Optional fields are marked.

1. **Applicant and income:**
   - name, date of birth, gender, state, city type, marital status, dependents;
   - occupation (salaried private or government, business owner, professional, farmer, gig or daily-wage worker, homemaker, retired, student) and income, with labels for that kind of work.
   - **Farmers:** land in acres, owned or leased, crops or livestock, Kisan Credit Card.
   - **Business owners and professionals:** turnover, GST filing, average bank balance, bounced payments.
   - **Homemakers with an income:** where it comes from (home business, tuition, SHG work, rent, pension, interest, money from family) and how it arrives.
   - **Co-applicant:** required for students and education loans, optional otherwise. Their income counts towards affordability.
2. **Loan:**
   - loan type, purpose and amount;
   - the security and its value;
   - tenure (limited by the applicant's age);
   - for education loans: course, institute, India or abroad, course length, total cost, scholarship and admission letter.
   - The rate and EMI are calculated, not typed.
3. **Documents:**
   - PAN (number checked), Aadhaar (last 4 digits only), voter ID, driving licence, passport;
   - income proof matched to the work: salary slips and Form 16; ITR and GST or Udyam; land record and KCC passbook; platform payout statements; pension order; rent agreement.
4. **Credit report** (typed from the CIBIL report):
   - score; accounts; current balance; sanctioned amount; overdue accounts and amount; payments 30+ and 90+ days late; settled or written-off accounts; account age; enquiries; credit card use.
   - The co-applicant's report is entered here too.
   - **Guarantor:** offered on every loan, and required where banks ask for one (no credit history, or no income proof). It isn't needed for loans against gold, deposits, policies, shares or the vehicle or product bought, education loans up to ₹7.5 lakh, or collateral-free business loans. A guarantor's income is not added to affordability, but their credit report is checked and scored.

## Loan terms

The terms follow published lender terms in November 2026 (RBI repo rate 5.50%).

| Loan type | Security | Max loan-to-value | Rate (% a year) | Tenure (months) |
|---|---|---|---|---|
| Two-wheeler | the vehicle | 95% | 9.5–24 | 12–60 |
| Car | the car | 100% of on-road price | 7.45–14 | 12–96 |
| Used vehicle | the vehicle | 80% of valuation | 10.6–18 | 12–60 |
| Home | the home | 90% up to ₹30 lakh, 80% to ₹75 lakh, 75% above (RBI) | 7.5–13.2 | 60–360 |
| Loan against property | residential / commercial property | 70% / 55% | 8.6–14 / 9.5–15 | 12–180 |
| Gold | gold jewellery | 85% up to ₹2.5 lakh, 80% to ₹5 lakh, 75% above (RBI) | 9–24 | 3–36 |
| Consumer durable | the product | 90% | 12–26 | 3–24 |
| Personal | FD 90%, insurance policy 90%, shares or funds 50%, gold, or a house 70% | as listed | 7.5–14 by security | 6–60 |
| Education | none up to ₹7.5 lakh (government guarantee); property or FD above | 70% / 90% | 8–14 unsecured | 12–180 after the course |
| Business | none (government guarantee), stock or machinery 75%, commercial property 55% | as listed | 14–24 unsecured | 12–84 |

- **Rate:** set from the CIBIL score (or the co-applicant's). 800+ gets the bottom of the range, below 650 the top, no score the middle.
- **Tenure:** must end by age 60 for salaried applicants, 65 for others and 75 for the retired (70 for loans against property). Loans against gold, deposits, policies or shares have no age limit.
- **Education loans** follow the IBA model scheme:
  - the student pays a share above ₹4 lakh (5% in India, 15% abroad), and a scholarship counts towards it;
  - repayment starts after the course plus one year.

## Reasons and how to improve

Every decision lists its reasons in plain words. A decline also lists what to do next, tailored to the applicant's work and the loan type, for example:
- the documents to bring;
- a smaller amount that keeps EMIs within 50% of income;
- a longer tenure within the age limit;
- a bigger down payment or more security;
- card use under 30%;
- fewer loan applications;
- clearing overdue or settled accounts;
- PM Mudra for a business under 3 years old;
- adding a co-applicant or guarantor.

Traditional's reasons list only what its rule actually declines on.

## The model and its results

**Data:** the L&T Vehicle Loan Default dataset (Kaggle):
- 2,33,154 real Indian two-wheeler borrowers;
- 21.7% missed the first EMI;
- 55.7% had no usable bureau score.

**Model:** XGBoost, tuned with 60 Optuna trials, with monotonic rules. For example, more overdue loans or a higher loan-to-value can never raise the score, and giving a KYC document can never lower it.

**Results on 34,974 borrowers the model never saw:**

| | Bank rule (CIBIL score) | CreditSaathi |
|---|---|---|
| Accuracy (AUC; 0.5 = guessing) | 0.535 | **0.634** |
| Repayers approved, same default rate | 25.6% | **62.4%** |
| Repayers with **no bureau score** approved | 3.2% | **53.6%** |

**Transfer learning:** with only 500 self-employed records, learning first from salaried borrowers raised accuracy from 0.590 to 0.620.

Full details are in [`ml/reports/MODEL_CARD.md`](ml/reports/MODEL_CARD.md).

## Sample applicants

The app holds **129 fictional applicants**. None is a real person.
- **53** are built from rows of a synthetic Kaggle dataset (*Personal Loan Default Risk & Credit Score (CIBIL)*, 25,000 Indian applicant profiles). Names, documents and credit-report details are added by fixed rules.
- **76** are written by hand so that every type and situation the app handles appears at least once.

**What they cover:**
- **People:**
  - all 9 occupations;
  - all 4 genders and marital statuses;
  - all 3 city tiers;
  - ages 19 to 71;
  - farmers with owned and leased land;
  - every homemaker income source, and a homemaker with no income.
- **Loans:**
  - all 10 loan types and 13 kinds of security;
  - every home-loan and gold-loan LTV slab;
  - education abroad, over ₹7.5 lakh, with a scholarship, and without an admission letter;
  - tenures cut short by age.
- **Credit reports:**
  - no credit history;
  - every CIBIL band;
  - high card use;
  - many enquiries;
  - late payments, a settled account and EMIs above 50%.
- **Decisions:**
  - all four outcomes (both approve, only CreditSaathi, only Traditional, both decline);
  - each route to approval: co-applicant, guarantor and cash flow;
  - every reason for declining.

**Current totals:** Traditional approves **62** of 129; CreditSaathi approves **75** of 129.

These totals depend on which applicants were chosen. They show how the system behaves, not how many people a lender would approve. For that, use the model results above.

To reload them: `python backend/seed_samples.py <API_BASE>`. To confirm nothing is missing: `python backend/check_coverage.py <API_BASE>`.

## What is real and what is not

| Real | Not real |
|---|---|
| The model, trained and tested on 2.3 lakh real L&T two-wheeler loans | All applicants in the app |
| The results in [The model and its results](#the-model-and-its-results) | Any approval count in the app as evidence of lending results |
| Loan terms from published lender and RBI rules | |

**Limits to keep in mind:**
- **Other loan types:** the model learned only from two-wheeler loans. Home, gold, education, business and other loans are scored through the value of their security, used the same way as the vehicle's price. No Indian dataset with repayment outcomes for those loan types is publicly available.
- **Cash-flow route and guarantor support (CreditSaathi):** the 720 floor and their other thresholds are lending-policy choices, not tested on repayment data. A score of 720 means about a 30% chance of missing the first EMI, against 23.3% at the 760 line, so these approvals carry more risk than the equal-risk comparison.
- **The bank rule is a simplification:** it uses the commonly stated CIBIL cut-off of 700. Real banks differ.

## Running it yourself

You need Python 3.12 and Node.js 20+.

```bash
# Backend (FastAPI) — http://localhost:8000/docs
cd backend
python -m venv .venv && .venv\Scripts\activate      # Windows; on macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

# Frontend (Next.js) — http://localhost:3000
cd frontend
npm install
npm run dev

# Sample applicants and coverage check
python backend/seed_samples.py http://localhost:8000
python backend/check_coverage.py http://localhost:8000

# Tests
cd backend && pytest                # API and lending rules
cd frontend && npx playwright test  # the form and pages, with both servers running
```

- **Database:** the backend uses SQLite on a laptop. Set `DATABASE_URL` to a Postgres database for an online copy.
- **Frontend:** reaches the backend through `BACKEND_URL` (default `http://localhost:8000`).
- **Retraining the model:** download `train.csv` from Kaggle (`mamtadhaker/lt-vehicle-loan-default-prediction`) into `data/`, then run `python ml/train.py`. The CSV isn't stored here (Kaggle licence).

## Project structure

```
backend/   FastAPI API: application rules, scoring, reasons, summaries, sample applicants, tests
frontend/  Next.js app: the form, decisions, saved applicants, overview, fairness audit, transfer learning
ml/        Model training and evaluation; artifacts/ holds the trained models and scorer; reports/ the model card
data/      Where the L&T training data goes (not included)
index.py   Entry point for the online API (Vercel)
```

## Team

**Project:** CreditSaathi: AI-Driven Alternative Credit Scoring Platform. B.Tech Artificial Intelligence & Data Science, Ajeenkya DY Patil University.

- **Team:** Shubham Nitin Yawalkar, Greeshma Wasnik, Sukhada Patidar, Samarth Jadhav
- **Guide:** Dr. Dipika Birari
- **Project coordinator:** Dr. Yogesh Mali
