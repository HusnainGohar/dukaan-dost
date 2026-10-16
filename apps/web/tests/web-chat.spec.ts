import { expect, test } from "@playwright/test";

test("web chat persists real API history and supports seller takeover/reply", async ({ page, context }) => {
  await page.goto("/shop");
  await page.getByRole("button", { name: "Ask Dukaan Dost" }).click();
  await expect(page.getByRole("button", { name: "New chat" })).toBeEnabled();
  await page.getByLabel("Your message").fill("Exchange policy?");
  await page.getByRole("button", { name: "Send message", exact: true }).click();
  await expect(page.getByText("BROWSER TEST FIXTURE: size exchange within 7 days.")).toBeVisible();
  await page.reload();
  await page.getByRole("button", { name: "Ask Dukaan Dost" }).click();
  await expect(page.getByText("BROWSER TEST FIXTURE: size exchange within 7 days.")).toBeVisible();
  await page.getByLabel("Your message").fill("shopkeeper se baat");
  await page.getByRole("button", { name: "Send message", exact: true }).click();
  await expect(page.getByText(/Human mode — bot paused/)).toBeVisible();
  const seller = await context.newPage();
  await seller.goto("/");
  await seller.getByLabel("Development admin token").fill(process.env.E2E_ADMIN_TOKEN ?? "");
  await seller.getByRole("button", { name: "Connect store" }).click();
  await seller.getByRole("button", { name: "Conversations", exact: true }).click();
  await seller.getByRole("button", { name: /Website \// }).click();
  await seller.getByLabel("Reply to website customer").fill("Seller fixture: I can help.");
  await seller.getByRole("button", { name: "Send seller reply", exact: true }).click();
  await expect(seller.getByText("Seller fixture: I can help.", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Refresh chat" }).click();
  await expect(page.getByText("Seller fixture: I can help.", { exact: true })).toBeVisible();
});

test("model errors remain visible and retry keeps one saved inbound message", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/shop");
  await page.getByRole("button", { name: "Ask Dukaan Dost" }).click();
  await expect(page.getByRole("button", { name: "New chat" })).toBeEnabled();
  await page.getByLabel("Your message").fill("failure-fixture");
  await page.getByRole("button", { name: "Send message", exact: true }).click();
  await expect(page.getByRole("alert")).toContainText("MODEL_UNAVAILABLE");
  await page.getByRole("button", { name: "Retry same message" }).click();
  await expect(page.getByRole("alert")).toContainText("MODEL_UNAVAILABLE");
  await page.reload();
  await page.getByRole("button", { name: "Ask Dukaan Dost" }).click();
  await expect(page.locator(".chat-bubble.inbound")).toHaveCount(1);
  await expect(page.getByRole("button", { name: "Retry same message" })).toBeVisible();
  expect(await page.evaluate(() =>
    document.documentElement.scrollWidth > document.documentElement.clientWidth,
  )).toBe(false);
  await page.getByRole("button", { name: "New chat" }).click();
  await expect(page.locator(".chat-bubble")).toHaveCount(0);
});
