import { expect, test } from "@playwright/test";
import type { Variant } from "../src/api";
import { money } from "../src/api";

const token = process.env.E2E_ADMIN_TOKEN ?? "";
if (!token) throw new Error("E2E_ADMIN_TOKEN was not configured");

test("shared logo renders on customer and seller surfaces with a local favicon", async ({ page, request }) => {
  const asset = await request.get("/brand/dukaan-dost.svg");
  expect(asset.ok()).toBe(true);
  expect(asset.headers()["content-type"]).toContain("image/svg+xml");
  for (const width of [390, 1280]) {
    await page.setViewportSize({ width, height: 900 });
    for (const path of ["/shop", "/"]) {
      await page.goto(path);
      const marks = page.locator("img.brand-mark");
      await expect(marks).toHaveCount(path === "/shop" ? 3 : 1);
      for (const mark of await marks.all()) {
        await expect(mark).toHaveAttribute("src", "/brand/dukaan-dost.svg");
        await expect(mark).toHaveAttribute("alt", "");
        await expect.poll(() => mark.evaluate((image: HTMLImageElement) =>
          image.complete && image.naturalWidth > 0,
        )).toBe(true);
      }
      await expect(page.locator('link[rel="icon"]')).toHaveAttribute("href", "/brand/dukaan-dost.svg");
      expect(await page.evaluate(() =>
        document.documentElement.scrollWidth > document.documentElement.clientWidth,
      )).toBe(false);
    }
  }
});

test("customer prices retain paisa instead of rounding currency defaults", () => {
  expect(money(192357)).toContain("1,923.57");
  expect(money(1)).toContain("0.01");
  expect(money(0)).toContain("0.00");
});

test("customer browses, paginates and searches without seller credentials", async ({ page }) => {
  const authorizationHeaders: (string | undefined)[] = [];
  page.on("request", (request) => {
    if (new URL(request.url()).pathname.startsWith("/api/shop/")) {
      authorizationHeaders.push(request.headers()["authorization"]);
    }
  });
  await page.goto("/shop");
  await expect(page).toHaveTitle("Dukaan Dost | Customer shop");
  await expect(page.getByRole("heading", { name: /Find your next/ })).toBeVisible();
  await expect(page.getByRole("link", { name: /^View / })).toHaveCount(9);
  const first = await page.getByRole("link", { name: /^View / }).first().getAttribute("href");
  await page.getByRole("button", { name: "Next", exact: true }).click();
  await expect(page.getByRole("link", { name: /^View / }).first()).not.toHaveAttribute("href", first ?? "");
  await page.getByRole("button", { name: "Previous", exact: true }).click();
  await expect(page.getByRole("link", { name: /^View / }).first()).toHaveAttribute("href", first ?? "");
  await page.getByLabel("Search products").fill("black kurta");
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await expect(page.getByRole("link", { name: /^View / })).toHaveCount(2);
  await page.getByRole("link", { name: "View Classic Black Cotton Kurta", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Classic Black Cotton Kurta" })).toBeVisible();
  await page.getByRole("radio", { name: /^M \/ Black/ }).check();
  await expect(page.getByRole("status")).toContainText("M / Black — In stock");
  await page.getByRole("radio", { name: /^L \/ Black/ }).check();
  await expect(page.getByRole("status")).toContainText("L / Black — Out of stock");
  await page.getByText("exchange", { exact: true }).click();
  await expect(page.getByText(/Request a size exchange within 7 days/)).toBeVisible();
  expect(authorizationHeaders.length).toBeGreaterThan(0);
  expect(authorizationHeaders.every((header) => header === undefined)).toBe(true);
  await expect(page.getByLabel("Development admin token")).toHaveCount(0);
});

test("seller changes appear in customer details after refresh", async ({ page, request }) => {
  const path = "/api/catalog/variants/polo-shirt-m-navy";
  const headers = { Authorization: `Bearer ${token}` };
  const originalResponse = await request.get(path, { headers });
  expect(originalResponse.ok()).toBe(true);
  const original: Variant = (await originalResponse.json()).data;
  try {
    await page.goto("/shop?product=polo-shirt");
    await page.getByRole("radio", { name: /^M \/ Navy/ }).check();
    const change = await request.patch(path, { headers, data: { stock: 0, unit_price_minor: 192357 } });
    expect(change.ok()).toBe(true);
    await page.getByRole("button", { name: "Refresh catalog" }).click();
    await expect(page.getByRole("status")).toContainText("M / Navy — Out of stock");
    await expect(page.getByRole("status")).toContainText("1,923.57");
  } finally {
    const restore = await request.patch(path, {
      headers, data: { stock: original.stock, unit_price_minor: original.unit_price_minor },
    });
    expect(restore.ok()).toBe(true);
  }
});

test("empty search, missing products and API failures are visible and recoverable", async ({ page }) => {
  await page.goto("/shop?product=archived-kurta");
  await expect(page.getByRole("alert")).toContainText("PRODUCT_NOT_FOUND");
  await page.goto("/shop?product=isolation-only-shirt");
  await expect(page.getByRole("alert")).toContainText("PRODUCT_NOT_FOUND");
  await page.goto("/shop");
  await page.getByLabel("Search products").fill("nothing-like-this");
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await expect(page.getByRole("status")).toHaveText("No matching products. Try another search.");
  await page.route("**/api/shop/products?**", (route) => route.fulfill({
    status: 503, contentType: "application/json",
    body: JSON.stringify({ status: "error", data: null, error_code: "DATABASE_UNAVAILABLE", request_id: "fixture" }),
  }));
  await page.getByLabel("Search products").fill("");
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await expect(page.getByRole("alert")).toContainText("DATABASE_UNAVAILABLE");
  await expect(page.getByRole("link", { name: /^View / })).toHaveCount(0);
  await page.unroute("**/api/shop/products?**");
  await page.getByRole("button", { name: "Retry", exact: true }).click();
  await expect(page.getByRole("link", { name: /^View / })).toHaveCount(9);
});

test("storefront and variant details fit mobile with honest planned-feature labels", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  for (const path of ["/shop", "/shop?product=classic-black-kurta"]) {
    await page.goto(path);
    await expect(page.getByRole("button", { name: "Refresh catalog" })).toBeEnabled();
    await expect(page.getByText("LOCAL CHAT · DEVELOPMENT")).toBeVisible();
    await expect(page.getByText(/Cart, checkout and order tracking are not enabled/)).toBeVisible();
    expect(await page.evaluate(() =>
      document.documentElement.scrollWidth > document.documentElement.clientWidth,
    )).toBe(false);
  }
  await page.getByRole("link", { name: "Seller workspace", exact: true }).click();
  await expect(page.getByLabel("Development admin token")).toBeVisible();
  await page.getByRole("link", { name: "View customer storefront >" }).click();
  await expect(page.getByRole("heading", { name: /Find your next/ })).toBeVisible();
});
