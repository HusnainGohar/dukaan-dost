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

test("product copy stays polished while sample-store and access limits remain available", async ({ page }) => {
  await page.goto("/shop");
  await expect(page.getByRole("link", { name: /Rang Clothing Your everyday/ })).toBeVisible();
  await expect(page.locator(".shop-announcement")).toHaveText("Thoughtfully chosen. Effortlessly explored.");
  await expect(page.locator(".shop-policies summary").filter({ hasText: /^COD$/ })).toBeVisible();
  await page.getByText("About this store", { exact: true }).click();
  await expect(page.getByText(/This preview uses sample products, inventory and policies/)).toBeVisible();
  await page.getByRole("button", { name: "Ask Dukaan Dost" }).click();
  const modal = page.getByRole("dialog", { name: "Dukaan Dost", exact: true });
  await expect(modal.getByText("Shopping help, a message away")).toBeVisible();
  await expect(modal.getByText(/Local AI|Roman Urdu|Your shop companion/)).toHaveCount(0);
  await modal.getByRole("button", { name: "Close chat" }).click();
  await page.getByRole("link", { name: "Seller workspace", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Connect your store" })).toBeVisible();
  await page.getByText("About workspace access", { exact: true }).click();
  await expect(page.getByText(/development-only token access, not production seller authentication/)).toBeVisible();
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
  await expect(page.getByLabel("Store access token")).toHaveCount(0);
});

test("search has an inset icon and debounces edits, resets pagination and clears results", async ({ page }) => {
  await page.goto("/shop");
  await expect(page.getByRole("link", { name: /^View / })).toHaveCount(9);
  await page.getByRole("button", { name: "Next", exact: true }).click();
  await expect(page.getByRole("status")).toContainText("10-");
  const search = page.getByRole("search", { name: "Search collection" });
  const input = search.getByRole("searchbox", { name: "Search products" });
  await expect(search.getByRole("button")).toHaveCount(0);
  for (const width of [390, 1280]) {
    await page.setViewportSize({ width, height: 844 });
    const fieldBox = await input.boundingBox();
    const iconBox = await search.locator("svg").boundingBox();
    expect(fieldBox).not.toBeNull();
    expect(iconBox).not.toBeNull();
    expect(iconBox!.x).toBeGreaterThan(fieldBox!.x);
    expect(iconBox!.x + iconBox!.width).toBeLessThan(fieldBox!.x + 48);
    expect(iconBox!.y).toBeGreaterThan(fieldBox!.y);
    expect(iconBox!.y + iconBox!.height).toBeLessThan(fieldBox!.y + fieldBox!.height);
    expect(fieldBox!.x + fieldBox!.width).toBeLessThanOrEqual(width);
  }
  const searches: URLSearchParams[] = [];
  page.on("request", (request) => {
    const url = new URL(request.url());
    if (url.pathname === "/api/shop/products") searches.push(url.searchParams);
  });
  await page.clock.install();
  await page.clock.pauseAt(new Date());
  await input.fill("b");
  await page.clock.runFor(200);
  await input.fill("black");
  await page.clock.runFor(200);
  await input.fill("black kurta");
  await input.press("Enter");
  await page.clock.runFor(349);
  expect(searches).toHaveLength(0);
  await page.clock.runFor(1);
  await expect(page.getByRole("link", { name: /^View / })).toHaveCount(2);
  expect(searches).toHaveLength(1);
  expect(searches[0].get("q")).toBe("black kurta");
  expect(searches[0].get("offset")).toBe("0");
  await expect(input).toBeFocused();
  await input.fill(" black kurta ");
  await page.clock.runFor(400);
  expect(searches).toHaveLength(1);
  await input.fill("");
  await page.clock.runFor(350);
  await expect(page.getByRole("link", { name: /^View / })).toHaveCount(9);
  expect(searches).toHaveLength(2);
  expect(searches[1].get("q")).toBe("");
  expect(searches[1].get("offset")).toBe("0");
});

test("search uses skeleton feedback and animated results without exposing stale facts", async ({ page }) => {
  await page.goto("/shop");
  await expect(page.getByRole("link", { name: /^View / })).toHaveCount(9);
  let finish: (() => void) | undefined;
  const released = new Promise<void>((resolve) => { finish = resolve; });
  await page.route("**/api/shop/products?**", async (route) => {
    await released;
    await route.continue();
  });
  await page.getByLabel("Search products").fill("black kurta");
  await expect(page.locator(".shop-loading")).toBeVisible();
  await expect(page.locator(".shop-product-skeleton")).toHaveCount(9);
  await expect(page.locator(".shop-skeleton-art").first()).toHaveCSS("animation-name", "shop-skeleton-pulse");
  await expect(page.getByRole("link", { name: /^View / })).toHaveCount(0);
  await expect(page.getByLabel("Search products")).toBeFocused();
  await page.emulateMedia({ reducedMotion: "reduce" });
  await expect(page.locator(".shop-skeleton-art").first()).toHaveCSS("animation-name", "none");
  await page.emulateMedia({ reducedMotion: "no-preference" });
  finish?.();
  await expect(page.getByRole("link", { name: /^View / })).toHaveCount(2);
  await expect(page.locator(".shop-results")).toHaveCSS("animation-name", "shop-reveal");
  await expect(page.locator(".shop-product").first()).toHaveCSS("animation-name", "shop-reveal");
  await expect(page.locator(".shop-loading")).toHaveCount(0);
  await page.emulateMedia({ reducedMotion: "reduce" });
  await expect(page.locator(".shop-results")).toHaveCSS("animation-name", "none");
  await expect(page.locator(".shop-product").first()).toHaveCSS("animation-name", "none");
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
  await expect(page.getByRole("status")).toHaveText("No matching products. Try another search.");
  await page.route("**/api/shop/products?**", (route) => route.fulfill({
    status: 503, contentType: "application/json",
    body: JSON.stringify({ status: "error", data: null, error_code: "DATABASE_UNAVAILABLE", request_id: "fixture" }),
  }));
  await page.getByLabel("Search products").fill("");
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
    await expect(page.getByText("MEET DUKAAN DOST")).toBeVisible();
    await expect(page.getByText(/Find the right size, check availability/)).toBeVisible();
    expect(await page.evaluate(() =>
      document.documentElement.scrollWidth > document.documentElement.clientWidth,
    )).toBe(false);
  }
  await page.getByRole("link", { name: "Seller workspace", exact: true }).click();
  await expect(page.getByLabel("Store access token")).toBeVisible();
  await page.getByRole("link", { name: "View customer storefront", exact: true }).click();
  await expect(page.getByRole("heading", { name: /Find your next/ })).toBeVisible();
});
