// Mirrors backend/app/application.py. Keep the two in step.

// Collateral a lender takes: label, label for its value, max loan-to-value (%), and rate range (% a year).
type Collateral = { label: string; valueLabel?: string; ltv?: number | ((amount: number) => number); rate?: [number, number] };
const ltvGold = (amt: number) => (amt <= 250_000 ? 85 : amt <= 500_000 ? 80 : 75); // RBI, from 1 April 2026
const ltvHome = (amt: number) => (amt <= 3_000_000 ? 90 : amt <= 7_500_000 ? 80 : 75); // RBI housing slabs

export const COLLATERAL: Record<string, Collateral> = {
  vehicle_2w: { label: "Two-wheeler, hypothecated to the lender", valueLabel: "On-road price of the two-wheeler", ltv: 95, rate: [9.5, 24] },
  vehicle_car: { label: "Car, hypothecated to the lender", valueLabel: "On-road price of the car", ltv: 100, rate: [7.45, 14] },
  vehicle_used: { label: "Used vehicle, hypothecated to the lender", valueLabel: "Valuation of the vehicle", ltv: 80, rate: [10.6, 18] },
  home: { label: "Mortgage of the home being bought", valueLabel: "Market value of the home", ltv: ltvHome, rate: [7.5, 13.2] },
  property_res: { label: "Residential property (mortgage)", valueLabel: "Market value of the property", ltv: 70, rate: [8.6, 14] },
  property_com: { label: "Commercial property (mortgage)", valueLabel: "Market value of the property", ltv: 55, rate: [9.5, 15] },
  gold: { label: "Gold jewellery pledged", valueLabel: "Value of the gold", ltv: ltvGold, rate: [9, 24] },
  product: { label: "Product financed, hypothecated to the lender", valueLabel: "Price of the product", ltv: 90, rate: [12, 26] },
  fd: { label: "Fixed deposit under lien", valueLabel: "Value of the fixed deposit", ltv: 90, rate: [7.5, 9.5] },
  insurance: { label: "Life insurance policy assigned", valueLabel: "Surrender value of the policy", ltv: 90, rate: [9, 12] },
  securities: { label: "Shares or mutual funds pledged", valueLabel: "Value of the shares or funds", ltv: 50, rate: [9.5, 14] },
  machinery: { label: "Business stock or machinery hypothecated", valueLabel: "Value of the stock or machinery", ltv: 75, rate: [11, 18] },
  none: { label: "No collateral" },
};

type LoanType = { collateral: string[]; tenure: [number, number]; unsecuredRate?: [number, number]; collateralFreeUpTo?: number };
export const LOAN_TYPES: Record<string, LoanType> = {
  "Two-wheeler loan": { collateral: ["vehicle_2w"], tenure: [12, 60] },
  "Car loan": { collateral: ["vehicle_car"], tenure: [12, 96] },
  "Used vehicle loan": { collateral: ["vehicle_used"], tenure: [12, 60] },
  "Home loan": { collateral: ["home"], tenure: [60, 360] },
  "Loan against property": { collateral: ["property_res", "property_com"], tenure: [12, 180] },
  "Gold loan": { collateral: ["gold"], tenure: [3, 36] },
  "Consumer durable loan": { collateral: ["product"], tenure: [3, 24] },
  "Personal loan": { collateral: ["fd", "insurance", "securities", "gold", "property_res"], tenure: [6, 60] },
  "Education loan": { collateral: ["none", "property_res", "fd"], unsecuredRate: [8, 14], tenure: [12, 180], collateralFreeUpTo: 750_000 },
  "Business loan": { collateral: ["none", "machinery", "property_com"], unsecuredRate: [14, 24], tenure: [12, 84] },
};

export const maxLtv = (collateral: string, amount: number) => {
  const cap = COLLATERAL[collateral]?.ltv;
  return typeof cap === "function" ? cap(amount) : cap;
};

export const rateRange = (loanType: string, collateral: string): [number, number] | undefined =>
  collateral === "none" ? LOAN_TYPES[loanType]?.unsecuredRate : COLLATERAL[collateral]?.rate;

// Rate a lender would quote: low end for strong credit reports, high end for weak ones.
export function price(loanType: string, collateral: string, score?: number | null, coScore?: number | null) {
  const range = rateRange(loanType, collateral);
  if (!range) return undefined;
  const sc = score ?? coScore ?? null;
  const risk = sc === null ? 0.5 : sc >= 800 ? 0.05 : sc >= 750 ? 0.15 : sc >= 700 ? 0.35 : sc >= 650 ? 0.6 : 0.85;
  return Math.round((range[0] + (range[1] - range[0]) * risk) * 100) / 100;
}

const MAX_AGE_AT_END: Record<string, number> = { Salaried: 60, "Self-employed": 65, "Not stated": 65 };

// Longest tenure: the product limit, and the loan must end by the age banks accept.
// Loans against gold, deposits, policies or shares are repaid from the security, so they aren't capped by age.
const LIQUID = ["gold", "fd", "insurance", "securities"];

export function maxTenure(loanType: string, occupation: string, ageYears: number, collateral = "none") {
  const productMax = LOAN_TYPES[loanType]?.tenure[1] ?? 0;
  if (occupation === "Student" || LIQUID.includes(collateral)) return productMax;
  let limit = occupation === "Retired" ? 75 : MAX_AGE_AT_END[EMPLOYMENT_GROUP[occupation] ?? "Not stated"];
  if (loanType === "Loan against property") limit = Math.max(limit, 70);
  return Math.max(0, Math.min(productMax, Math.floor((limit - ageYears) * 12)));
}

export const EMPLOYMENT_GROUP: Record<string, string> = {
  "Salaried - private company": "Salaried",
  "Salaried - government": "Salaried",
  "Self-employed - business owner": "Self-employed",
  "Self-employed - professional": "Self-employed",
  Farmer: "Self-employed",
  "Gig or daily-wage worker": "Self-employed",
  Homemaker: "Not stated",
  Retired: "Not stated",
  Student: "Not stated",
};

export const EMPLOYMENT = Object.keys(EMPLOYMENT_GROUP);

export const CO_RELATIONS = ["Spouse", "Parent", "Sibling", "Son or daughter", "Other relative"];
export const GUARANTOR_RELATIONS = ["Parent", "Sibling", "Spouse", "Son or daughter", "Other relative", "Friend", "Employer", "Not related"];

// Homemakers who earn: where the money comes from, and how it arrives.
export const HOME_INCOME = [
  "Home-based business (tiffin, tailoring, beauty, crafts)",
  "Tuition or coaching from home",
  "Self-help group (SHG) activity",
  "Rent from property",
  "Pension or family pension",
  "Interest on deposits",
  "Money sent by a family member",
];
export const RECEIVED_VIA = ["Bank transfer", "UPI", "Cash", "Cheque"];

export const ID_DOCS = [
  { name: "voter_id", label: "Voter ID" },
  { name: "driving_licence", label: "Driving licence" },
  { name: "passport", label: "Passport" },
];

export const INCOME_DOCS = [
  { name: "salary_slips", label: "Salary slips (last 3 months)" },
  { name: "form_16", label: "Form 16" },
  { name: "itr", label: "Income tax returns (last 2 years)" },
  { name: "bank_statement", label: "Bank statement (last 6 months)" },
  { name: "gst_or_udyam", label: "GST or Udyam registration" },
  { name: "rent_agreement", label: "Rent agreement" },
  { name: "pension_order", label: "Pension payment order" },
  { name: "land_record", label: "Land record (7/12, khatauni or patta)" },
  { name: "kcc_passbook", label: "Kisan Credit Card passbook" },
  { name: "payout_statement", label: "Platform payout statements (last 6 months)" },
];

// What the form asks for each kind of work. null = not asked.
type WorkUI = { employer: string | null; years: string | null; income: string; incomeHint?: string; docs: string[] };
export const WORK_UI: Record<string, WorkUI> = {
  "Salaried - private company": { employer: "Employer", years: "Years with this employer", income: "Monthly take-home salary",
    docs: ["salary_slips", "form_16", "itr", "bank_statement"] },
  "Salaried - government": { employer: "Department or office", years: "Years in service", income: "Monthly take-home salary",
    docs: ["salary_slips", "form_16", "itr", "bank_statement"] },
  "Self-employed - business owner": { employer: "Business name", years: "Years the business has run", income: "Monthly income from the business",
    incomeHint: "Profit after expenses, as in the ITR", docs: ["itr", "bank_statement", "gst_or_udyam"] },
  "Self-employed - professional": { employer: "Practice or firm", years: "Years in practice", income: "Monthly income from the practice",
    incomeHint: "Profit after expenses, as in the ITR", docs: ["itr", "bank_statement", "gst_or_udyam"] },
  Farmer: { employer: null, years: "Years farming", income: "Average monthly farm income", incomeHint: "Yearly income from crops or livestock, divided by 12",
    docs: ["land_record", "kcc_passbook", "bank_statement", "itr"] },
  "Gig or daily-wage worker": { employer: "Platform or main employer", years: "Years in this work", income: "Average monthly earnings",
    incomeHint: "Average of the last 6 months of payouts", docs: ["payout_statement", "bank_statement", "itr"] },
  Homemaker: { employer: "Business or activity name", years: "Years earning from this", income: "Monthly income of her or his own",
    incomeHint: "Enter 0 if none; the co-applicant's income then carries the loan", docs: ["bank_statement", "gst_or_udyam", "rent_agreement", "pension_order", "itr"] },
  Retired: { employer: "Former employer or pension source", years: null, income: "Monthly pension and other income",
    docs: ["pension_order", "bank_statement", "rent_agreement", "itr"] },
  Student: { employer: "College or university", years: null, income: "Monthly income (stipend or part-time)", incomeHint: "Enter 0 if none",
    docs: ["salary_slips", "form_16", "itr", "bank_statement", "gst_or_udyam", "pension_order", "land_record"] },
};

// Why a bank would ask for a guarantor, or undefined. Mirrors guarantor_needed in backend/app/application.py.
const NO_GUARANTOR_COLLATERAL = ["gold", "fd", "insurance", "securities", "vehicle_2w", "vehicle_car", "vehicle_used", "product"];
export function guarantorNeeded(v: Record<string, unknown>, collateral: string) {
  if (NO_GUARANTOR_COLLATERAL.includes(collateral)) return undefined;
  if (v.loan_type === "Education loan" && Number(v.loan_amount) <= 750_000) return undefined;
  if (v.loan_type === "Business loan" && collateral === "none") return undefined;
  const thin = v.no_credit_history === true && !(v.has_co_applicant === true && v.co_no_credit_history !== true);
  if (thin) return "the applicant has no credit history";
  if (!INCOME_DOCS.some((d) => v[d.name] === true)) return "there is no income proof";
  return undefined;
}

export const STATES = [
  "Andaman and Nicobar Islands", "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chandigarh",
  "Chhattisgarh", "Dadra and Nagar Haveli and Daman and Diu", "Delhi", "Goa", "Gujarat", "Haryana",
  "Himachal Pradesh", "Jammu and Kashmir", "Jharkhand", "Karnataka", "Kerala", "Ladakh", "Lakshadweep",
  "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya", "Mizoram", "Nagaland", "Odisha", "Puducherry",
  "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana", "Tripura", "Uttar Pradesh", "Uttarakhand",
  "West Bengal",
];

export const MAX_FOIR = 50;

// Education loans (IBA model scheme): no margin up to ₹4 lakh, then 5% in India / 15% abroad; a scholarship
// counts towards it. Repayment starts after the course plus one year, with simple interest until then.
export const EDU_GRACE_MONTHS = 12;
export function eduMaxLoan(totalCost: number, scholarship: number, location: string, amount: number) {
  const margin = amount <= 400_000 ? 0 : (location === "Abroad" ? 0.15 : location === "India" ? 0.05 : 0) * totalCost;
  return totalCost - Math.max(margin, scholarship);
}

export const BUSINESS = ["Self-employed - business owner", "Self-employed - professional"];

export function emi(principal: number, annualRate: number, months: number) {
  const r = annualRate / 12 / 100;
  if (!principal || !months) return 0;
  if (r === 0) return principal / months;
  return (principal * r * (1 + r) ** months) / ((1 + r) ** months - 1);
}

export const maskPan = (pan: string) => (pan ? `${pan.slice(0, 5)}••••${pan.slice(-1)}` : "");
