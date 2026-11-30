// Mirrors backend/app/application.py. Keep the two in step.

export const LOAN_TYPES: Record<string, { secured: boolean; assetLabel?: string }> = {
  "Two-wheeler loan": { secured: true, assetLabel: "On-road price of the two-wheeler" },
  "Car loan": { secured: true, assetLabel: "On-road price of the car" },
  "Used vehicle loan": { secured: true, assetLabel: "Valuation of the vehicle" },
  "Home loan": { secured: true, assetLabel: "Market value of the home" },
  "Loan against property": { secured: true, assetLabel: "Market value of the property" },
  "Gold loan": { secured: true, assetLabel: "Value of the gold pledged" },
  "Consumer durable loan": { secured: true, assetLabel: "Price of the product" },
  "Personal loan": { secured: false },
  "Education loan": { secured: false },
  "Business loan": { secured: false },
};

export const EMPLOYMENT = [
  "Salaried - private company",
  "Salaried - government",
  "Self-employed - business owner",
  "Self-employed - professional",
  "Farmer",
  "Gig or daily-wage worker",
  "Homemaker",
  "Retired",
  "Student",
];

export const CO_RELATIONS = ["Spouse", "Parent", "Sibling", "Son or daughter", "Other relative", "Guarantor (not related)"];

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
];

export const STATES = [
  "Andaman and Nicobar Islands", "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chandigarh",
  "Chhattisgarh", "Dadra and Nagar Haveli and Daman and Diu", "Delhi", "Goa", "Gujarat", "Haryana",
  "Himachal Pradesh", "Jammu and Kashmir", "Jharkhand", "Karnataka", "Kerala", "Ladakh", "Lakshadweep",
  "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya", "Mizoram", "Nagaland", "Odisha", "Puducherry",
  "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana", "Tripura", "Uttar Pradesh", "Uttarakhand",
  "West Bengal",
];

export const MAX_FOIR = 50;

export function emi(principal: number, annualRate: number, months: number) {
  const r = annualRate / 12 / 100;
  if (!principal || !months) return 0;
  if (r === 0) return principal / months;
  return (principal * r * (1 + r) ** months) / ((1 + r) ** months - 1);
}

export const maskPan = (pan: string) => (pan ? `${pan.slice(0, 5)}••••${pan.slice(-1)}` : "");
