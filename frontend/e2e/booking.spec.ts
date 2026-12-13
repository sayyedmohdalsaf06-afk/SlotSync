import { test, expect, type Page } from "@playwright/test";

async function signIn(page: Page, name: string) {
  await page.getByLabel("Email address").fill(name + "@example.org");
  await page.getByLabel("Password").fill(process.env.SEED_PASSWORD!);
  await page
    .getByRole("dialog")
    .getByRole("button", { name: "Sign in" })
    .click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
}

test("find a workshop on desktop and mobile", async ({ page }, testInfo) => {
  for (const width of [1360, 390]) {
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/");
    await expect(page.locator(".card")).toHaveCount(6);
    await page.evaluate(() => document.fonts.ready);
    await page.screenshot({
      path: testInfo.outputPath("catalog" + width + ".png"),
      fullPage: true,
    });
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBe(width);
    await page.getByRole("button", { name: "Design", exact: true }).click();
    await expect(page.locator(".card")).toHaveCount(2);
    await page
      .getByRole("searchbox")
      .or(page.getByRole("textbox"))
      .fill("Figma");
    await page.getByRole("button", { name: "List view" }).click();
    await expect(page.locator(".card")).toHaveCount(1);
    await page.getByLabel("Clear search").click();
    await page.getByLabel("Sort workshops").selectOption("Most seats");
    await expect(page.locator(".card").first()).toContainText("Figma");
  }
});

test("two students compete, release, recover a lost confirmation and sign out", async ({
  browser,
  page,
}, testInfo) => {
  test.skip(
    !process.env.SEED_PASSWORD,
    "Requires disposable demo database and SEED_PASSWORD",
  );
  const other = await browser.newPage({
    viewport: { width: 390, height: 844 },
  });
  try {
    for (const [student, name] of [
      [page, "asha"],
      [other, "kabir"],
    ] as const) {
      await student.goto(process.env.SLOTSYNC_TEST_ORIGIN ?? "http://localhost:5173/");
      await student.getByText("Git for Beginners").click();
      await student.getByText("B12", { exact: true }).click();
      await student.getByText("Sign in to hold B12").click();
      await signIn(student, name);
      await expect(
        student.getByText("Hold B12", { exact: true }),
      ).toBeVisible();
    }
    await page.getByText("Hold B12", { exact: true }).click();
    await expect(page.getByRole("timer")).toBeVisible();
    await page.screenshot({ path: testInfo.outputPath("review.png") });
    await expect(other.getByRole("radio", { name: "B12" })).toBeDisabled();
    await page.reload();
    await expect(page.getByRole("timer")).toBeVisible();
    await page.getByText("Release seat").click();
    await expect(page.getByRole("radio", { name: "B12" })).toBeEnabled();
    await expect(other.getByRole("radio", { name: "B12" })).toBeEnabled();
    await other.getByText("B12", { exact: true }).click();
    await other.getByText("Hold B12", { exact: true }).click();
    await expect(other.getByRole("timer")).toBeVisible();
    await other.screenshot({
      path: testInfo.outputPath("mobile.png"),
      fullPage: true,
    });
    await other.getByLabel("Simulated payment").selectOption("declined");
    await other.getByText("Confirm booking").click();
    await expect(other.getByRole("alert")).toContainText("declined");
    await other.getByLabel("Simulated payment").selectOption("approved");
    const attempts: string[] = [];
    await other.route("**/confirm", async (route) => {
      attempts.push(route.request().url());
      if (attempts.length === 1) {
        await route.fetch();
        await route.abort();
      } else await route.continue();
    });
    await other.getByText("Confirm booking").click();
    await expect(other.getByText("Booking confirmed")).toBeVisible();
    expect(attempts).toHaveLength(2);
    expect(attempts[0]).toBe(attempts[1]);
    const reference = await other.locator("code").innerText();
    await other.getByRole("navigation").getByText("My bookings").click();
    await other.reload();
    await expect(other.locator("code")).toHaveText(reference);
    await page.getByText("My bookings").click();
    await expect(page.getByText(/haven’t booked/)).toBeVisible();
    await expect(other.locator("canvas")).toBeVisible();
    other.once("dialog", dialog => dialog.accept());
    await other.getByRole("button", {name: "Cancel booking"}).click();
    await expect(other.getByText(/haven’t booked/)).toBeVisible();
    await other.getByTitle("Sign out").click();
    await expect(other.getByText("Sign in to see your bookings")).toBeVisible();
  } finally {
    await other.close();
  }
});

test("keyboard selection, offline retry and an expiring hold", async ({
  page,
}) => {
  // Short simulated deadline keeps this UI test independent of wall clock time.
  let expired = false;
  let reserved = false;
  await page.route("**/api/v1/**", async (route) => {
    const path = new URL(route.request().url()).pathname.split("/api/v1/")[1];
    if (path === "auth/me")
      return route.fulfill({
        json: { id: 1, name: "Asha", email: "asha@example.org" },
      });
    if (path === "me/bookings") return route.fulfill({ json: [] });
    const record = {
      hold_id: "demo",
      seat_label: "B1",
      workshop_id: 1,
      expires_at: "2030-01-01T10:00:02Z",
      server_time: "2030-01-01T10:00:00Z",
    };
    if (path === "workshops/1/holds") {
      reserved = true;
      return route.fulfill({ status: 201, json: record });
    }
    if (path === "me/holds")
      return route.fulfill({ json: reserved && !expired ? [record] : [] });
    if (path === "workshops/1")
      return route.fulfill({
        json: {
          id: 1,
          title: "Git for Beginners",
          venue: "Lab 2",
          starts_at: "2099-01-01T12:00:00Z",
          hold_seconds: 300,
          seats: [
            {
              label: "B1",
              status: reserved && !expired ? "held" : "available",
            },
          ],
        },
      });
    await route.continue();
  });
  await page.route("**/api/v1/workshops/1", (route) => route.abort(), {
    times: 1,
  });
  await page.goto("/#/workshops/1");
  await page.getByRole("button", { name: "Retry" }).click();
  const seat = page.getByRole("radio", { name: "B1" });
  await seat.focus();
  await page.keyboard.press("Space");
  await page.getByText("Hold B1", { exact: true }).click();
  await expect(page.getByRole("timer")).toBeVisible();
  expired = true;
  await expect(page.getByRole("alert")).toContainText("hold ended");
  await expect(seat).toBeEnabled();
});
