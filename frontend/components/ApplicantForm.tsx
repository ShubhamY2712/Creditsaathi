"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Check } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { type Resolver, useForm, type UseFormRegister } from "react-hook-form";
import { z } from "zod";
import { type Applicant, type ApplicantInput, ApiError, useSaveApplicant } from "@/lib/api";
import {
  BUSINESS, CO_RELATIONS, COLLATERAL, GUARANTOR_RELATIONS, guarantorNeeded, HOME_INCOME, RECEIVED_VIA, WORK_UI, EDU_GRACE_MONTHS, eduMaxLoan, EMPLOYMENT, emi, ID_DOCS, INCOME_DOCS, LOAN_TYPES, MAX_FOIR,
  maxLtv, maxTenure, price, rateRange, STATES,
} from "@/lib/application";
import { money } from "@/lib/format";
import { Button, ErrorNote } from "./ui";

const STEPS = ["Applicant and income", "Loan", "Documents", "Credit report"];

const HISTORY_COUNTS = [
  "pri_total_loans", "pri_active_loans", "pri_overdue_loans", "sec_total_loans", "sec_active_loans",
  "sec_overdue_loans", "new_loans_6m", "missed_payment_loans_6m", "late_30_12m", "late_90_24m",
  "written_off_settled", "enquiries",
];
const HISTORY_MONEY = [
  "pri_outstanding", "pri_sanctioned", "pri_emi", "amount_overdue",
  "sec_outstanding", "sec_sanctioned", "sec_emi",
];
const HISTORY_MONTHS = ["credit_history_months", "avg_loan_age_months"];
// Co-applicant ("co_") and guarantor ("g_") share the same fields.
const P_COUNTS = ["total_loans", "active_loans", "overdue_loans", "new_loans_6m", "missed_payment_loans_6m", "late_30_12m",
  "late_90_24m", "written_off_settled", "enquiries"];
const P_MONEY = ["outstanding", "sanctioned"];
const P_MONTHS = ["credit_history_months", "avg_loan_age_months"];
const pre = (p: string, list: string[]) => list.map((k) => p + k);
const PEOPLE = ["co_", "g_"];
const EDU_FIELDS = ["edu_course", "edu_institute", "edu_location", "edu_course_months", "edu_total_cost", "edu_scholarship"];
const BIZ_FIELDS = ["biz_turnover", "biz_gst_months_filed", "biz_avg_balance", "biz_bounces_6m"];
const months = (list: string[]) => list.flatMap((m) => [`${m}__y`, `${m}__m`]);

// Which fields each step validates before moving on.
const personBasics = (p: string) => pre(p, ["name", "relation", "occupation", "monthly_income", "existing_emi"]);
const personReport = (p: string) => [...pre(p, ["bureau_score", ...P_COUNTS, ...P_MONEY]), ...months(pre(p, P_MONTHS))];
const CO_FIELDS = [...personBasics("co_"), ...personReport("co_")];
const G_FIELDS = [...personBasics("g_"), ...personReport("g_")];
const FARM_FIELDS = ["farm_land_acres", "farm_land_ownership", "farm_activity"];
const STEP_FIELDS: string[][] = [
  ["name_tag", "date_of_birth", "state", "city_tier", "gender", "marital_status", "dependents", "employment_type",
    "employer_or_business", "years_in_work", "monthly_income", "home_income_source", "income_received_via", ...BIZ_FIELDS,
    ...FARM_FIELDS, "has_co_applicant", ...personBasics("co_")],
  ["loan_type", "loan_purpose", "loan_amount", "collateral_type", "asset_value", "tenure_months", ...EDU_FIELDS,
    "edu_admission_letter"],
  ["pan_number", "aadhaar_last4", "pan"],
  [...personReport("co_"), "has_guarantor", ...G_FIELDS, "bureau_consent", "bureau_score", "card_utilisation", ...HISTORY_COUNTS, ...HISTORY_MONEY, ...HISTORY_MONTHS.flatMap((m) => [`${m}__y`, `${m}__m`])],
];

type Values = Record<string, string | boolean>;
const s = z.string().optional();
const b = z.boolean().optional();

const num = (v: unknown) => (v === "" || v === undefined ? NaN : Number(v));

const ageOf = (dob: unknown) => (dob ? (Date.now() - new Date(dob as string).getTime()) / (365.25 * 864e5) : NaN);

// The collateral in use: the one chosen if this loan type allows it, else the type's default.
const collateralOf = (v: Record<string, unknown>) => {
  const t = LOAN_TYPES[v.loan_type as string];
  if (!t) return "";
  return t.collateral.includes(v.collateral_type as string) ? (v.collateral_type as string) : t.collateral[0];
};

const schema = z
  .object(
    Object.fromEntries(
      [
        ...["name_tag", "date_of_birth", "state", "city_tier", "gender", "marital_status", "dependents",
          "employment_type", "employer_or_business", "card_utilisation", ...CO_FIELDS, ...G_FIELDS,
          "home_income_source", "income_received_via", ...FARM_FIELDS,
          "years_in_work", "monthly_income", "loan_type", "loan_purpose", "loan_amount", "asset_value",
          "tenure_months", "collateral_type", ...EDU_FIELDS, ...BIZ_FIELDS, "pan_number", "aadhaar_last4", "bureau_score",
          ...HISTORY_COUNTS, ...HISTORY_MONEY, ...HISTORY_MONTHS.flatMap((m) => [`${m}__y`, `${m}__m`])].map((k) => [k, s]),
        ...["homemaker", "has_co_applicant", "pan", "aadhaar", "bureau_consent", "no_credit_history",
          "co_pan", "co_aadhaar", "co_no_credit_history", "has_guarantor", "g_pan", "g_aadhaar", "g_no_credit_history",
          "edu_admission_letter", "biz_gst_registered", "has_kcc",
          ...ID_DOCS.map((d) => d.name), ...INCOME_DOCS.map((d) => d.name)].map((k) => [k, b]),
      ],
    ),
  )
  .superRefine((v, ctx) => {
    const add = (path: string, message: string) => ctx.addIssue({ code: "custom", path: [path], message });
    const need = (k: string, label: string) => !String(v[k] ?? "").trim() && add(k, `Enter the ${label}.`);
    const range = (k: string, label: string, lo: number, hi: number, whole = false) => {
      const n = num(v[k]);
      if (Number.isNaN(n)) add(k, `Enter the ${label}.`);
      else if (whole && !Number.isInteger(n)) add(k, "Enter a whole number.");
      else if (n < lo || n > hi) add(k, `Must be between ${lo.toLocaleString("en-IN")} and ${hi.toLocaleString("en-IN")}.`);
    };

    need("name_tag", "applicant's name");
    if (!v.date_of_birth) add("date_of_birth", "Enter the date of birth.");
    else {
      const age = ageOf(v.date_of_birth);
      if (age < 18 || age > 100) add("date_of_birth", "The applicant must be between 18 and 100 years old.");
    }
    if (!v.state) add("state", "Choose the state.");
    if (!v.city_tier) add("city_tier", "Choose the city type.");
    if (!v.gender) add("gender", "Choose an option.");
    if (!v.marital_status) add("marital_status", "Choose an option.");
    range("dependents", "number of dependents", 0, 15, true);
    if (!v.employment_type) add("employment_type", "Choose what the applicant does.");
    const work = WORK_UI[v.employment_type as string];
    const homemakerEarns = v.employment_type === "Homemaker" && num(v.monthly_income) > 0;
    if (work?.years && (v.employment_type !== "Homemaker" || homemakerEarns)) range("years_in_work", "number of years", 0, 60, true);
    if (v.employment_type === "Farmer") {
      range("farm_land_acres", "land in acres (0 if none)", 0, 10_000);
      if (!v.farm_land_ownership) add("farm_land_ownership", "Choose whether the land is owned or leased.");
      need("farm_activity", "crops or livestock");
    }
    range("monthly_income", "monthly income (0 if none)", 0, 10_000_000);
    if (v.employment_type === "Student" && !v.has_co_applicant)
      add("has_co_applicant", "Students need a co-applicant, usually a parent.");
    for (const p of PEOPLE) {
      if (!(p === "co_" ? v.has_co_applicant : v.has_guarantor)) continue;
      need(`${p}name`, "name");
      if (!v[`${p}relation`]) add(`${p}relation`, "Choose the relation.");
      if (!v[`${p}occupation`]) add(`${p}occupation`, "Choose the occupation.");
      range(`${p}monthly_income`, "monthly income", 0, 10_000_000);
      range(`${p}existing_emi`, "EMIs they pay (0 if none)", 0, 10_000_000);
      if (!v[`${p}no_credit_history`]) {
        if (v[`${p}bureau_score`]) range(`${p}bureau_score`, "CIBIL score", 300, 900, true);
        pre(p, P_COUNTS).forEach((k) => range(k, "number", 0, 100, true));
        pre(p, P_MONEY).forEach((k) => range(k, "amount", 0, 100_000_000));
        for (const m of pre(p, P_MONTHS)) {
          const y = num(v[`${m}__y`] || 0);
          const mo = num(v[`${m}__m`] || 0);
          if (!Number.isInteger(y) || !Number.isInteger(mo) || y < 0 || mo < 0 || mo > 11)
            add(`${m}__y`, "Enter whole years and 0–11 months.");
        }
        if (num(v[`${p}active_loans`]) > num(v[`${p}total_loans`])) add(`${p}active_loans`, "Can't be more than total accounts.");
      }
    }
    if (v.employment_type === "Homemaker" && num(v.monthly_income) > 0) {
      if (!v.home_income_source) add("home_income_source", "Choose where the income comes from.");
      if (!v.income_received_via) add("income_received_via", "Choose how it is received.");
    }
    const biz = BUSINESS.includes(v.employment_type as string);
    if (biz) {
      for (const [k, label] of [["biz_turnover", "annual turnover"], ["biz_avg_balance", "average bank balance"]])
        if (v[k] !== "" && v[k] !== undefined) range(k, label, 0, 10_000_000_000);
      if (v.biz_bounces_6m !== "" && v.biz_bounces_6m !== undefined) range("biz_bounces_6m", "number", 0, 100, true);
      if (v.biz_gst_registered) range("biz_gst_months_filed", "number of months", 0, 12, true);
    }
    if (num(v.monthly_income) + (v.has_co_applicant ? num(v.co_monthly_income) || 0 : 0) <= 0)
      add("monthly_income", "Enter an income for the applicant or the co-applicant.");

    const type = LOAN_TYPES[v.loan_type as string];
    if (!type) add("loan_type", "Choose the loan type.");
    const gWhy = type ? guarantorNeeded(v, collateralOf(v)) : undefined;
    if (gWhy && !v.has_guarantor) add("has_guarantor", `Banks ask for a guarantor here because ${gWhy}.`);
    if (v.loan_type === "Education loan" && !v.has_co_applicant)
      add("loan_type", "Education loans need a co-applicant. Add one in step 1.");
    if (v.loan_type === "Business loan" && (!biz || [v.biz_turnover, v.biz_avg_balance, v.biz_bounces_6m].some((x) => x === "" || x === undefined)))
      add("loan_type", "Business loans need the business details in step 1 (business owners and professionals).");
    if (v.loan_type === "Education loan") {
      need("edu_course", "course");
      need("edu_institute", "institute");
      if (!v.edu_location) add("edu_location", "Choose where the study is.");
      range("edu_course_months", "course length", 6, 72, true);
      range("edu_total_cost", "total cost of the course", 1, 100_000_000);
      if (v.edu_scholarship) range("edu_scholarship", "scholarship", 0, 100_000_000);
      const top = eduMaxLoan(num(v.edu_total_cost), num(v.edu_scholarship) || 0, v.edu_location as string, num(v.loan_amount));
      if (!Number.isNaN(top) && num(v.loan_amount) > top)
        add("loan_amount", `With the student's share (margin) the loan can be at most ₹${Math.floor(top).toLocaleString("en-IN")}.`);
    }
    range("loan_amount", "loan amount", 5000, 50_000_000);
    if (type) {
      const coll = collateralOf(v);
      const amount = num(v.loan_amount);
      if (coll === "none" && type.collateralFreeUpTo && amount > type.collateralFreeUpTo)
        add("collateral_type", `Above ₹${type.collateralFreeUpTo.toLocaleString("en-IN")} this loan needs collateral.`);
      if (coll !== "none") {
        const c = COLLATERAL[coll];
        range("asset_value", c.valueLabel!.toLowerCase(), 1, 200_000_000);
        const cap = maxLtv(coll, amount)!;
        if (amount > (num(v.asset_value) * cap) / 100)
          add("loan_amount", `Lenders give at most ${cap}% of the ${c.valueLabel!.toLowerCase()} (up to ₹${Math.floor((num(v.asset_value) * cap) / 100).toLocaleString("en-IN")}).`);
      }
      const age = ageOf(v.date_of_birth);
      const lo = type.tenure[0];
      const hi = Number.isNaN(age) ? type.tenure[1] : maxTenure(v.loan_type as string, v.employment_type as string, age, coll);
      if (hi < lo) add("tenure_months", "At this age the loan can't be repaid before the age limit banks use.");
      else range("tenure_months", "tenure", lo, hi, true);
    }

    if (v.pan && !/^[A-Z]{3}[ABCFGHLJPTK][A-Z]\d{4}[A-Z]$/.test(String(v.pan_number ?? "").trim().toUpperCase()))
      add("pan_number", "PAN number must look like ABCPE1234F.");
    if (v.aadhaar && !/^\d{4}$/.test(String(v.aadhaar_last4 ?? "").trim()))
      add("aadhaar_last4", "Enter the last 4 digits.");
    if (!v.pan && !v.aadhaar && !ID_DOCS.some((d) => v[d.name])) add("pan", "Tick at least one identity document.");

    if (!v.bureau_consent) add("bureau_consent", "The applicant must agree to the credit check.");
    if (!v.no_credit_history) {
      if (v.bureau_score) range("bureau_score", "CIBIL score", 300, 900, true);
      if (v.card_utilisation) range("card_utilisation", "card use", 0, 100);
      HISTORY_COUNTS.forEach((k) => range(k, "number", 0, 100, true));
      HISTORY_MONEY.forEach((k) => range(k, "amount", 0, 100_000_000));
      for (const m of HISTORY_MONTHS) {
        const y = num(v[`${m}__y`] || 0);
        const mo = num(v[`${m}__m`] || 0);
        if (!Number.isInteger(y) || !Number.isInteger(mo) || y < 0 || mo < 0 || mo > 11)
          add(`${m}__y`, "Enter whole years and 0–11 months.");
      }
      if (num(v.pri_active_loans) > num(v.pri_total_loans)) add("pri_active_loans", "Can't be more than total accounts.");
      if (num(v.sec_active_loans) > num(v.sec_total_loans)) add("sec_active_loans", "Can't be more than total accounts.");
    }
  });

function defaults(a?: Applicant): Values {
  const src: Record<string, unknown> = a ? { name_tag: a.name_tag, ...a.audit, ...a.inputs } : {};
  const out: Values = {};
  for (const k of [...STEP_FIELDS.flat(), "no_credit_history", "homemaker", "aadhaar",
    ...ID_DOCS.map((d) => d.name), ...INCOME_DOCS.map((d) => d.name)]) {
    if (k.includes("__")) continue;
    const v = src[k];
    out[k] = typeof v === "boolean" ? v : v === null || v === undefined ? "" : String(v);
  }
  for (const k of ["no_credit_history", "homemaker", "has_co_applicant", "pan", "aadhaar", "bureau_consent",
    "co_pan", "co_aadhaar", "co_no_credit_history", "has_guarantor", "g_pan", "g_aadhaar", "g_no_credit_history",
    "edu_admission_letter", "biz_gst_registered", "has_kcc",
    ...ID_DOCS.map((d) => d.name), ...INCOME_DOCS.map((d) => d.name)]) out[k] = Boolean(src[k] ?? false);
  for (const m of [...HISTORY_MONTHS, ...pre("co_", P_MONTHS), ...pre("g_", P_MONTHS)]) {
    const total = Number(src[m] ?? 0);
    out[`${m}__y`] = a ? String(Math.floor(total / 12)) : "";
    out[`${m}__m`] = a ? String(total % 12) : "";
  }
  return out;
}

const showEmployer = (v: Values) => {
  const w = WORK_UI[v.employment_type as string];
  return Boolean(w?.employer) && (v.employment_type !== "Homemaker" || Number(v.monthly_income) > 0);
};
const showYears = (v: Values) => {
  const w = WORK_UI[v.employment_type as string];
  return Boolean(w?.years) && (v.employment_type !== "Homemaker" || Number(v.monthly_income) > 0);
};

function personPayload(v: Values, p: string) {
  const none = v[`${p}no_credit_history`] === true;
  return {
    [`${p}name`]: String(v[`${p}name`]).trim(),
    [`${p}relation`]: v[`${p}relation`],
    [`${p}occupation`]: v[`${p}occupation`],
    [`${p}monthly_income`]: Number(v[`${p}monthly_income`] || 0),
    [`${p}existing_emi`]: Number(v[`${p}existing_emi`] || 0),
    [`${p}pan`]: v[`${p}pan`] === true,
    [`${p}aadhaar`]: v[`${p}aadhaar`] === true,
    [`${p}no_credit_history`]: none,
    [`${p}bureau_score`]: none || !v[`${p}bureau_score`] ? null : Number(v[`${p}bureau_score`]),
    ...Object.fromEntries(pre(p, [...P_COUNTS, ...P_MONEY]).map((k) => [k, none ? 0 : Number(v[k] || 0)])),
    ...Object.fromEntries(pre(p, P_MONTHS).map((m) => [m, none ? 0 : Number(v[`${m}__y`] || 0) * 12 + Number(v[`${m}__m`] || 0)])),
  };
}

function toPayload(v: Values): ApplicantInput {
  const noHistory = v.no_credit_history === true;
  const n = (k: string) => (noHistory ? 0 : Number(v[k] || 0));
  const coll = collateralOf(v);
  const out: Record<string, unknown> = {
    name_tag: String(v.name_tag).trim(),
    date_of_birth: v.date_of_birth,
    state: v.state,
    gender: v.gender,
    homemaker: v.employment_type === "Homemaker",
    marital_status: v.marital_status,
    dependents: Number(v.dependents),
    city_tier: v.city_tier,
    employment_type: v.employment_type,
    employer_or_business: showEmployer(v) ? String(v.employer_or_business ?? "").trim() : "",
    years_in_work: showYears(v) ? Number(v.years_in_work) : 0,
    ...(v.employment_type === "Farmer"
      ? { farm_land_acres: Number(v.farm_land_acres), farm_land_ownership: v.farm_land_ownership,
          farm_activity: String(v.farm_activity).trim(), has_kcc: v.has_kcc === true }
      : {}),
    monthly_income: Number(v.monthly_income),
    ...(v.employment_type === "Homemaker" && Number(v.monthly_income) > 0
      ? { home_income_source: v.home_income_source, income_received_via: v.income_received_via }
      : {}),
    has_co_applicant: v.has_co_applicant === true,
    ...(v.has_co_applicant ? personPayload(v, "co_") : {}),
    has_guarantor: v.has_guarantor === true,
    ...(v.has_guarantor ? personPayload(v, "g_") : {}),
    ...(BUSINESS.includes(v.employment_type as string) && v.biz_turnover !== ""
      ? {
          biz_turnover: Number(v.biz_turnover),
          biz_avg_balance: v.biz_avg_balance === "" ? null : Number(v.biz_avg_balance),
          biz_bounces_6m: v.biz_bounces_6m === "" ? null : Number(v.biz_bounces_6m),
          biz_gst_registered: v.biz_gst_registered === true,
          biz_gst_months_filed: v.biz_gst_registered ? Number(v.biz_gst_months_filed || 0) : 0,
        }
      : {}),
    ...(v.loan_type === "Education loan"
      ? {
          edu_course: String(v.edu_course).trim(),
          edu_institute: String(v.edu_institute).trim(),
          edu_location: v.edu_location,
          edu_course_months: Number(v.edu_course_months),
          edu_total_cost: Number(v.edu_total_cost),
          edu_scholarship: Number(v.edu_scholarship || 0),
          edu_admission_letter: v.edu_admission_letter === true,
        }
      : {}),
    loan_type: v.loan_type,
    loan_purpose: String(v.loan_purpose ?? "").trim(),
    loan_amount: Number(v.loan_amount),
    collateral_type: coll,
    asset_value: coll !== "none" ? Number(v.asset_value) : null,
    tenure_months: Number(v.tenure_months),
    pan: v.pan === true,
    pan_number: v.pan ? String(v.pan_number).trim().toUpperCase() : "",
    aadhaar: v.aadhaar === true,
    aadhaar_last4: v.aadhaar ? String(v.aadhaar_last4).trim() : "",
    bureau_consent: v.bureau_consent === true,
    no_credit_history: noHistory,
    bureau_score: noHistory || !v.bureau_score ? null : Number(v.bureau_score),
    card_utilisation: noHistory || !v.card_utilisation ? null : Number(v.card_utilisation),
  };
  for (const d of [...ID_DOCS, ...INCOME_DOCS]) out[d.name] = v[d.name] === true;
  for (const k of [...HISTORY_COUNTS, ...HISTORY_MONEY]) out[k] = n(k);
  for (const m of HISTORY_MONTHS) out[m] = noHistory ? 0 : Number(v[`${m}__y`] || 0) * 12 + Number(v[`${m}__m`] || 0);
  return out as ApplicantInput;
}

const INPUT =
  "w-full rounded-md border border-border bg-page px-3 py-2 text-[16px] disabled:bg-card disabled:text-muted aria-[invalid=true]:border-declined";

type Reg = UseFormRegister<Values>;

function Err({ msg }: { msg?: string }) {
  return msg ? <p className="mt-1 text-[14px] text-declined">{msg}</p> : null;
}

function Text({ name, label, reg, err, type = "text", hint, unit, disabled, ...rest }: {
  name: string; label: string; reg: Reg; err?: string; type?: string; hint?: string; unit?: string; disabled?: boolean;
} & React.InputHTMLAttributes<HTMLInputElement>) {
  return (
    <div>
      <label htmlFor={`f-${name}`} className="mb-1 block text-[15px] font-medium">
        {label}
        {unit && <span className="font-normal text-muted"> ({unit})</span>}
      </label>
      <input id={`f-${name}`} type={type} inputMode={type === "number" ? "decimal" : undefined} {...reg(name)}
        disabled={disabled} aria-invalid={!!err} className={INPUT} {...rest} />
      {hint && <p className="mt-1 text-[14px] text-muted">{hint}</p>}
      <Err msg={err} />
    </div>
  );
}

function Select({ name, label, reg, err, options, hint }: {
  name: string; label: string; reg: Reg; err?: string; options: (string | [string, string])[]; hint?: string;
}) {
  return (
    <div>
      <label htmlFor={`f-${name}`} className="mb-1 block text-[15px] font-medium">{label}</label>
      <select id={`f-${name}`} {...reg(name)} aria-invalid={!!err} className={INPUT}>
        <option value="">Choose…</option>
        {options.map((o) => {
          const [value, text] = typeof o === "string" ? [o, o] : o;
          return <option key={value} value={value}>{text}</option>;
        })}
      </select>
      {hint && <p className="mt-1 text-[14px] text-muted">{hint}</p>}
      <Err msg={err} />
    </div>
  );
}

function Tick({ name, label, reg, disabled, children }: { name: string; label: string; reg: Reg; disabled?: boolean; children?: React.ReactNode }) {
  return (
    <div className="rounded-md border border-border px-3 py-2.5">
      <label className="flex items-center gap-3">
        <input type="checkbox" {...reg(name)} disabled={disabled} className="size-4 accent-primary" />
        <span className="text-[16px]">{label}</span>
      </label>
      {children && <div className="mt-2 pl-7">{children}</div>}
    </div>
  );
}

function Duration({ name, label, reg, err, disabled }: { name: string; label: string; reg: Reg; err?: string; disabled?: boolean }) {
  return (
    <div>
      <span className="mb-1 block text-[15px] font-medium">{label}</span>
      <div className="flex gap-2">
        {(["y", "m"] as const).map((part) => (
          <label key={part} className="flex flex-1 items-center gap-2">
            <input type="number" min={0} max={part === "m" ? 11 : undefined} inputMode="numeric" {...reg(`${name}__${part}`)}
              disabled={disabled} aria-invalid={part === "y" && !!err} className={INPUT}
              aria-label={`${label}, ${part === "y" ? "years" : "months"}`} />
            <span className="text-[14px] text-muted">{part === "y" ? "yr" : "mo"}</span>
          </label>
        ))}
      </div>
      <Err msg={err} />
    </div>
  );
}

function PersonBasics({ p, who, relations, reg, e }: {
  p: string; who: string; relations: string[]; reg: Reg; e: (n: string) => string | undefined;
}) {
  return (
    <div className={grid}>
      <Text name={`${p}name`} label={`Full name of the ${who}`} reg={reg} err={e(`${p}name`)} autoComplete="off" />
      <Select name={`${p}relation`} label="Relation to the applicant" reg={reg} err={e(`${p}relation`)} options={relations} />
      <Select name={`${p}occupation`} label={`Occupation of the ${who}`} reg={reg} err={e(`${p}occupation`)} options={EMPLOYMENT} />
      <Text name={`${p}monthly_income`} label={`Monthly take-home income of the ${who}`} unit="₹" type="number" min={0} reg={reg}
        err={e(`${p}monthly_income`)} />
      <Text name={`${p}existing_emi`} label={`EMIs the ${who} already pays each month`} unit="₹" type="number" min={0} reg={reg}
        err={e(`${p}existing_emi`)} hint="Enter 0 if none" />
      <div>
        <span className="mb-1 block text-[15px] font-medium">KYC of the {who}</span>
        <div className="grid grid-cols-2 gap-3">
          <Tick name={`${p}pan`} label="PAN card" reg={reg} />
          <Tick name={`${p}aadhaar`} label="Aadhaar" reg={reg} />
        </div>
      </div>
    </div>
  );
}

/** The co-applicant's or guarantor's CIBIL report: the same summary lines as the applicant's. */
function PersonReport({ p, who, reg, e, none }: {
  p: string; who: string; reg: Reg; e: (n: string) => string | undefined; none: boolean;
}) {
  const t = (k: string, label: string, unit?: string) => (
    <Text name={p + k} label={label} unit={unit} type="number" min={0} reg={reg} err={e(p + k)} disabled={none} />
  );
  return (
    <>
      <Tick name={`${p}no_credit_history`} label={`No credit history (${who})`} reg={reg} />
      <div className={grid}>
        <Text name={`${p}bureau_score`} label={`CIBIL score of the ${who}`} type="number" min={300} max={900} reg={reg}
          err={e(`${p}bureau_score`)} disabled={none} hint="Leave blank if the report shows no score (NH or NA)." />
        {t("enquiries", "Credit enquiries", "last 6 months")}
        {t("total_loans", "Accounts in total")}
        {t("active_loans", "Accounts open now")}
        {t("overdue_loans", "Accounts overdue now")}
        {t("outstanding", "Current balance across accounts", "₹")}
        {t("sanctioned", "Total sanctioned amount", "₹")}
        {t("missed_payment_loans_6m", "Accounts with a missed payment", "last 6 months")}
        {t("new_loans_6m", "Accounts opened", "last 6 months")}
        {t("late_30_12m", "Payments 30+ days late (DPD 30+)", "last 12 months")}
        {t("late_90_24m", "Payments 90+ days late (DPD 90+)", "last 24 months")}
        {t("written_off_settled", "Accounts written off or settled")}
        <Duration name={`${p}credit_history_months`} label="Age of oldest account" reg={reg} err={e(`${p}credit_history_months__y`)} disabled={none} />
        <Duration name={`${p}avg_loan_age_months`} label="Average age of accounts" reg={reg} err={e(`${p}avg_loan_age_months__y`)} disabled={none} />
      </div>
    </>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <fieldset className="space-y-4">
      <legend className="mb-3 text-[16px] font-semibold">{title}</legend>
      {children}
    </fieldset>
  );
}

const grid = "grid gap-5 md:grid-cols-2";

export default function ApplicantForm({ applicant }: { applicant?: Applicant }) {
  const router = useRouter();
  const [step, setStep] = useState(1);
  const save = useSaveApplicant(applicant?.id);
  const form = useForm<Values>({
    resolver: zodResolver(schema) as unknown as Resolver<Values>,
    defaultValues: defaults(applicant),
  });
  const { register: reg, watch, trigger, handleSubmit, formState } = form;
  const errors = formState.errors as Record<string, { message?: string } | undefined>;
  const e = (n: string) => errors[n]?.message;

  const v = watch();
  const noHistory = v.no_credit_history === true;
  const type = LOAN_TYPES[v.loan_type as string];
  const coll = collateralOf(v);
  const amount = Number(v.loan_amount) || 0;
  const range = type ? rateRange(v.loan_type as string, coll) : undefined;
  const score = !noHistory && v.bureau_score ? Number(v.bureau_score) : null;
  const coScore = v.has_co_applicant && v.co_bureau_score ? Number(v.co_bureau_score) : null;
  const rate = type ? price(v.loan_type as string, coll, score, coScore) : undefined;
  const age = ageOf(v.date_of_birth);
  const tenureMax = type && !Number.isNaN(age) ? maxTenure(v.loan_type as string, v.employment_type as string, age, coll) : undefined;
  const isEdu = v.loan_type === "Education loan";
  const moratorium = isEdu ? (Number(v.edu_course_months) || 0) + EDU_GRACE_MONTHS : 0;
  const repayAmount = amount * (1 + ((rate ?? 0) / 100) * (moratorium / 12));
  const newEmi = emi(repayAmount, rate ?? 0, Number(v.tenure_months) || 0);
  const coNone = v.co_no_credit_history === true;
  const work = WORK_UI[v.employment_type as string];
  const gNeeded = LOAN_TYPES[v.loan_type as string] ? guarantorNeeded(v, coll) : undefined;
  const eduTop = isEdu && Number(v.edu_total_cost)
    ? eduMaxLoan(Number(v.edu_total_cost), Number(v.edu_scholarship) || 0, v.edu_location as string, amount) : undefined;
  const assetValue = coll && coll !== "none" ? Number(v.asset_value) || 0 : 0;
  const ltvCap = coll && coll !== "none" ? maxLtv(coll, amount) : undefined;

  // A new loan type starts on its default collateral.
  const { setValue } = form;
  useEffect(() => {
    const t = LOAN_TYPES[v.loan_type as string];
    if (t && !t.collateral.includes(v.collateral_type as string)) setValue("collateral_type", t.collateral[0]);
  }, [v.loan_type, v.collateral_type, setValue]);
  const existingEmi = noHistory ? 0 : Number(v.pri_emi) || 0;
  const withCo = v.has_co_applicant === true;
  const income = (Number(v.monthly_income) || 0) + (withCo ? Number(v.co_monthly_income) || 0 : 0);
  const otherEmi = existingEmi + (withCo ? Number(v.co_existing_emi) || 0 : 0);
  const foir = income ? ((newEmi + otherEmi) / income) * 100 : 0;

  const next = async () => {
    if (await trigger(STEP_FIELDS[step - 1], { shouldFocus: true })) setStep(step + 1);
  };
  const submit = handleSubmit((values) =>
    save.mutate(toPayload(values), { onSuccess: (a) => router.push(`/applicants/${a.id}`) }),
  );

  return (
    <form
      // Enter on steps 1-3 moves to the next step instead of saving.
      onSubmit={(ev) => (step < 4 ? (ev.preventDefault(), next()) : submit(ev))}
      noValidate
      className="rounded-lg border border-border"
    >
      <ol className="flex border-b border-border bg-card" aria-label="Form steps">
        {STEPS.map((name, i) => {
          const n = i + 1;
          const state = n < step ? "done" : n === step ? "current" : "todo";
          return (
            <li key={name} aria-current={state === "current" ? "step" : undefined}
              className={`flex flex-1 items-center gap-2 px-3 py-4 text-[15px] sm:px-5 ${state === "current" ? "font-semibold text-primary" : "text-muted"}`}>
              <span className={`flex size-7 shrink-0 items-center justify-center rounded-full text-[13px] ${
                state === "current" ? "bg-primary text-white" : state === "done" ? "bg-approved-bg text-approved" : "border border-border"}`}>
                {state === "done" ? <Check size={14} aria-hidden /> : n}
              </span>
              <span className={state === "current" ? "" : "sr-only sm:not-sr-only"}>{name}</span>
            </li>
          );
        })}
      </ol>

      <div className="space-y-8 p-4 sm:p-6 lg:p-8">
        {step === 1 && (
          <>
            <Section title="Applicant">
              <div className={grid}>
                <div className="md:col-span-2"><Text name="name_tag" label="Full name" reg={reg} err={e("name_tag")} autoComplete="off" /></div>
                <Text name="date_of_birth" label="Date of birth" type="date" reg={reg} err={e("date_of_birth")}
                  max={new Date().toISOString().slice(0, 10)} />
                <Select name="gender" label="Gender" reg={reg} err={e("gender")} options={["Woman", "Man", "Other", "Prefer not to say"]} />
                <Select name="state" label="State of residence" reg={reg} err={e("state")} options={STATES} />
                <Select name="city_tier" label="City type" reg={reg} err={e("city_tier")}
                  options={["Tier 1", "Tier 2", "Tier 3"]} />
                <Select name="marital_status" label="Marital status" reg={reg} err={e("marital_status")}
                  options={["Single", "Married", "Divorced", "Widowed"]} />
                <Text name="dependents" label="Dependents" type="number" min={0} reg={reg} err={e("dependents")}
                  hint="People who rely on the applicant's income" />
              </div>
            </Section>
            <Section title="Work and income">
              <div className={grid}>
                <Select name="employment_type" label="Occupation" reg={reg} err={e("employment_type")} options={EMPLOYMENT} />
                <Text name="monthly_income" label={work?.income ?? "Monthly take-home income"} unit="₹" type="number" min={0} reg={reg}
                  err={e("monthly_income")} hint={work?.incomeHint ?? "Enter 0 if the applicant has no income of their own"} />
                {showEmployer(v) && (
                  <Text name="employer_or_business" label={work!.employer!} reg={reg} err={e("employer_or_business")} hint="Optional" />
                )}
                {showYears(v) && (
                  <Text name="years_in_work" label={work!.years!} type="number" min={0} reg={reg} err={e("years_in_work")} />
                )}
                {v.employment_type === "Homemaker" && Number(v.monthly_income) > 0 && (
                  <>
                    <Select name="home_income_source" label="Where the income comes from" reg={reg} err={e("home_income_source")}
                      options={HOME_INCOME} />
                    <Select name="income_received_via" label="How it is received" reg={reg} err={e("income_received_via")}
                      options={RECEIVED_VIA} />
                  </>
                )}
              </div>
            </Section>
            {v.employment_type === "Farmer" && (
              <Section title="Farm">
                <div className={grid}>
                  <Text name="farm_land_acres" label="Land cultivated" unit="acres" type="number" step="0.1" min={0} reg={reg}
                    err={e("farm_land_acres")} hint="Enter 0 for livestock only" />
                  <Select name="farm_land_ownership" label="Land owned or leased" reg={reg} err={e("farm_land_ownership")}
                    options={["Owned", "Leased", "Owned and leased"]} />
                  <Text name="farm_activity" label="Crops or livestock" reg={reg} err={e("farm_activity")} placeholder="e.g. Wheat and soybean, dairy" />
                  <Tick name="has_kcc" label="Has a Kisan Credit Card" reg={reg} />
                </div>
              </Section>
            )}
            {BUSINESS.includes(v.employment_type as string) && (
              <Section title="Business details">
                <p className="text-[14px] text-muted">
                  From the bank statement (last 6 months) and GST returns, shared by the applicant through an Account
                  Aggregator. Needed for business loans; for other loans they let CreditSaathi take a second look.
                </p>
                <div className={grid}>
                  <Text name="biz_turnover" label="Annual turnover" unit="₹" type="number" min={0} reg={reg} err={e("biz_turnover")} />
                  <Text name="biz_avg_balance" label="Average bank balance" unit="₹" type="number" min={0} reg={reg}
                    err={e("biz_avg_balance")} hint="Average of the month-end balances" />
                  <Text name="biz_bounces_6m" label="Bounced cheques or EMIs" unit="last 6 months" type="number" min={0} reg={reg}
                    err={e("biz_bounces_6m")} />
                  <Tick name="biz_gst_registered" label="Registered for GST" reg={reg}>
                    {v.biz_gst_registered && <Text name="biz_gst_months_filed" label="Months of the last 12 with GST returns filed"
                      type="number" min={0} max={12} reg={reg} err={e("biz_gst_months_filed")} />}
                  </Tick>
                </div>
              </Section>
            )}
            <Section title="Co-applicant">
              <Tick name="has_co_applicant" label="Add a co-applicant" reg={reg} />
              <p className="text-[14px] text-muted">
                A co-applicant shares the loan and repays it from the first EMI; their income counts towards affordability.
                Required for students and education loans, optional otherwise.
              </p>
              <Err msg={e("has_co_applicant")} />
              {withCo && <PersonBasics p="co_" who="co-applicant" relations={CO_RELATIONS} reg={reg} e={e} />}
              {withCo && <p className="text-[14px] text-muted">Their credit report is asked for in step 4.</p>}
            </Section>
          </>
        )}

        {step === 2 && (
          <Section title="Loan requested">
            <div className={grid}>
              <Select name="loan_type" label="Loan type" reg={reg} err={e("loan_type")} options={Object.keys(LOAN_TYPES)} />
              <Text name="loan_purpose" label="What the loan is for" reg={reg} err={e("loan_purpose")} hint="Optional" />
              <Text name="loan_amount" label="Loan amount" unit="₹" type="number" min={0} reg={reg} err={e("loan_amount")} />
              {type && (
                <Select name="collateral_type" label="Security for the loan" reg={reg} err={e("collateral_type")}
                  options={type.collateral.map((c) => [c, COLLATERAL[c].label] as [string, string])}
                  hint={type.collateralFreeUpTo ? `No collateral needed up to ₹${type.collateralFreeUpTo.toLocaleString("en-IN")} (government credit guarantee)` : undefined} />
              )}
              {coll && coll !== "none" && (
                <Text name="asset_value" label={COLLATERAL[coll].valueLabel!} unit="₹" type="number" min={0} reg={reg}
                  err={e("asset_value")} hint={ltvCap ? `Lenders lend up to ${ltvCap}% of this` : undefined} />
              )}
              <Text name="tenure_months" label={isEdu ? "Repayment period" : "Tenure"} unit="months" type="number" min={type?.tenure[0] ?? 3}
                max={tenureMax ?? 360} reg={reg} err={e("tenure_months")}
                hint={type ? `${type.tenure[0]} to ${tenureMax ?? type.tenure[1]} months${tenureMax !== undefined && tenureMax < type.tenure[1] ? ", limited by the applicant's age" : ""}` : undefined} />
            </div>
            {isEdu && (
              <div className={grid}>
                <Text name="edu_course" label="Course" reg={reg} err={e("edu_course")} placeholder="e.g. B.Tech, MBA, B.Sc Nursing" />
                <Text name="edu_institute" label="Institute" reg={reg} err={e("edu_institute")} />
                <Select name="edu_location" label="Where" reg={reg} err={e("edu_location")} options={[["India", "In India"], ["Abroad", "Abroad"]]} />
                <Text name="edu_course_months" label="Course length" unit="months" type="number" min={6} max={72} reg={reg} err={e("edu_course_months")} />
                <Text name="edu_total_cost" label="Total cost of the course" unit="₹" type="number" min={0} reg={reg}
                  err={e("edu_total_cost")} hint="Fees, hostel, books and travel, as in the institute's fee schedule" />
                <Text name="edu_scholarship" label="Scholarship" unit="₹" type="number" min={0} reg={reg} err={e("edu_scholarship")}
                  hint={eduTop !== undefined ? `Loan can be up to ${money(Math.max(0, Math.floor(eduTop)))} after the student's share` : "Optional"} />
                <div className="md:col-span-2"><Tick name="edu_admission_letter" label="Admission letter from the institute received" reg={reg} /></div>
              </div>
            )}
            <dl className="grid gap-4 rounded-md bg-card px-4 py-4 sm:grid-cols-4">
              <Figure label="Interest rate" value={rate ? `${rate}% a year` : "–"} />
              <Figure label="Monthly EMI" value={newEmi ? money(Math.round(newEmi)) : "–"} />
              <Figure label="Loan-to-value"
                value={!type ? "–" : coll === "none" ? "No collateral" : assetValue ? `${((amount / assetValue) * 100).toFixed(1)}%` : "–"} />
              <Figure label={withCo ? "EMIs as share of combined income" : "EMIs as share of income"} value={foir ? `${foir.toFixed(0)}%` : "–"}
                warn={foir > MAX_FOIR} />
            </dl>
            {isEdu && moratorium > EDU_GRACE_MONTHS && (
              <p className="text-[14px] text-muted">
                Repayment starts after {moratorium} months (course plus one year). Simple interest until then makes the
                amount to repay {money(Math.round(repayAmount))}; the EMI above is on that amount, over the tenure.
              </p>
            )}
            {range && (
              <p className="text-[14px] text-muted">
                Rates for this loan run from {range[0]}% to {range[1]}% a year. The rate is set from the CIBIL score
                {score === null && coScore === null ? " in step 4; until then it shows the middle of the range" : ""}.
              </p>
            )}
          </Section>
        )}

        {step === 3 && (
          <>
            <Section title="Identity and address proof">
              <div className={grid}>
                <Tick name="pan" label="PAN card" reg={reg}>
                  {v.pan && <Text name="pan_number" label="PAN number" reg={reg} err={e("pan_number")} maxLength={10}
                    className={`${INPUT} uppercase`} placeholder="ABCPE1234F" autoComplete="off" />}
                </Tick>
                <Tick name="aadhaar" label="Aadhaar" reg={reg}>
                  {v.aadhaar && <Text name="aadhaar_last4" label="Last 4 digits" reg={reg} err={e("aadhaar_last4")}
                    maxLength={4} inputMode="numeric" autoComplete="off" />}
                </Tick>
                {ID_DOCS.map((d) => <Tick key={d.name} name={d.name} label={d.label} reg={reg} />)}
              </div>
              <Err msg={e("pan")} />
            </Section>
            <Section title={v.employment_type === "Student" ? "Income proof of the co-applicant" : "Income proof"}>
              <p className="text-[14px] text-muted">
                {v.employment_type === "Student"
                  ? "Students repay from the co-applicant's income, so the bank asks for theirs."
                  : "Tick what the applicant gives. Banks need at least one; ticked documents of an earning co-applicant also count."}
              </p>
              <div className={grid}>
                {INCOME_DOCS.filter((d) => (work?.docs ?? INCOME_DOCS.map((x) => x.name)).includes(d.name)).map((d) => (
                  <Tick key={d.name} name={d.name} label={d.label} reg={reg} />
                ))}
              </div>
            </Section>
          </>
        )}

        {step === 4 && (
          <>
            <div className={grid}>
              <div>
                <Tick name="bureau_consent" label="Applicant agrees to a credit bureau check" reg={reg} />
                <Err msg={e("bureau_consent")} />
              </div>
              <Tick name="no_credit_history" label="No credit history (never had a loan or credit card)" reg={reg} />
              <Text name="bureau_score" label="CIBIL score" type="number" min={300} max={900} reg={reg} err={e("bureau_score")}
                disabled={noHistory} hint="Leave blank if the report shows no score (NH or NA)." />
              <Text name="card_utilisation" label="Credit card use" unit="% of limit" type="number" min={0} max={100} reg={reg}
                err={e("card_utilisation")} disabled={noHistory} hint="Optional. Leave blank if the applicant has no credit card." />
            </div>
            <fieldset disabled={noHistory} className="space-y-8 disabled:opacity-60">
              <Section title="Loans and cards in the applicant's name">
                <div className={grid}>
                  <Text name="pri_total_loans" label="Total accounts" type="number" min={0} reg={reg} err={e("pri_total_loans")} />
                  <Text name="pri_active_loans" label="Open accounts" type="number" min={0} reg={reg} err={e("pri_active_loans")} />
                  <Text name="pri_overdue_loans" label="Accounts overdue now" type="number" min={0} reg={reg} err={e("pri_overdue_loans")} />
                  <Text name="pri_outstanding" label="Current balance across accounts" unit="₹" type="number" min={0} reg={reg} err={e("pri_outstanding")} />
                  <Text name="pri_sanctioned" label="Total sanctioned amount" unit="₹" type="number" min={0} reg={reg} err={e("pri_sanctioned")} />
                  <Text name="amount_overdue" label="Amount overdue" unit="₹" type="number" min={0} reg={reg} err={e("amount_overdue")}
                    hint="Total unpaid past due date; 0 if none" />
                  <Text name="pri_emi" label="EMIs paid each month" unit="₹" type="number" min={0} reg={reg} err={e("pri_emi")} />
                </div>
              </Section>
              <Section title="Loans where the applicant is co-applicant or guarantor">
                <div className={grid}>
                  <Text name="sec_total_loans" label="Total accounts" type="number" min={0} reg={reg} err={e("sec_total_loans")} />
                  <Text name="sec_active_loans" label="Open accounts" type="number" min={0} reg={reg} err={e("sec_active_loans")} />
                  <Text name="sec_overdue_loans" label="Accounts overdue now" type="number" min={0} reg={reg} err={e("sec_overdue_loans")} />
                  <Text name="sec_outstanding" label="Current balance" unit="₹" type="number" min={0} reg={reg} err={e("sec_outstanding")} />
                  <Text name="sec_sanctioned" label="Sanctioned amount" unit="₹" type="number" min={0} reg={reg} err={e("sec_sanctioned")} />
                  <Text name="sec_emi" label="Monthly EMI" unit="₹" type="number" min={0} reg={reg} err={e("sec_emi")} />
                </div>
              </Section>
              <Section title="Repayment record">
                <div className={grid}>
                  <Text name="missed_payment_loans_6m" label="Accounts with a missed payment, last 6 months" type="number" min={0} reg={reg} err={e("missed_payment_loans_6m")} />
                  <Text name="late_30_12m" label="Payments 30+ days late (DPD 30+), last 12 months" type="number" min={0} reg={reg} err={e("late_30_12m")} />
                  <Text name="late_90_24m" label="Payments 90+ days late (DPD 90+), last 24 months" type="number" min={0} reg={reg} err={e("late_90_24m")} />
                  <Text name="written_off_settled" label="Accounts written off or settled" type="number" min={0} reg={reg} err={e("written_off_settled")} />
                </div>
              </Section>
              <Section title="Account age and enquiries">
                <div className={grid}>
                  <Duration name="credit_history_months" label="Age of oldest account" reg={reg} err={e("credit_history_months__y")} disabled={noHistory} />
                  <Duration name="avg_loan_age_months" label="Average age of accounts" reg={reg} err={e("avg_loan_age_months__y")} disabled={noHistory} />
                  <Text name="new_loans_6m" label="Accounts opened, last 6 months" type="number" min={0} reg={reg} err={e("new_loans_6m")} />
                  <Text name="enquiries" label="Credit enquiries, last 6 months" type="number" min={0} reg={reg} err={e("enquiries")} />
                </div>
              </Section>
            </fieldset>
            <p className="border-t border-border pt-4 text-[14px] text-muted">
              Copy these from the applicant&apos;s CIBIL report. In a live system they would come from the bureau with the
              applicant&apos;s consent.
            </p>
            {withCo && (
              <Section title="Co-applicant's credit report">
                <p className="text-[14px] text-muted">
                  CreditSaathi scores the co-applicant as a borrower too. If the applicant falls short, the loan can be approved on the
                  co-applicant when their own income covers the EMIs.
                </p>
                <PersonReport p="co_" who="co-applicant" reg={reg} e={e} none={coNone} />
              </Section>
            )}
            <Section title="Guarantor">
              <Tick name="has_guarantor" label="Add a guarantor" reg={reg} />
              <p className="text-[14px] text-muted">
                {gNeeded
                  ? `Required: banks ask for a guarantor here because ${gNeeded}.`
                  : "Optional for this loan. Not needed for loans against gold, deposits, policies, shares or the vehicle or product bought, education loans up to ₹7.5 lakh, or collateral-free business loans."}{" "}
                A guarantor pays only if the borrower defaults, so their income is not added to affordability; their credit
                report is checked and they must be able to pay the EMI from their own income.
              </p>
              <Err msg={e("has_guarantor")} />
              {v.has_guarantor === true && (
                <>
                  <PersonBasics p="g_" who="guarantor" relations={GUARANTOR_RELATIONS} reg={reg} e={e} />
                  <h3 className="pt-2 text-[15px] font-semibold">Guarantor&apos;s credit report</h3>
                  <PersonReport p="g_" who="guarantor" reg={reg} e={e} none={v.g_no_credit_history === true} />
                </>
              )}
            </Section>
          </>
        )}

        {save.error && <ErrorNote>{save.error instanceof ApiError ? save.error.message : "Saving failed. Try again."}</ErrorNote>}

        <div className="flex items-center justify-between border-t border-border pt-6">
          <Button type="button" variant="secondary" onClick={() => setStep(step - 1)} disabled={step === 1}>Back</Button>
          <span className="text-[14px] text-muted">Step {step} of 4</span>
          {step < 4 ? (
            <Button key="next" type="button" onClick={next}>Next</Button>
          ) : (
            // Separate key: reusing the Next button's DOM node would submit the form on the click that opens step 4.
            <Button key="submit" type="submit" disabled={save.isPending}>
              {save.isPending ? "Scoring…" : applicant ? "Save changes" : "Score applicant"}
            </Button>
          )}
        </div>
      </div>
    </form>
  );
}

function Figure({ label, value, warn = false }: { label: string; value: string; warn?: boolean }) {
  return (
    <div>
      <dt className="text-[14px] text-muted">{label}</dt>
      <dd className={`tabular text-[20px] font-semibold ${warn ? "text-declined" : ""}`}>{value}</dd>
    </div>
  );
}
