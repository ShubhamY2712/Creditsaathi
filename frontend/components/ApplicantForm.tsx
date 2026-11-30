"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Check } from "lucide-react";
import { useRouter } from "next/navigation";
import { useMemo, useState } from "react";
import { type Resolver, useForm, type UseFormRegister } from "react-hook-form";
import { z } from "zod";
import { type Applicant, type ApplicantInput, type Field, type Meta, ApiError, useSaveApplicant } from "@/lib/api";
import { ltv, money } from "@/lib/format";
import { Button, ErrorNote } from "./ui";

type Values = Record<string, string | boolean>;

const NUMERIC = new Set<Field["type"]>(["money", "integer"]);
const HISTORY_SKIP = new Set(["no_credit_history"]); // step-4 fields that the "no credit history" switch doesn't clear

/** Build the Zod schema from GET /meta/fields so limits always match the backend. */
function buildSchema(fields: Field[]) {
  const shape: Record<string, z.ZodTypeAny> = {};
  for (const f of fields) {
    if (f.type === "calculated") continue;
    if (f.type === "boolean" || f.type === "switch") shape[f.name] = z.boolean().optional();
    else if (f.type === "months") {
      shape[`${f.name}__y`] = z.string().optional();
      shape[`${f.name}__m`] = z.string().optional();
    } else shape[f.name] = z.string().optional(); // disabled inputs come through as undefined
  }
  return z.object(shape).superRefine((v, ctx) => {
    const add = (path: string, message: string) => ctx.addIssue({ code: "custom", path: [path], message });
    const noHistory = v.no_credit_history === true;
    for (const f of fields) {
      const inHistory = f.step === 4 && !HISTORY_SKIP.has(f.name);
      if (noHistory && inHistory) continue;
      const val = v[f.name] as string | undefined;
      if (f.type === "text" && !val?.trim()) add(f.name, `Enter the ${f.label.toLowerCase()}.`);
      if (f.type === "select" && !val) add(f.name, `Choose the ${f.label.toLowerCase()}.`);
      if (f.type === "date") {
        if (!val) add(f.name, "Enter the date of birth.");
        else {
          const age = (Date.now() - new Date(val).getTime()) / (365.25 * 864e5);
          if (age < 18 || age > 100) add(f.name, "The applicant must be between 18 and 100 years old.");
        }
      }
      if (NUMERIC.has(f.type)) {
        if (f.name === "bureau_score" && !val) continue; // blank = no bureau score
        const n = Number(val);
        if (val === "" || val === undefined || Number.isNaN(n)) add(f.name, `Enter the ${f.label.toLowerCase()}.`);
        else if (f.type === "integer" && !Number.isInteger(n)) add(f.name, "Enter a whole number.");
        else if (f.min !== null && n < f.min) add(f.name, `Must be at least ${f.unit === "INR" ? money(f.min) : f.min}.`);
        else if (f.max !== null && n > f.max) add(f.name, `Must be at most ${f.unit === "INR" ? money(f.max) : f.max}.`);
      }
      if (f.type === "months") {
        const y = Number(v[`${f.name}__y`] || 0);
        const m = Number(v[`${f.name}__m`] || 0);
        if (!Number.isInteger(y) || !Number.isInteger(m) || y < 0 || m < 0 || m > 11)
          add(`${f.name}__y`, "Enter whole years and 0–11 months.");
        else if (f.max !== null && y * 12 + m > f.max) add(`${f.name}__y`, `Must be at most ${f.max / 12} years.`);
      }
    }
    if (Number(v.loan_amount) > Number(v.asset_cost)) add("loan_amount", "The loan can't be more than the vehicle cost.");
  });
}

function defaults(fields: Field[], a?: Applicant): Values {
  const src: Record<string, unknown> = a ? { name_tag: a.name_tag, ...a.audit, ...a.inputs } : {};
  const out: Values = {};
  for (const f of fields) {
    const v = src[f.name];
    if (f.type === "calculated") continue;
    if (f.type === "boolean" || f.type === "switch") out[f.name] = Boolean(v ?? false);
    else if (f.type === "months") {
      const m = Number(v ?? 0);
      out[`${f.name}__y`] = a ? String(Math.floor(m / 12)) : "";
      out[`${f.name}__m`] = a ? String(m % 12) : "";
    } else out[f.name] = v === null || v === undefined ? "" : String(v);
  }
  return out;
}

function toPayload(fields: Field[], v: Values): ApplicantInput {
  const out: Record<string, unknown> = {};
  const noHistory = v.no_credit_history === true;
  for (const f of fields) {
    if (f.type === "calculated") continue;
    const zeroed = noHistory && f.step === 4 && !HISTORY_SKIP.has(f.name);
    if (f.type === "boolean" || f.type === "switch") out[f.name] = v[f.name] === true;
    else if (f.type === "months")
      out[f.name] = zeroed ? 0 : Number(v[`${f.name}__y`] || 0) * 12 + Number(v[`${f.name}__m`] || 0);
    else if (f.name === "bureau_score") out[f.name] = zeroed || v[f.name] === "" ? null : Number(v[f.name]);
    else if (NUMERIC.has(f.type)) out[f.name] = zeroed ? 0 : Number(v[f.name]);
    else out[f.name] = typeof v[f.name] === "string" ? (v[f.name] as string).trim() : v[f.name];
  }
  return out as ApplicantInput;
}

const INPUT =
  "w-full rounded-md border border-border bg-page px-3 py-2 text-[16px] disabled:bg-card disabled:text-muted aria-[invalid=true]:border-declined";

function Err({ msg }: { msg?: string }) {
  return msg ? <p className="mt-1 text-[14px] text-declined">{msg}</p> : null;
}

function Input({
  f,
  label,
  register,
  error,
  disabled,
  hint,
}: {
  f: Field;
  label?: string;
  register: UseFormRegister<Values>;
  error?: string;
  disabled?: boolean;
  hint?: string;
}) {
  const id = `f-${f.name}`;
  const text = label ?? f.label;
  if (f.type === "boolean" || f.type === "switch") {
    return (
      <label className="flex items-center gap-3 rounded-md border border-border px-3 py-2.5">
        <input type="checkbox" {...register(f.name)} disabled={disabled} className="size-4 accent-primary" />
        <span className="text-[16px]">{text}</span>
      </label>
    );
  }
  if (f.type === "months") {
    return (
      <div>
        <span className="mb-1 block text-[15px] font-medium">{text}</span>
        <div className="flex gap-2">
          <label className="flex flex-1 items-center gap-2">
            <input type="number" min={0} inputMode="numeric" {...register(`${f.name}__y`)} disabled={disabled}
              aria-invalid={!!error} className={INPUT} aria-label={`${text}, years`} />
            <span className="text-[14px] text-muted">yr</span>
          </label>
          <label className="flex flex-1 items-center gap-2">
            <input type="number" min={0} max={11} inputMode="numeric" {...register(`${f.name}__m`)} disabled={disabled}
              className={INPUT} aria-label={`${text}, months`} />
            <span className="text-[14px] text-muted">mo</span>
          </label>
        </div>
        <Err msg={error} />
      </div>
    );
  }
  return (
    <div>
      <label htmlFor={id} className="mb-1 block text-[15px] font-medium">
        {text}
        {f.unit === "INR" && <span className="font-normal text-muted"> (₹)</span>}
      </label>
      {f.type === "select" ? (
        <select id={id} {...register(f.name)} disabled={disabled} aria-invalid={!!error} className={INPUT}>
          <option value="">Choose…</option>
          {f.options?.map((o) => (
            <option key={o} value={o}>
              {o}
            </option>
          ))}
        </select>
      ) : (
        <input
          id={id}
          type={f.type === "date" ? "date" : NUMERIC.has(f.type) ? "number" : "text"}
          inputMode={NUMERIC.has(f.type) ? "numeric" : undefined}
          min={f.min ?? undefined}
          max={f.type === "date" ? new Date().toISOString().slice(0, 10) : (f.max ?? undefined)}
          {...register(f.name)}
          disabled={disabled}
          aria-invalid={!!error}
          className={INPUT}
        />
      )}
      {hint && <p className="mt-1 text-[14px] text-muted">{hint}</p>}
      <Err msg={error} />
    </div>
  );
}

export default function ApplicantForm({ meta, applicant }: { meta: Meta; applicant?: Applicant }) {
  const router = useRouter();
  const [step, setStep] = useState(1);
  const fields = meta.fields;
  const byName = useMemo(() => Object.fromEntries(fields.map((f) => [f.name, f])), [fields]);
  const schema = useMemo(() => buildSchema(fields), [fields]);
  const save = useSaveApplicant(applicant?.id);

  const form = useForm<Values>({ resolver: zodResolver(schema) as unknown as Resolver<Values>, defaultValues: defaults(fields, applicant) });
  const { register, watch, trigger, handleSubmit, formState } = form;
  const errors = formState.errors as Record<string, { message?: string } | undefined>;
  const err = (n: string) => errors[n]?.message;

  const noHistory = watch("no_credit_history") === true;
  const loan = Number(watch("loan_amount"));
  const asset = Number(watch("asset_cost"));

  const stepNames = Object.values(meta.steps);
  const stepFields = (s: number) =>
    fields
      .filter((f) => f.step === s && f.type !== "calculated")
      .flatMap((f) => (f.type === "months" ? [`${f.name}__y`, `${f.name}__m`] : [f.name]));

  const next = async () => {
    if (await trigger(stepFields(step), { shouldFocus: true })) setStep(step + 1);
  };

  const submit = handleSubmit((values) =>
    save.mutate(toPayload(fields, values), { onSuccess: (a) => router.push(`/applicants/${a.id}`) }),
  );

  const field = (name: string, extra: Partial<Parameters<typeof Input>[0]> = {}) => {
    const f = byName[name];
    const errKey = f.type === "months" ? `${name}__y` : name;
    return <Input key={name} f={f} register={register} error={err(errKey)} {...extra} />;
  };
  const borrowerFields = (prefix: "pri" | "sec") =>
    fields
      .filter((f) => f.name.startsWith(`${prefix}_`))
      .map((f) => field(f.name, { label: f.label.split(": ")[1].replace(/^./, (c) => c.toUpperCase()), disabled: noHistory }));

  return (
    <form
      // Enter on steps 1-3 moves to the next step instead of saving.
      onSubmit={(e) => (step < 4 ? (e.preventDefault(), next()) : submit(e))}
      noValidate className="rounded-lg border border-border">
      <ol className="flex border-b border-border bg-card" aria-label="Form steps">
        {stepNames.map((name, i) => {
          const n = i + 1;
          const state = n < step ? "done" : n === step ? "current" : "todo";
          return (
            <li key={name} aria-current={state === "current" ? "step" : undefined}
              className={`flex flex-1 items-center gap-2 px-3 py-4 text-[15px] sm:px-5 ${state === "current" ? "font-semibold text-primary" : "text-muted"}`}>
              <span className={`flex size-7 items-center justify-center rounded-full text-[13px] ${
                state === "current" ? "bg-primary text-white" : state === "done" ? "bg-approved-bg text-approved" : "border border-border"}`}>
                {state === "done" ? <Check size={14} aria-hidden /> : n}
              </span>
              <span className={state === "current" ? "" : "sr-only sm:not-sr-only"}>{name}</span>
            </li>
          );
        })}
      </ol>

      <div className="p-4 sm:p-6 lg:p-8">
        {step === 1 && (
          <div className="grid gap-5 md:grid-cols-2">
            <div className="md:col-span-2">{field("name_tag", { label: "Applicant name" })}</div>
            {field("date_of_birth")}
            {field("state")}
            {field("gender")}
            {field("employment_type")}
            <div className="md:col-span-2">{field("homemaker", { label: "Homemaker" })}</div>
          </div>
        )}

        {step === 2 && (
          <div className="grid gap-5 md:grid-cols-2">
            {field("loan_amount")}
            {field("asset_cost", { label: "Vehicle price" })}
            <div className="flex items-baseline justify-between rounded-md bg-card px-4 py-3 md:col-span-2">
              <span className="text-[15px]">Loan-to-value</span>
              <span className="tabular text-[20px] font-semibold">
                {loan > 0 && asset > 0 ? `${ltv(loan, asset).toFixed(1)}%` : "–"}
              </span>
            </div>
          </div>
        )}

        {step === 3 && (
          <fieldset>
            <legend className="mb-3 text-[15px]">Documents the applicant has provided</legend>
            <div className="grid gap-3 md:grid-cols-2">
              {["aadhaar", "pan", "voter_id", "driving_licence", "passport"].map((n) => field(n))}
            </div>
          </fieldset>
        )}

        {step === 4 && (
          <div className="space-y-8">
            <div className="grid gap-5 md:grid-cols-2">
              {field("no_credit_history", { label: "No credit history (never had a loan or card)" })}
              {field("bureau_score", { disabled: noHistory, hint: "Leave blank if there is no score." })}
            </div>
            <fieldset disabled={noHistory}>
              <legend className="mb-3 text-[16px] font-semibold">As main borrower</legend>
              <div className="grid gap-5 md:grid-cols-2">{borrowerFields("pri")}</div>
            </fieldset>
            <fieldset disabled={noHistory}>
              <legend className="mb-3 text-[16px] font-semibold">As co-applicant or guarantor</legend>
              <div className="grid gap-5 md:grid-cols-2">{borrowerFields("sec")}</div>
            </fieldset>
            <fieldset disabled={noHistory}>
              <legend className="mb-3 text-[16px] font-semibold">Recent activity</legend>
              <div className="grid gap-5 md:grid-cols-2">
                {["new_loans_6m", "missed_payment_loans_6m", "enquiries", "avg_loan_age_months", "credit_history_months"].map(
                  (n) => field(n, { disabled: noHistory }),
                )}
              </div>
            </fieldset>
            <p className="border-t border-border pt-4 text-[14px] text-muted">{meta.step_4_note}</p>
          </div>
        )}

        {save.error && (
          <div className="mt-6">
            <ErrorNote>{save.error instanceof ApiError ? save.error.message : "Saving failed. Try again."}</ErrorNote>
          </div>
        )}

        <div className="mt-8 flex items-center justify-between border-t border-border pt-6">
          <Button type="button" variant="secondary" onClick={() => setStep(step - 1)} disabled={step === 1}>
            Back
          </Button>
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
