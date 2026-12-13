import { randomUUID } from "node:crypto";
import { readFile } from "node:fs/promises";
import { isAbsolute, join } from "node:path";
import { test, expect, type Page } from "@playwright/test";

const inbox = process.env.SLOTSYNC_TEST_INBOX;
const googleClientId = process.env.VITE_GOOGLE_CLIENT_ID;

async function requestCode(
  page: Page,
  directory: string,
  email: string,
  purpose: "signup" | "reset",
) {
  const signup = purpose === "signup";
  const response = page.waitForResponse(
    "**/api/v1/auth/" + (signup ? "register" : "password/forgot"),
  );
  await page
    .getByRole("button", {
      name: signup ? "Send verification code" : "Send reset code",
    })
    .click();
  const result = await response;
  expect(result.status()).toBe(202);
  const { challenge_id } = await result.json();
  expect(challenge_id).toMatch(/^[a-f0-9-]{36}$/);
  const file = join(directory, challenge_id + ".json");
  // Local delivery may still be writing the message after the HTTP response.
  let code = "";
  await expect(async () => {
    const message = JSON.parse(await readFile(file, "utf8"));
    expect(message.email).toBe(email);
    expect(message.purpose).toBe(purpose);
    expect(
      typeof message.code === "string" && /^\d{6}$/.test(message.code),
    ).toBe(true);
    code = message.code;
  }).toPass({ timeout: 5000 });
  return code;
}

test("verify email, book a seat, reset password and recover the same receipt", async ({
  page,
}) => {
  test.skip(
    !inbox,
    "Requires a local development inbox and disposable database",
  );
  if (!inbox || !isAbsolute(inbox))
    throw Error("Use an absolute SLOTSYNC_TEST_INBOX path");
  await page.setViewportSize({ width: 390, height: 844 });
  await page.route("https://accounts.google.com/**", (route) => route.abort());
  const email = `student-${randomUUID()}@example.org`;
  const password = randomUUID();
  const newPassword = randomUUID();
  const dialog = page.getByRole("dialog");
  const signIn = page
    .getByRole("banner")
    .getByRole("button", { name: "Sign in" });
  const emailField = dialog.getByLabel("Email address");
  const passwordField = dialog.getByLabel("Password", { exact: true });
  const profile = page.getByRole("button", { name: "Sign out Sam" });
  await page.goto("/");
  await page.getByText("SQL Fundamentals", { exact: true }).click();
  await page.getByText("B1", { exact: true }).click();
  await page
    .getByRole("button", { name: "Sign in to hold B1", exact: true })
    .click();
  await dialog.getByRole("button", { name: "Create account" }).click();
  await dialog.getByLabel("Name", { exact: true }).fill("Sam");
  await emailField.fill(email);
  await passwordField.fill(password);
  const code = await requestCode(page, inbox, email, "signup");
  await expect(dialog.getByRole("button", { name: /Resend/ })).toBeDisabled();
  await dialog.getByLabel("Verification code").fill(code);
  await dialog.getByRole("button", { name: "Verify email" }).click();
  await expect(profile).toBeVisible();
  await page.getByRole("button", { name: "Hold B1", exact: true }).click();
  await page.getByRole("button", { name: "Confirm booking" }).click();
  await expect(page.locator("code")).toBeVisible();
  const receipt = await page.locator("code").innerText();
  await profile.click();

  await signIn.click();
  await dialog.getByRole("button", { name: "Forgot password?" }).click();
  await emailField.fill(email);
  const reset = await requestCode(page, inbox, email, "reset");
  await dialog.getByLabel("Reset code").fill(reset);
  await dialog.getByLabel("New password").fill(newPassword);
  await dialog.getByRole("button", { name: "Reset password" }).click();
  await expect(dialog).toContainText("Sign in with your new password.");
  await emailField.fill(email);
  await passwordField.fill(newPassword);
  await dialog.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(profile).toBeVisible();
  await page.getByRole("navigation").getByText("My bookings").click();
  await expect(page.locator("code")).toHaveText(receipt);
});

test("Google button submits the credential and loads the session with a simulated provider", async ({
  page,
}) => {
  test.skip(
    !googleClientId,
    "Requires a frontend built with VITE_GOOGLE_CLIENT_ID",
  );
  const user = { id: 99, email: "demo@example.org", name: "Maya" };
  let signedIn = false;
  await page.route("https://accounts.google.com/**", (route) => {
    if (new URL(route.request().url()).pathname !== "/gsi/client")
      return route.abort();
    return route.fulfill({
      contentType: "application/javascript",
      body: `
        let options;
        window.google = { accounts: { id: {
          initialize(config) { options = config },
          renderButton(container) {
            const button = document.createElement("button");
            button.type = "button";
            button.textContent = "Test Google sign-in";
            button.onclick = () => options.callback({ credential: "test-" + options.client_id });
            container.replaceChildren(button);
          }
        } } };
      `,
    });
  });
  await page.route("**/api/v1/auth/me", (route) =>
    signedIn
      ? route.fulfill({ json: user })
      : route.fulfill({ status: 401, json: { code: "sign_in_required" } }),
  );
  await page.route("**/api/v1/me/*", (route) => route.fulfill({ json: [] }));
  await page.route("**/api/v1/auth/google", (route) => {
    signedIn = true;
    return route.fulfill({ json: user });
  });
  await page.goto("/");
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  const request = page.waitForRequest("**/api/v1/auth/google");
  await page.getByRole("button", { name: "Test Google sign-in" }).click();
  const submitted = await request;
  expect(submitted.method()).toBe("POST");
  expect(submitted.postDataJSON()).toEqual({
    credential: "test-" + googleClientId,
  });
  await expect(
    page.getByRole("button", { name: "Sign out Maya" }),
  ).toBeVisible();
  await expect(page.getByRole("dialog")).toHaveCount(0);
});
