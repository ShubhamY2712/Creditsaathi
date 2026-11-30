import { expect, test } from "@playwright/test";

test("moving to the last step of Edit does not save on its own", async ({ page }) => {
  await page.goto("/applicants");
  await page.getByRole("link", { name: "Edit", exact: true }).first().click();
  await expect(page.getByRole("heading", { name: /^Edit / })).toBeVisible();
  for (let i = 0; i < 3; i++) await page.getByRole("button", { name: "Next" }).click();
  await expect(page.getByRole("button", { name: "Save changes" })).toBeEnabled();
  await expect(page).toHaveURL(/\/edit$/);
});
