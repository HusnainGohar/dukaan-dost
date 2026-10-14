import { expect, test } from "@playwright/test";
import type { Page } from "@playwright/test";
import { priceToMinor, stockValue } from "../src/api";

const token = process.env.E2E_ADMIN_TOKEN ?? "";
if (!token) throw new Error("E2E_ADMIN_TOKEN was not configured");

async function connect(page: Page) {
  await page.goto("/");
  await page.getByLabel("Development admin token").fill(token);
  await page.getByRole("button", { name: "Connect store" }).click();
  await expect(page.getByText("Rang Demo Clothing / Catalog", { exact: true })).toBeVisible();
}

test("money parsing preserves minor units and rejects invalid commercial values", () => {
  expect(priceToMinor("2499.50")).toBe(249950);
  expect(priceToMinor("0.01")).toBe(1);
  expect(priceToMinor("0")).toBe(0);
  for (const value of ["-1", "12.345", "NaN", "1e3", "", "20000000.01"]) {
    expect(() => priceToMinor(value)).toThrow();
  }
  expect(stockValue("0")).toBe(0);
  expect(stockValue("1000000")).toBe(1000000);
  for (const value of ["-1", "1.5", "NaN", "1000001", ""]) {
    expect(() => stockValue(value)).toThrow();
  }
});

test("seller edits exact price and stock, then reconnects to persisted data", async ({ page }) => {
  await connect(page);
  await page.getByRole("button", { name: /Classic Black Cotton Kurta/ }).click();
  await page.getByLabel("Price for KUR-001-M-BLACK", { exact: true }).fill("2531.57");
  await page.getByLabel("Stock for KUR-001-M-BLACK", { exact: true }).fill("27");
  const row = page.locator("form").filter({
    has: page.getByLabel("Stock for KUR-001-M-BLACK", { exact: true }),
  });
  await row.getByRole("button", { name: "Save variant" }).click();
  await expect(row.getByRole("status")).toHaveText("Saved");
  await page.reload();
  await expect(page.getByRole("heading", { name: "Connect your local store" })).toBeVisible();
  await page.getByLabel("Development admin token").fill(token);
  await page.getByRole("button", { name: "Connect store" }).click();
  await page.getByRole("button", { name: /Classic Black Cotton Kurta/ }).click();
  await expect(page.getByLabel("Price for KUR-001-M-BLACK", { exact: true })).toHaveValue("2531.57");
  await expect(page.getByLabel("Stock for KUR-001-M-BLACK", { exact: true })).toHaveValue("27");
});

test("catalog search, archive visibility and roadmap screens are truthful", async ({ page }) => {
  await connect(page);
  await page.getByLabel("Search catalog").fill("Archived Festive");
  await expect(page.getByRole("heading", { name: "No matching products" })).toBeVisible();
  await page.getByLabel("Show archived").check();
  await expect(page.getByRole("button", { name: /Archived Festive Kurta/ })).toBeVisible();
  await page.getByRole("button", { name: "Conversations", exact: true }).click();
  await expect(page.getByRole("heading", { name: "No conversations yet" })).toBeVisible();
  await page.getByRole("button", { name: "Orders", exact: true }).click();
  await expect(page.getByText("COD carts, quotes and explicit confirmation are not enabled in this version.")).toBeVisible();
  await page.getByRole("button", { name: "Store policies", exact: true }).click();
  await expect(page.getByText("Source: demo-clothing-exchange")).toBeVisible();
});

test("new product is created through the real API", async ({ page }) => {
  await connect(page);
  await page.getByLabel("Search catalog").fill("Basic Cotton");
  await expect(page.getByRole("button", { name: /Basic Cotton T Shirt/ })).toBeVisible();
  await page.getByRole("button", { name: "Add product" }).click();
  await page.getByLabel("Product title").fill("Browser Test Cotton Shirt");
  await page.getByLabel("Description", { exact: true }).fill("Fictional browser acceptance fixture.");
  await page.getByLabel("Category", { exact: true }).fill("casual");
  await page.getByLabel("SKU", { exact: true }).fill("BROWSER-001");
  await page.getByLabel("Size", { exact: true }).fill("M");
  await page.getByLabel("Color", { exact: true }).fill("Blue");
  await page.getByLabel("Price (PKR)", { exact: true }).fill("1099.99");
  await page.getByLabel("Stock", { exact: true }).fill("4");
  await page.getByRole("button", { name: "Create product" }).click();
  await expect(page.getByRole("heading", { name: "Edit product" })).toBeVisible();
  await expect(page.getByLabel("Price for BROWSER-001", { exact: true })).toHaveValue("1099.99");
});

test("API errors are shown and a mobile viewport remains usable", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await page.getByLabel("Development admin token").fill("incorrect-token-long-enough-to-submit");
  await page.getByRole("button", { name: "Connect store" }).click();
  await expect(page.getByRole("alert")).toContainText("UNAUTHORIZED");
  await expect(page.getByRole("alert")).toContainText("request");
  await page.getByRole("button", { name: "Disconnect" }).click();
  await connect(page);
  await expect(page.getByRole("button", { name: /Classic Black Cotton Kurta/ })).toBeVisible();
  const overflow = await page.evaluate(() =>
    document.documentElement.scrollWidth > document.documentElement.clientWidth,
  );
  expect(overflow).toBe(false);
});
