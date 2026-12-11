import { expect, test } from "@playwright/test";

test("storefront navigation, FAQ, local assets and responsive design", async ({
  page,
}) => {
  const errors: string[] = [];
  const broken: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  page.on("response", (response) => {
    if (response.url().includes("/assets/") && !response.ok())
      broken.push(response.url());
  });
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "Daily Brew.", exact: true }),
  ).toBeVisible();
  const toggle = page.getByRole("button", { name: "Open navigation" });
  if (await toggle.isVisible()) await toggle.click();
  await page
    .getByRole("navigation", { name: "Main navigation" })
    .getByRole("link", { name: "Coffee", exact: true })
    .click();
  await expect(page).toHaveURL(/#coffee$/);
  await expect(
    page.getByRole("heading", { name: "Original cold brew" }),
  ).toBeVisible();
  await page
    .getByText("How do I store opened cold brew?", { exact: true })
    .click();
  await expect(page.getByText(/finish it within seven days/)).toBeVisible();
  expect(
    await page.evaluate(
      () =>
        document.documentElement.scrollWidth <=
        document.documentElement.clientWidth,
    ),
  ).toBe(true);
  expect(errors).toEqual([]);
  expect(broken).toEqual([]);
});

test("chat loads, errors, retries, scrolls, clears and closes", async ({
  page,
}) => {
  let attempts = 0;
  let release = () => {};
  const pending = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route("**/ready", (route) =>
    route.fulfill({ json: { status: "ready" } }),
  );
  await page.route("**/api/v1/browser/chat", async (route) => {
    const question = route.request().postDataJSON().question;
    attempts++;
    if (attempts === 1) {
      await pending;
      return route.fulfill({ status: 503, json: { detail: "Unavailable" } });
    }
    const answer =
      attempts === 2
        ? "Store at 2–6°C."
        : Array.from({ length: 30 }, () => `Reply to ${question}.`).join("\n");
    return route.fulfill({ json: { answer, status: "answered" } });
  });
  await page.goto("/");
  await page.getByRole("button", { name: "Open Brew Buddy" }).click();
  const dialog = page.getByRole("dialog", { name: "Brew Buddy" });
  await expect(dialog.getByText(/Hi! I’m Brew Buddy/)).toBeVisible();
  const send = dialog.getByRole("button", { name: "Send message" });
  const input = dialog.getByRole("textbox", { name: "Your question" });
  await expect(send).toBeDisabled();
  await input.fill("a".repeat(501));
  await expect(send).toBeDisabled();
  await expect(input).toHaveAttribute("aria-invalid", "true");
  await dialog
    .getByRole("button", { name: "How should I store cold brew?" })
    .click();
  await expect(dialog.getByRole("status")).toContainText("brewing a reply");
  release();
  await expect(
    dialog.getByText(/temporarily|unavailable right now/),
  ).toBeVisible();
  await dialog.getByRole("button", { name: "Retry" }).click();
  await expect(dialog.getByText("Store at 2–6°C.")).toBeVisible();
  await input.fill("Coffee beans?");
  await input.press("Enter");
  await expect(dialog.getByText(/Reply to Coffee beans/)).toBeVisible();
  await expect
    .poll(() =>
      dialog
        .getByRole("log")
        .evaluate((el) => el.scrollHeight - el.scrollTop - el.clientHeight),
    )
    .toBeLessThan(3);
  const bounds = await dialog.boundingBox();
  expect(bounds!.x).toBeGreaterThanOrEqual(10);
  expect(bounds!.x + bounds!.width).toBeLessThanOrEqual(
    page.viewportSize()!.width - 10,
  );
  await dialog.getByRole("button", { name: "Clear conversation" }).click();
  await expect(dialog.getByText("Store at 2–6°C.")).toHaveCount(0);
  await input.press("Escape");
  await expect(dialog).toHaveCount(0);
  expect(attempts).toBe(3);
});
