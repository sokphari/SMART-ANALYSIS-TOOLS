import { expect, test } from "@playwright/test";

test("login form is accessible and has a password visibility control", async ({
  page,
}) => {
  await page.goto("/login");
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  await expect(page.getByLabel("Email")).toBeVisible();
  await page.getByRole("button", { name: "Show" }).click();
  await expect(page.getByLabel("Password")).toHaveAttribute("type", "text");
});

test("registration validates matching passwords before API submission", async ({
  page,
}) => {
  await page.goto("/register");
  await page.getByLabel("Full name").fill("Example Person");
  await page.getByLabel("Email").fill("person@example.test");
  await page.locator('input[name="password"]').fill("SecurePassword9!");
  await page.locator('input[name="confirm"]').fill("DifferentPassword9!");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("alert")).toHaveText("Passwords do not match.");
});
