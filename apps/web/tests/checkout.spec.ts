import { expect, test } from "@playwright/test";
import { money } from "../src/api";

const token = process.env.E2E_ADMIN_TOKEN ?? "";
if (!token) throw new Error("E2E_ADMIN_TOKEN was not configured");

const SHAWL = 289900;
const DUPATTA = 119900;
const FEE = 25000;

test("customer checks out with COD, seller confirms and private tracking follows", async ({ page }) => {
  await page.goto("/shop?product=winter-shawl");
  await page.getByText("ONE / Brown", { exact: true }).click();
  await page.getByRole("button", { name: "Increase quantity" }).click();
  await page.getByRole("button", { name: "Add to cart" }).click();
  await expect(page.getByText(/Added to cart \(2 in cart\)/)).toBeVisible();
  await expect(page.getByRole("link", { name: "Cart, 2 items" })).toBeVisible();

  await page.goto("/shop?product=chiffon-dupatta");
  await page.getByText("ONE / Gold", { exact: true }).click();
  await page.getByRole("button", { name: "Add to cart" }).click();
  await page.getByRole("link", { name: "Cart, 3 items" }).click();

  await expect(page.getByRole("heading", { name: "Your cart" })).toBeVisible();
  const total = page.getByTestId("checkout-total");
  await expect(total).toHaveText(money(2 * SHAWL + DUPATTA + FEE));
  await page.getByRole("group", { name: /Quantity for Chiffon Dupatta/ })
    .getByRole("button", { name: "Increase quantity" }).click();
  await expect(total).toHaveText(money(2 * SHAWL + 2 * DUPATTA + FEE));
  await page.getByRole("button", { name: /Remove Chiffon Dupatta/ }).click();
  await expect(total).toHaveText(money(2 * SHAWL + FEE));
  expect(await page.evaluate(() => localStorage.getItem("dukaan-dost-cart")))
    .toBe(JSON.stringify([{ variant_id: "winter-shawl-one-brown", quantity: 2 }]));

  const submit = page.getByRole("button", { name: "Place COD order" });
  await page.getByLabel("Full name").fill("Test Customer");
  await page.getByLabel("Mobile number").fill("0300 12345");
  await expect(page.getByText("Enter a Pakistani mobile number such as 0300 1234567.")).toBeVisible();
  await page.getByLabel("Mobile number").fill("0300 1234567");
  await page.getByLabel("Address").fill("House 1, Street 2, Test Town");
  await page.getByLabel("City").fill("Lahore");
  await expect(submit).toBeDisabled();
  await page.getByLabel(/in cash on delivery/).check();
  await submit.click();

  await expect(page.getByRole("heading", { name: "Shukriya! Your order is in." })).toBeVisible();
  const orderNumber = (await page.getByTestId("order-number").textContent()) ?? "";
  expect(orderNumber).toMatch(/^DD-[A-Z0-9]{8}$/);
  expect(await page.evaluate(() => localStorage.getItem("dukaan-dost-cart"))).toBe("[]");
  await expect(page.getByRole("link", { name: "Cart, 0 items" })).toBeVisible();

  await page.getByRole("link", { name: "Track this order" }).click();
  await expect(page.getByLabel("Order number")).toHaveValue(orderNumber);
  await page.getByLabel("Mobile number").fill("03009999999");
  await page.getByRole("button", { name: "Track order" }).click();
  await expect(page.getByRole("alert")).toContainText("could not find an order");
  await page.getByLabel("Mobile number").fill("+92 300 1234567");
  await page.getByRole("button", { name: "Track order" }).click();
  const status = page.getByRole("region", { name: "Order status" });
  await expect(status.getByRole("heading", { name: "Placed" })).toBeVisible();
  await expect(status.getByText("Status updates come from the seller. This is not live courier tracking.")).toBeVisible();
  await expect(status.getByText(/Test Town|03001234567|Test Customer/)).toHaveCount(0);

  await page.goto("/");
  await page.getByLabel("Store access token").fill(token);
  await page.getByRole("button", { name: "Connect store" }).click();
  await page.getByRole("button", { name: "Orders", exact: true }).click();
  await page.getByRole("button", { name: new RegExp(orderNumber) }).click();
  const detail = page.getByRole("region", { name: `Order ${orderNumber}` });
  await expect(detail.getByText("House 1, Street 2, Test Town, Lahore")).toBeVisible();
  await expect(detail.getByRole("link", { name: "03001234567" })).toBeVisible();
  await detail.getByRole("button", { name: "Confirm order" }).click();
  await expect(detail.getByRole("button", { name: "Mark shipped" })).toBeVisible();
  await detail.getByRole("button", { name: "Mark shipped" }).click();
  await expect(detail.getByRole("button", { name: "Mark delivered" })).toBeVisible();

  await page.goto(`/shop?view=track&order=${orderNumber}`);
  await page.getByLabel("Mobile number").fill("03001234567");
  await page.getByRole("button", { name: "Track order" }).click();
  await expect(status.getByRole("heading", { name: "Shipped" })).toBeVisible();
  await expect(status.locator(".track-step.done")).toHaveCount(2);
  await expect(status.locator('.track-step[aria-current="step"]')).toContainText("Shipped");
});

test("cart blocks sold-out quantities and checkout rejects a changed quote", async ({ page, request }) => {
  await page.goto("/shop");
  await page.evaluate(() => localStorage.setItem("dukaan-dost-cart", JSON.stringify([
    { variant_id: "winter-shawl-one-grey", quantity: 10 },
    { variant_id: "archived-kurta-m-black", quantity: 1 },
  ])));
  await page.goto("/shop?view=cart");
  await expect(page.getByText("Not enough stock for this quantity. Reduce it or remove the item.")).toBeVisible();
  await expect(page.getByText("This item can no longer be ordered. Please remove it.")).toBeVisible();
  await expect(page.getByLabel(/in cash on delivery/)).toBeDisabled();
  await page.getByRole("button", { name: "Remove item" }).click();
  for (let count = 0; count < 4; count += 1) {
    await page.getByRole("button", { name: "Decrease quantity" }).click();
  }
  await expect(page.getByTestId("checkout-total")).toHaveText(money(6 * SHAWL + FEE));

  const placed = await request.post("/api/shop/orders", {
    data: {
      request_id: crypto.randomUUID(),
      items: [{ variant_id: "winter-shawl-one-grey", quantity: 6 }],
      customer: { name: "Stale Quote", phone: "03001112222", address: "House 9, Test Street", city: "Karachi" },
      accepted_total_minor: 6 * SHAWL,
      accept_cod: true,
    },
  });
  expect(placed.status()).toBe(409);
  expect((await placed.json()).error_code).toBe("QUOTE_CHANGED");
});
