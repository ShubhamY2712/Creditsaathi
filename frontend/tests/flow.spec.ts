import { expect, test } from "@playwright/test";

// README section 10: fill the form, see the result, then find the applicant on every page.
test("self-employed applicant with no credit history flows through every page", async ({ page }) => {
  const name = `Test Ravi ${Date.now()}`;
  await page.goto("/");
  await page.getByLabel("Applicant name").fill(name);
  await page.getByLabel("Date of birth").fill("1999-04-12");
  await page.getByLabel("State").selectOption("Maharashtra");
  await page.getByLabel("Gender").selectOption("Man");
  await page.getByLabel("Employment type").selectOption("Self-employed");
  await page.getByRole("button", { name: "Next" }).click();

  await page.getByLabel("Loan amount").fill("60000");
  await page.getByLabel("Vehicle price").fill("80000");
  await expect(page.getByText("75.0%")).toBeVisible();
  await page.getByRole("button", { name: "Next" }).click();

  for (const doc of ["Aadhaar", "PAN", "Driving licence"]) await page.getByLabel(doc, { exact: true }).check();
  await page.getByRole("button", { name: "Next" }).click();

  await page.getByLabel(/No credit history/).check();
  await expect(page.getByLabel("Bureau (CIBIL) score")).toBeDisabled();
  await page.getByRole("button", { name: "Score applicant" }).click();

  await expect(page).toHaveURL(/\/applicants\/\d+$/);
  await expect(page.getByRole("heading", { name })).toBeVisible();
  await expect(page.getByText("794", { exact: true })).toBeVisible();
  await expect(page.getByText("Why Traditional declined")).toBeVisible();
  await expect(page.getByText("Why CreditSaathi approved")).toBeVisible();

  await page.goto("/applicants");
  await expect(page.getByRole("link", { name })).toBeVisible();
  await page.goto("/overview");
  await expect(page.getByText("Applicants entered")).toBeVisible();
  await page.goto("/fairness");
  await page.getByRole("button", { name: "Self-employed" }).click();
  await expect(page.getByRole("link", { name })).toBeVisible();
  await page.goto("/transfer");
  await expect(page.getByRole("link", { name })).toBeVisible();
});

test("step 1 shows what is missing", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Next" }).click();
  await expect(page.getByText("Enter the name or tag.")).toBeVisible();
});
