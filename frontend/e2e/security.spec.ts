import { expect, test } from "@playwright/test";

test("real HTTPS session, browser credential privacy and request rejection", async ({
  page,
  context,
}) => {
  const prefix = "/api/v1/browser/staff";
  const origin = "https://127.0.0.1:8447";
  const headers = { Origin: origin, "X-Daily-Brew-Browser": "1" };
  const request = context.request;
  const unauthorized = await request.get(prefix + "/tickets/open", { headers });
  expect(unauthorized.status()).toBe(401);
  expect(await unauthorized.text()).not.toContain("customer_phone");

  await page.goto("/staff");
  await page.getByLabel("Staff credential").fill("synthetic-browser-staff");
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Support desk" }),
  ).toBeVisible();
  const cookie = (await context.cookies()).find(
    (c) => c.name === "__Host-daily_brew_staff",
  );
  expect(cookie).toMatchObject({
    httpOnly: true,
    secure: true,
    sameSite: "Strict",
    path: "/",
  });
  expect(cookie?.value).not.toContain("synthetic-browser-staff");
  expect(
    await page.evaluate(() => [
      document.cookie,
      localStorage.length,
      sessionStorage.length,
    ]),
  ).toEqual(["", 0, 0]);
  await page.reload();
  await expect(
    page.getByRole("heading", { name: "Support desk" }),
  ).toBeVisible();

  const csrfFailure = await request.put(prefix + "/tickets/T-FAKE/draft", {
    headers,
    data: { draft_text: "blocked" },
  });
  expect(csrfFailure.status()).toBe(403);
  const crossOrigin = await request.get(prefix + "/tickets/open", {
    headers: { ...headers, Origin: "https://different.example" },
  });
  expect(crossOrigin.status()).toBe(403);
  for (const script of await page
    .locator("script[src]")
    .evaluateAll((nodes) =>
      nodes.map((node) => (node as HTMLScriptElement).src),
    )) {
    const source = await (await request.get(script)).text();
    expect(source).not.toMatch(
      /synthetic-browser-staff|LLM_API_KEY|SUPPORT_STAFF_API_KEY|DAILY_BREW_API_KEY/,
    );
  }

  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page.getByLabel("Staff credential")).toBeVisible();
  const replay = await request.get(prefix + "/tickets/open", {
    headers: { ...headers, Cookie: `${cookie!.name}=${cookie!.value}` },
  });
  expect(replay.status()).toBe(401);
  let throttled = false;
  for (let attempt = 0; attempt < 12; attempt++) {
    const denied = await request.post(prefix + "/session", {
      headers,
      data: { key: "synthetic-invalid-key" },
    });
    if (denied.status() === 429) {
      expect(Number(denied.headers()["retry-after"])).toBeGreaterThan(0);
      throttled = true;
      break;
    }
    expect(denied.status()).toBe(401);
  }
  expect(throttled).toBe(true);
});
