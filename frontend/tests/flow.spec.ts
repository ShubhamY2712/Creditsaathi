import { expect, test } from "@playwright/test";

// Fill the form, see the result, then find the applicant on every page.
test("self-employed applicant with no credit history flows through every page", async ({ page }) => {
  const name = `Test Ravi ${Date.now()}`;
  await page.goto("/");
  await page.getByLabel("Full name").fill(name);
  await page.getByLabel("Date of birth").fill("1999-04-12");
  await page.getByLabel("State of residence").selectOption("Maharashtra");
  await page.getByLabel("City type").selectOption("Tier 2");
  await page.getByLabel("Marital status").selectOption("Single");
  await page.getByLabel("Dependents").fill("0");
  await page.getByLabel("Gender", { exact: true }).selectOption("Man");
  await page.getByLabel("Occupation", { exact: true }).selectOption("Self-employed - business owner");
  await page.locator("#f-years_in_work").fill("4");
  await page.locator("#f-monthly_income").fill("28000");
  await page.getByRole("button", { name: "Next" }).click();

  await page.getByLabel("Loan type").selectOption("Two-wheeler loan");
  await page.getByLabel(/Loan amount/).fill("60000");
  await page.getByLabel(/On-road price of the two-wheeler/).fill("80000");
  await page.getByLabel(/Tenure/).fill("24");
  await expect(page.getByText("75.0%")).toBeVisible();
  // No CIBIL score yet: priced at the middle of the two-wheeler range, EMI follows
  await expect(page.getByText("16.75% a year")).toBeVisible();
  await expect(page.getByText("₹2,959")).toBeVisible();
  await page.getByRole("button", { name: "Next" }).click();

  await page.getByLabel("PAN card").check();
  await page.getByLabel("PAN number").fill("abcpk1234f");
  await page.getByLabel("Aadhaar").check();
  await page.getByLabel("Last 4 digits").fill("4821");
  await page.getByLabel("Driving licence").check();
  await page.getByLabel(/Bank statement/).check();
  await page.getByRole("button", { name: "Next" }).click();

  await page.getByLabel(/agrees to a credit bureau check/).check();
  await page.getByLabel(/No credit history/).check();
  await expect(page.getByLabel("CIBIL score")).toBeDisabled();
  await page.getByRole("button", { name: "Score applicant" }).click();

  await expect(page).toHaveURL(/\/applicants\/\d+$/);
  await expect(page.getByRole("heading", { name })).toBeVisible();
  await expect(page.getByText("794", { exact: true })).toBeVisible();
  await expect(page.getByText("Why Traditional declined")).toBeVisible();
  await expect(page.getByText("Why CreditSaathi approved")).toBeVisible();
  await expect(page.getByText("PAN ABCPK••••F")).toBeVisible();

  await page.goto("/applicants");
  await expect(page.getByRole("link", { name })).toBeVisible();
  await page.goto("/fairness");
  await page.getByRole("button", { name: "Self-employed" }).click();
  await expect(page.getByRole("link", { name })).toBeVisible();
  await page.goto("/transfer");
  await expect(page.getByRole("link", { name })).toBeVisible();
});

test("each step says what is missing", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Next" }).click();
  await expect(page.getByText("Enter the applicant's name.")).toBeVisible();
});

test("personal loans need security, within the lender's limits", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Full name").fill("Test secured");
  await page.getByLabel("Date of birth").fill("1990-01-01");
  await page.getByLabel("State of residence").selectOption("Goa");
  await page.getByLabel("City type").selectOption("Tier 1");
  await page.getByLabel("Marital status").selectOption("Married");
  await page.getByLabel("Dependents").fill("2");
  await page.getByLabel("Gender", { exact: true }).selectOption("Woman");
  await page.getByLabel("Occupation", { exact: true }).selectOption("Salaried - government");
  await page.locator("#f-years_in_work").fill("5");
  await page.locator("#f-monthly_income").fill("60000");
  await page.getByRole("button", { name: "Next" }).click();
  await page.getByLabel("Loan type").selectOption("Personal loan");
  await expect(page.getByLabel("Security for the loan")).toHaveValue("fd");
  await page.getByLabel("Loan amount").fill("100000");
  await page.getByLabel(/Value of the fixed deposit/).fill("100000");
  await page.getByLabel(/Tenure/).fill("24");
  await page.getByRole("button", { name: "Next" }).click();
  await expect(page.getByText(/Lenders give at most 90% of the value of the fixed deposit/)).toBeVisible();

  await page.getByLabel("Loan type").selectOption("Home loan");
  await expect(page.getByText(/limited by the applicant's age/)).toBeVisible();
});

test("students must add a co-applicant, whose income counts", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Occupation", { exact: true }).selectOption("Student");
  await page.getByRole("button", { name: "Next" }).click();
  await expect(page.getByText("Students need a co-applicant, usually a parent.")).toBeVisible();
  await page.getByLabel("Add a co-applicant").check();
  await expect(page.getByLabel("Relation to the applicant")).toBeVisible();
});

test("education loans ask for the course and show when repayment starts", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Full name").fill("Test education");
  await page.getByLabel("Date of birth").fill("2004-01-01");
  await page.getByLabel("State of residence").selectOption("Goa");
  await page.getByLabel("City type").selectOption("Tier 2");
  await page.getByLabel("Marital status").selectOption("Single");
  await page.getByLabel("Dependents").fill("0");
  await page.getByLabel("Gender", { exact: true }).selectOption("Woman");
  await page.getByLabel("Occupation", { exact: true }).selectOption("Student");
  await page.locator("#f-monthly_income").fill("0");
  await page.getByLabel("Add a co-applicant").check();
  await page.getByLabel("Full name of the co-applicant").fill("Parent");
  await page.getByLabel("Relation to the applicant").selectOption("Parent");
  await page.getByLabel("Occupation of the co-applicant").selectOption("Salaried - government");
  await page.getByLabel(/Monthly take-home income of the co-applicant/).fill("90000");
  await page.getByLabel(/EMIs the co-applicant already pays/).fill("0");
  await expect(page.getByText("Their credit report is asked for in step 4.")).toBeVisible();
  await page.getByRole("button", { name: "Next" }).click();
  await page.getByLabel("Loan type").selectOption("Education loan");
  await page.getByLabel("Loan amount").fill("600000");
  await page.getByLabel("Course", { exact: true }).fill("M.Tech");
  await page.getByLabel("Institute", { exact: true }).fill("NIT Goa");
  await page.getByLabel("Where").selectOption("India");
  await page.getByLabel(/Course length/).fill("24");
  await page.getByLabel(/Total cost of the course/).fill("700000");
  await page.getByLabel(/Repayment period/).fill("84");
  await expect(page.getByText(/Repayment starts after 36 months/)).toBeVisible();
  await page.getByLabel("Loan amount").fill("690000");
  await page.getByRole("button", { name: "Next" }).click();
  await expect(page.getByText(/the loan can be at most ₹6,65,000/)).toBeVisible();
});

test("business owners are asked for bank and GST details", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Occupation", { exact: true }).selectOption("Self-employed - business owner");
  await expect(page.getByRole("group", { name: "Business details" })).toBeVisible();
  await page.getByLabel("Registered for GST").check();
  await expect(page.getByLabel(/Months of the last 12/)).toBeVisible();
});

test("homemakers with an income say where it comes from", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Occupation", { exact: true }).selectOption("Homemaker");
  await page.locator("#f-monthly_income").fill("12000");
  await expect(page.getByLabel("Where the income comes from")).toBeVisible();
  await expect(page.getByLabel("How it is received")).toBeVisible();
});

test("farmers are asked about their land, and the documents match the work", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Occupation", { exact: true }).selectOption("Farmer");
  await expect(page.getByLabel("Land cultivated (acres)")).toBeVisible();
  await expect(page.locator("#f-employer_or_business")).toHaveCount(0);
  await page.getByLabel("Occupation", { exact: true }).selectOption("Student");
  await expect(page.locator("#f-years_in_work")).toHaveCount(0);
  await expect(page.getByLabel("College or university")).toBeVisible();
});

test("saved applicants can be filtered by loan type", async ({ page }) => {
  await page.goto("/applicants");
  await page.getByLabel("Loan type").selectOption("Gold loan");
  await expect(page.getByText(/^Showing \d+ of \d+/)).toBeVisible();
  const rows = page.getByRole("row");
  await expect(rows.nth(1)).toContainText("Gold loan");
});
