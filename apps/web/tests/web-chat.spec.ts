import { expect, test } from "@playwright/test";

test("chat launcher stays fixed and modal manages keyboard focus on desktop and mobile", async ({ page }) => {
  for (const width of [390, 1280]) {
    await page.setViewportSize({ width, height: 568 });
    await page.goto("/shop");
    const launcher = page.getByRole("button", { name: "Ask Dukaan Dost" });
    await expect(launcher).toBeVisible();
    const initial = await launcher.boundingBox();
    expect(initial).not.toBeNull();
    await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
    expect(await launcher.boundingBox()).toEqual(initial);
    await launcher.click();
    const modal = page.getByRole("dialog", { name: "Dukaan Dost", exact: true });
    await expect(modal).toBeVisible();
    expect(await modal.evaluate((element) => element.matches(":modal"))).toBe(true);
    const close = modal.getByRole("button", { name: "Close chat" });
    await expect(close).toBeFocused();
    await expect(modal.getByRole("button", { name: "New chat" })).toBeEnabled();
    await page.keyboard.press("Shift+Tab");
    expect(await modal.evaluate((element) => element.contains(document.activeElement))).toBe(true);
    await page.keyboard.press("Tab");
    await expect(close).toBeFocused();
    await modal.getByLabel("Your message").fill("Draft stays when closed");
    await modal.getByLabel("Your message").press("Tab");
    await page.keyboard.press("Shift+Tab");
    await expect(modal.getByLabel("Your message")).toBeFocused();
    await expect(modal.getByLabel("Your message")).toHaveCSS("outline-style", "none");
    await expect(modal.locator(".shop-chat-input-bar")).toHaveCSS("border-color", "rgb(65, 113, 91)");
    await expect(modal.locator(".shop-chat-input-bar")).not.toHaveCSS("box-shadow", "none");
    await expect(modal.getByRole("button", { name: "Send message", exact: true })).toBeInViewport();
    const input = await modal.getByLabel("Your message").boundingBox();
    const newChat = await modal.getByRole("button", { name: "New chat", exact: true }).boundingBox();
    const send = await modal.getByRole("button", { name: "Send message", exact: true }).boundingBox();
    expect(newChat!.x + newChat!.width).toBeLessThanOrEqual(input!.x);
    expect(input!.x + input!.width).toBeLessThanOrEqual(send!.x);
    expect(input!.height).toBeLessThanOrEqual(44);
    await modal.getByLabel("Your message").fill("First line\nSecond line\nThird line");
    const expanded = await modal.getByLabel("Your message").boundingBox();
    expect(expanded!.height).toBeGreaterThan(input!.height);
    expect(expanded!.height).toBeLessThanOrEqual(120);
    await modal.getByLabel("Your message").fill("Draft stays when closed");
    const bounds = await modal.boundingBox();
    expect(bounds).not.toBeNull();
    expect(bounds!.x).toBeGreaterThanOrEqual(0);
    expect(bounds!.y).toBeGreaterThanOrEqual(0);
    expect(bounds!.x + bounds!.width).toBeLessThanOrEqual(width);
    expect(bounds!.y + bounds!.height).toBeLessThanOrEqual(568);
    await page.keyboard.press("Escape");
    await expect(modal).not.toBeVisible();
    await expect(launcher).toBeFocused();
    expect(await page.evaluate(() => document.body.style.overflow)).not.toBe("hidden");
    await launcher.click();
    await expect(modal.getByLabel("Your message")).toHaveValue("Draft stays when closed");
    await close.click();
    await expect(launcher).toBeFocused();
    await launcher.click();
    await page.mouse.click(1, 1);
    await expect(modal).not.toBeVisible();
  }
});

test("closing chat during a send preserves the in-flight response without duplicate requests", async ({ page }) => {
  let finish: (() => void) | undefined;
  const released = new Promise<void>((resolve) => { finish = resolve; });
  let sends = 0;
  await page.route("**/api/shop/chat/messages", async (route) => {
    sends += 1;
    await released;
    await route.continue();
  });
  await page.goto("/shop");
  const launcher = page.getByRole("button", { name: "Ask Dukaan Dost" });
  await launcher.click();
  await expect(page.getByRole("button", { name: "New chat" })).toBeEnabled();
  const panelHeight = await page.locator(".shop-chat-surface").evaluate((element) => element.clientHeight);
  await page.getByLabel("Your message").fill("Exchange policy?");
  await page.getByRole("button", { name: "Send message", exact: true }).click();
  await expect.poll(() => sends).toBe(1);
  await expect(page.getByLabel("Your message")).toHaveValue("");
  await expect(page.locator(".chat-bubble.inbound")).toHaveCount(1);
  await expect(page.locator(".chat-bubble.inbound")).toContainText("Exchange policy?");
  await expect(page.locator(".chat-bubble.inbound")).toHaveCSS("animation-name", "chat-message-enter");
  await expect(page.locator(".chat-send")).toHaveClass(/is-sending/);
  await expect(page.locator(".chat-send-plane")).toHaveCSS("animation-name", "chat-send-away");
  await expect(page.locator(".chat-activity")).toHaveText(/Dukaan Dost is thinking/);
  await expect(page.locator(".chat-typing-dots i")).toHaveCount(3);
  await expect(page.locator(".chat-typing-dots i").first()).toHaveCSS("animation-name", "chat-dot");
  expect(await page.locator(".shop-chat-surface").evaluate((element) => element.clientHeight)).toBe(panelHeight);
  await expect(page.getByRole("region", { name: "Welcome to Dukaan Dost" })).toHaveCount(0);
  await page.getByRole("button", { name: "Close chat" }).click();
  await launcher.click();
  await expect(page.getByRole("button", { name: "Send message", exact: true })).toBeDisabled();
  finish?.();
  await expect(page.getByText("BROWSER TEST FIXTURE: size exchange within 7 days.")).toBeVisible();
  await expect(page.locator(".chat-bubble.inbound")).toHaveCount(1);
  await expect(page.locator(".chat-bubble.outbound")).toHaveCSS("animation-name", "chat-message-enter");
  await expect(page.locator(".chat-activity")).toHaveCount(0);
  expect(await page.locator(".shop-chat-surface").evaluate((element) => element.clientHeight)).toBe(panelHeight);
  await expect(page.locator(".chat-send")).not.toHaveClass(/is-sending/);
  await page.getByRole("button", { name: "Refresh chat", exact: true }).click();
  await expect(page.getByRole("button", { name: "New chat" })).toBeEnabled();
  await expect(page.locator(".chat-message-enter")).toHaveCount(0);
  expect(sends).toBe(1);
});

test("welcome is new-chat only and suggestions fill the composer without sending", async ({ page }) => {
  await page.goto("/shop");
  await page.getByRole("button", { name: "Ask Dukaan Dost" }).click();
  const welcome = page.getByRole("region", { name: "Welcome to Dukaan Dost" });
  await expect(welcome).toBeVisible();
  await expect.poll(() => page.locator(".shop-chat-content").evaluate((element) => element.scrollTop)).toBe(0);
  await page.getByRole("button", { name: /Find your fit/ }).click();
  await expect(page.getByLabel("Your message")).toHaveValue("Black kurta medium mein available hai?");
  await expect(page.getByLabel("Your message")).toBeFocused();
  await expect(page.locator(".chat-bubble")).toHaveCount(0);
  await page.getByRole("button", { name: /Know before you buy/ }).click();
  await expect(page.getByLabel("Your message")).toHaveValue("Size fit na ho tou exchange policy kya hai?");
  await page.getByRole("button", { name: "Send message", exact: true }).click();
  await expect(page.getByText("BROWSER TEST FIXTURE: size exchange within 7 days.")).toBeVisible();
  await expect(welcome).toHaveCount(0);
  const privacy = page.getByText(/This tab stores a private chat access token/);
  await expect(privacy).not.toBeVisible();
  await page.getByText("Chat information", { exact: true }).click();
  await expect(privacy).toBeVisible();
  await page.reload();
  await page.getByRole("button", { name: "Ask Dukaan Dost" }).click();
  await expect(page.getByText("BROWSER TEST FIXTURE: size exchange within 7 days.")).toBeVisible();
  await expect(welcome).toHaveCount(0);
  await expect(page.locator(".chat-message-enter")).toHaveCount(0);
  await expect(privacy).not.toBeVisible();
  await page.getByRole("button", { name: "New chat", exact: true }).click();
  await page.getByRole("button", { name: "Start new chat", exact: true }).click();
  await expect(welcome).toBeVisible();
  await expect(page.locator(".chat-bubble")).toHaveCount(0);
});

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
  await expect(page.getByText(/Seller support — automated replies paused/)).toBeVisible();
  const seller = await context.newPage();
  await seller.goto("/");
  await seller.getByLabel("Store access token").fill(process.env.E2E_ADMIN_TOKEN ?? "");
  await seller.getByRole("button", { name: "Connect store" }).click();
  await seller.getByRole("button", { name: "Conversations", exact: true }).click();
  const conversationId = await page.evaluate(async () => {
    const token = sessionStorage.getItem("dukaan-dost-chat-session");
    const response = await fetch("/api/shop/chat", { headers: { "X-Chat-Token": token ?? "" } });
    return (await response.json()).data.conversation_id as string;
  });
  await seller.getByRole("button", { name: new RegExp(`Website / ${conversationId.slice(0, 8)}`) }).click();
  const sourced = seller.locator(".inbox-ai").first();
  await sourced.getByText(/AI reply · 1 source/).click();
  await expect(sourced.getByText(/^Policy: .+ \(v\d+\)$/)).toBeVisible();
  await expect(sourced.getByText(/web-assistant-/)).toBeVisible();
  await expect(seller.locator(".inbox-ai").last().getByText("AI reply · no sources")).toBeVisible();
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
  await expect(page.locator(".chat-activity")).toHaveCount(0);
  await expect(page.locator(".chat-bubble.inbound")).toContainText("Needs retry");
  await expect(page.getByRole("region", { name: "Welcome to Dukaan Dost" })).toHaveCount(0);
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
  await page.getByRole("button", { name: "Start new chat", exact: true }).click();
  await expect(page.locator(".chat-bubble")).toHaveCount(0);
});

test("new chat confirmation preserves draft and session until explicitly confirmed", async ({ page }) => {
  for (const width of [390, 1280]) {
    await page.setViewportSize({ width, height: 568 });
    await page.goto("/shop");
    await page.getByRole("button", { name: "Ask Dukaan Dost" }).click();
    const chat = page.getByRole("dialog", { name: "Dukaan Dost", exact: true });
    await expect(chat.getByRole("button", { name: "New chat" })).toBeEnabled();
    await chat.getByLabel("Your message").fill("Exchange policy?");
    await chat.getByRole("button", { name: "Send message", exact: true }).click();
    await expect(chat.locator(".chat-bubble.outbound")).toHaveCount(1);
    const token = await page.evaluate(() => sessionStorage.getItem("dukaan-dost-chat-session"));
    expect(token).toBeTruthy();
    await chat.getByLabel("Your message").fill("Keep this draft");
    const confirmation = page.getByRole("dialog", { name: "Start a new chat?", exact: true });
    const newChat = chat.getByRole("button", { name: "New chat", exact: true });
    await newChat.click();
    await expect(confirmation).toBeVisible();
    expect(await confirmation.evaluate((element) => element.matches(":modal"))).toBe(false);
    await expect(confirmation).toHaveAttribute("aria-modal", "false");
    await expect(newChat).toHaveAttribute("aria-expanded", "true");
    await expect(confirmation.getByRole("button", { name: "Keep chatting" })).toBeFocused();
    await page.keyboard.press("Tab");
    await expect(confirmation.getByRole("button", { name: "Start new chat", exact: true })).toBeFocused();
    await page.keyboard.press("Tab");
    await expect(newChat).toBeFocused();
    await page.keyboard.press("Shift+Tab");
    await expect(confirmation.getByRole("button", { name: "Start new chat", exact: true })).toBeFocused();
    await confirmation.getByRole("button", { name: "Keep chatting" }).click();
    await expect(newChat).toBeFocused();
    await expect(chat.getByLabel("Your message")).toHaveValue("Keep this draft");
    expect(await page.evaluate(() => sessionStorage.getItem("dukaan-dost-chat-session"))).toBe(token);
    await newChat.click();
    await page.keyboard.press("Escape");
    await expect(confirmation).not.toBeVisible();
    await expect(chat).toBeVisible();
    await expect(newChat).toBeFocused();
    await newChat.click();
    await chat.getByLabel("Your message").click();
    await expect(confirmation).not.toBeVisible();
    await expect(chat).toBeVisible();
    await expect(chat.getByLabel("Your message")).toBeFocused();
    await expect(chat.getByLabel("Your message")).toHaveValue("Keep this draft");
    await expect(chat.locator(".chat-bubble")).toHaveCount(2);
    await newChat.click();
    await expect.poll(async () => {
      const popover = await confirmation.boundingBox();
      const composer = await chat.locator(".shop-chat-composer").boundingBox();
      return popover!.y + popover!.height <= composer!.y;
    }).toBe(true);
    const bounds = await confirmation.boundingBox();
    expect(bounds!.x).toBeGreaterThanOrEqual(0);
    expect(bounds!.y).toBeGreaterThanOrEqual(0);
    expect(bounds!.x + bounds!.width).toBeLessThanOrEqual(width);
    expect(bounds!.y + bounds!.height).toBeLessThanOrEqual(568);
    const composerBounds = await chat.locator(".shop-chat-composer").boundingBox();
    expect(bounds!.y + bounds!.height).toBeLessThanOrEqual(composerBounds!.y);
    await confirmation.getByRole("button", { name: "Start new chat", exact: true }).click();
    await expect(confirmation).not.toBeVisible();
    await expect(chat.getByLabel("Your message")).toHaveValue("");
    await expect(chat.getByLabel("Your message")).toBeFocused();
    await expect(chat.locator(".chat-bubble")).toHaveCount(0);
    expect(await page.evaluate(() => sessionStorage.getItem("dukaan-dost-chat-session"))).toBeNull();
    await expect(chat.getByRole("region", { name: "Welcome to Dukaan Dost" })).toBeVisible();
  }
});

test("reduced motion keeps pending feedback visible without animated chat effects", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  let finish: (() => void) | undefined;
  const released = new Promise<void>((resolve) => { finish = resolve; });
  await page.route("**/api/shop/chat/messages", async (route) => {
    await released;
    await route.continue();
  });
  await page.goto("/shop");
  await page.getByRole("button", { name: "Ask Dukaan Dost" }).click();
  const modal = page.getByRole("dialog", { name: "Dukaan Dost", exact: true });
  await expect(modal).toHaveCSS("animation-name", "none");
  await expect(page.getByRole("button", { name: "New chat" })).toBeEnabled();
  await page.getByLabel("Your message").fill("Exchange policy?");
  await page.getByRole("button", { name: "Send message", exact: true }).click();
  await expect(page.locator(".chat-activity")).toBeVisible();
  for (const selector of [".chat-bubble", ".chat-activity", ".chat-activity-mark", ".chat-typing-dots i", ".chat-send-loader"]) {
    await expect(page.locator(selector).first()).toHaveCSS("animation-name", "none");
  }
  await expect(page.locator(".chat-send-loader")).toBeVisible();
  finish?.();
  await expect(page.getByText("BROWSER TEST FIXTURE: size exchange within 7 days.")).toBeVisible();
  await expect(page.locator(".chat-bubble.outbound")).toHaveCSS("animation-name", "none");
});

test("chat follows new messages but does not pull readers away from older history", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 568 });
  await page.goto("/shop");
  await page.getByRole("button", { name: "Ask Dukaan Dost" }).click();
  await expect(page.getByRole("button", { name: "New chat" })).toBeEnabled();
  const panel = page.locator(".shop-chat-content");
  const remaining = () => panel.evaluate((element) => element.scrollHeight - element.scrollTop - element.clientHeight);
  for (let index = 0; index < 3; index += 1) {
    await page.getByLabel("Your message").fill(`Exchange question ${index}: ${"Please explain the policy. ".repeat(20)}`);
    await page.getByRole("button", { name: "Send message", exact: true }).click();
    await expect(page.locator(".chat-bubble.outbound")).toHaveCount(index + 1);
    await expect(page.getByRole("button", { name: "New chat" })).toBeEnabled();
    await expect.poll(remaining).toBeLessThan(5);
  }
  let finish: (() => void) | undefined;
  const released = new Promise<void>((resolve) => { finish = resolve; });
  await page.route("**/api/shop/chat/messages", async (route) => {
    await released;
    await route.continue();
  });
  await page.getByLabel("Your message").fill("One more exchange question");
  await page.getByRole("button", { name: "Send message", exact: true }).click();
  await expect(page.locator(".chat-activity")).toBeVisible();
  await expect.poll(remaining).toBeLessThan(5);
  await panel.dispatchEvent("wheel", { deltaY: -1000 });
  await panel.evaluate((element) => element.scrollTo({ top: 0, behavior: "instant" }));
  await expect.poll(() => panel.evaluate((element) => element.scrollTop)).toBe(0);
  // Let the scroll event register the user's intent before the held reply arrives.
  await expect.poll(remaining).toBeGreaterThan(100);
  finish?.();
  await expect(page.locator(".chat-bubble.outbound")).toHaveCount(4);
  await expect(page.getByRole("button", { name: "New chat" })).toBeEnabled();
  expect(await panel.evaluate((element) => element.scrollTop)).toBeLessThan(5);
});

test("chat shows order status only after the order number and checkout mobile match", async ({ page, request }) => {
  const items = [{ variant_id: "chiffon-dupatta-one-cream", quantity: 1 }];
  const quote = await (await request.post("/api/shop/cart/quote", { data: { items } })).json();
  const placed = await request.post("/api/shop/orders", {
    data: {
      request_id: crypto.randomUUID(),
      items,
      customer: { name: "Chat Customer", phone: "03004445555", address: "House 7, Chat Street", city: "Multan" },
      accepted_total_minor: quote.data.total_minor,
      accept_cod: true,
    },
  });
  expect(placed.status()).toBe(201);
  const orderNumber: string = (await placed.json()).data.order_number;

  await page.goto("/shop");
  await page.getByRole("button", { name: "Ask Dukaan Dost" }).click();
  await page.getByRole("button", { name: /Where is my order/ }).click();
  await expect(page.getByLabel("Your message")).toHaveValue("Mera order kahan hai? Status check kar dein.");
  await page.getByLabel("Your message").fill(orderNumber);
  await page.getByRole("button", { name: "Send message", exact: true }).click();
  await expect(page.getByText(`Order ${orderNumber} ke liye checkout wala mobile number bhi bhej dein`)).toBeVisible();
  await page.getByLabel("Your message").fill("0300 9999999");
  await page.getByRole("button", { name: "Send message", exact: true }).click();
  await expect(page.getByText(/koi order nahi mila/)).toBeVisible();
  await page.getByLabel("Your message").fill("0300 4445555");
  await page.getByRole("button", { name: "Send message", exact: true }).click();
  const reply = page.locator(".chat-bubble.outbound").last();
  await expect(reply).toContainText(`Order ${orderNumber} ka status: Placed`);
  await expect(reply).toContainText("Chiffon Dupatta (ONE / Cream) x1");
  await expect(reply).not.toContainText(/Chat Customer|Chat Street|Multan|03004445555/);
  await page.getByText("Latest sourced answer").click();
  await expect(page.getByText(`Order ${orderNumber} · placed (verified)`)).toBeVisible();
});