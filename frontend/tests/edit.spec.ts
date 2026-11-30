import { expect, test } from "@playwright/test";

test("moving to the last step of Edit does not save on its own", async ({ page }) => {
  await page.goto("/applicants");
  await page.getByRole("link", { name: "Edit", exact: true }).first().click();
  await expect(page.getByRole("heading", { name: /^Edit / })).toBeVisible();
  for (let i = 0; i < 3; i++) await page.getByRole("button", { name: "Next" }).click();
  await expect(page.getByRole("button", { name: "Save changes" })).toBeEnabled();
  await expect(page).toHaveURL(/\/edit$/);
});

test("a first home loan with no credit history needs a guarantor", async ({ page }) => {
  const list = await (await page.request.get("/api/applicants")).json();
  const rohan = list.find((a: { name_tag: string }) => a.name_tag === "Rohan Joshi");
  test.skip(!rohan, "needs the sample applicants");
  await page.goto(`/applicants/${rohan.id}/edit`);
  for (let i = 0; i < 3; i++) await page.getByRole("button", { name: "Next" }).click();
  await expect(page.getByText(/Required: banks ask for a guarantor here because the applicant has no credit history/)).toBeVisible();
  await page.getByLabel("Add a guarantor").uncheck();
  await page.getByRole("button", { name: "Save changes" }).click();
  await expect(page.getByText(/Banks ask for a guarantor here because the applicant has no credit history\./)).toBeVisible();
  await expect(page).toHaveURL(/\/edit$/);
});
