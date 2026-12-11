import { expect, test } from "@playwright/test";

test("staff access, search, pagination, stored draft, logout and expiry", async ({
  page,
}) => {
  test.skip(
    page.viewportSize()!.width !== 1440,
    "Staff workflow uses the desktop project",
  );
  let loggedIn = false;
  let draft = "";
  const csrf = "synthetic-csrf";
  const order = {
    order_id: "DB-100",
    customer_name: "Synthetic Customer",
    customer_phone: "5550100",
    status: "shipped",
    pincode: "123456",
    items: "Coffee",
    created_at: "2026-12-10",
    awb: "AWB100",
  };
  const ticket = (id: string) => ({
    ticket: {
      ticket_id: id,
      message: "Where is my parcel?",
      customer_phone: "5550100",
    },
    suggested_reply: "Let us check.",
    latest_order: order,
    saved_draft: draft ? { draft_text: draft, sent: false } : null,
  });
  const searched: string[] = [];
  await page.route("**/api/v1/browser/staff/**", async (route) => {
    const request = route.request(),
      url = new URL(request.url()),
      method = request.method();
    const body = () => request.postDataJSON();
    if (url.pathname.endsWith("/session") && method === "POST") {
      loggedIn = body().key === "fixture-only";
      return route.fulfill({
        status: loggedIn ? 204 : 401,
        headers: loggedIn ? { "X-CSRF-Token": csrf } : {},
      });
    }
    if (!loggedIn) return route.fulfill({ status: 401 });
    if (method !== "GET" && request.headers()["x-csrf-token"] !== csrf)
      return route.fulfill({ status: 403 });
    if (url.pathname.endsWith("/session")) {
      if (method === "DELETE") loggedIn = false;
      return route.fulfill({
        status: 204,
        headers: loggedIn ? { "X-CSRF-Token": csrf } : {},
      });
    }
    if (url.pathname.endsWith("/orders/search")) {
      searched.push(body().query);
      return route.fulfill({
        json: {
          orders: [
            { ...order, order_id: body().offset ? "DB-101" : order.order_id },
          ],
          total_orders: 28,
        },
      });
    }
    if (url.pathname.endsWith("/tickets/open")) {
      const offset = Number(url.searchParams.get("offset") ?? 0);
      return route.fulfill({
        json: {
          tickets: [ticket(offset ? "T-2" : "T-1")],
          total_open_tickets: 27,
        },
      });
    }
    if (url.pathname.endsWith("/flags"))
      return route.fulfill({
        json: {
          delayed_shipment_count: 1,
          multiple_open_ticket_customer_count: 1,
          delayed_shipments: [
            {
              order_id: "DELAYED-1",
              customer_name: "Synthetic Customer",
              days_since_shipment: 8,
            },
          ],
          multiple_open_ticket_customers: [
            { customer_phone: "5550100", open_ticket_count: 2 },
          ],
        },
      });
    draft = body().draft_text;
    return route.fulfill({ json: { draft_text: draft, sent: false } });
  });
  await page.goto("/staff");
  await expect(page.getByText("T-1")).toHaveCount(0);
  const credential = page.getByLabel("Staff credential");
  await credential.fill("bad");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("alert")).toContainText("credential invalid");
  await credential.fill("fixture-only");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByText("DELAYED-1", { exact: false })).toBeVisible();
  await expect(page.getByText(/5550100 · 2 tickets/)).toBeVisible();
  for (const query of ["5550100", "DB-100", "AWB100"]) {
    await page.getByLabel("Phone, order ID or AWB").fill(query);
    await page.getByRole("button", { name: "Search", exact: true }).click();
    await expect(
      page
        .getByRole("region", { name: "Order search" })
        .getByText("DB-100", { exact: true }),
    ).toBeVisible();
  }
  const orderPager = page.getByRole("navigation", { name: "Order pages" });
  await orderPager.getByRole("button", { name: "Next" }).click();
  await expect(page.getByText("DB-101", { exact: true })).toBeVisible();
  expect(searched).toEqual(["5550100", "DB-100", "AWB100", "AWB100"]);
  const ticketPager = page.getByRole("navigation", { name: "Ticket pages" });
  await ticketPager.getByRole("button", { name: "Next" }).click();
  await expect(page.getByText("T-2")).toBeVisible();
  await ticketPager.getByRole("button", { name: "Previous" }).click();
  await page.getByText("T-1").click();
  await page.getByLabel("Reply draft").fill("Synthetic draft");
  await page.getByRole("button", { name: "Save draft" }).click();
  await expect(page.getByText("Draft saved · Unsent")).toBeVisible();
  await page.reload();
  await page.getByText("T-1").click();
  await expect(page.getByLabel("Reply draft")).toHaveValue("Synthetic draft");
  expect(
    await page.evaluate(() => localStorage.length + sessionStorage.length),
  ).toBe(0);
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(credential).toBeVisible();
  await credential.fill("fixture-only");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByText("T-1")).toBeVisible();
  loggedIn = false;
  await page.reload();
  await expect(credential).toBeVisible();
  await expect(page.getByText("T-1")).toHaveCount(0);
});
