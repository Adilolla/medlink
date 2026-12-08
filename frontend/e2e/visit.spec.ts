import { expect, Page, test } from "@playwright/test";
import { resolve } from "node:path";
import { mkdir } from "node:fs/promises";

async function capture(page: Page, name: string) {
  await page.evaluate(() => document.fonts.ready);
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  if (process.env.MEDLINK_CAPTURE) {
    const directory = resolve(process.env.MEDLINK_CAPTURE);
    await mkdir(directory, { recursive: true });
    await page.screenshot({
      path: resolve(directory, name + ".png"),
      fullPage: true,
    });
  }
}

test("a clinician, mobile patient and operators complete one persistent visit", async ({
  browser,
  page,
}) => {
  const failures: string[] = [];
  await page.goto("/demo");
  await page.getByRole("button", { name: "Start demo", exact: true }).click();
  await expect(page.getByRole("link", { name: "Open Doctor" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Open Patient" })).toBeVisible();
  await expect(page.locator(".demo-role")).toHaveCount(2);
  await expect(page.getByRole("link", { name: "Open Pharmacy" })).toHaveCount(0);
  await capture(page, "demo-launcher");
  await page.goto("/clinician");
  await expect(page.getByText("Waiting for Alex Reed")).toBeVisible();
  await page.getByRole("button", { name: "Call settings", exact: true }).click();
  await page.getByLabel("Consultation source").selectOption("replay");
  await page.getByRole("button", { name: "Close call settings" }).click();
  await expect(page.getByAltText("Illustrative fictional patient portrait, not a live video feed")).toBeVisible();
  await expect(page.getByAltText("Illustrative fictional doctor self-view")).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Start consultation" }),
  ).toBeDisabled();
  await page.getByRole("button", { name: "Demo controls" }).click();
  const links = page.locator(".tools");
  async function participant(role: string, width: number) {
    const ctx = await browser.newContext({
      viewport: { width, height: width < 500 ? 844 : 900 },
      timezoneId: "UTC",
    });
    const tab = await ctx.newPage();
    tab.on("pageerror", (err) => failures.push(err.message));
    await tab.goto(
      (await links
        .getByRole("link", { name: role, exact: true })
        .getAttribute("href"))!,
    );
    return tab;
  }
  page.on("pageerror", (err) => failures.push(err.message));
  const patient = await participant("Patient", 390);
  const pharmacy = await participant("Pharmacy", 1280);
  const ops = await participant("Supply chain", 1440);
  await page.getByRole("button", { name: "Demo controls" }).click();
  await expect(patient.getByText("Waiting for your clinician")).toBeVisible();
  await capture(patient, "patient-waiting");
  await page.getByRole("button", { name: "Hide assistant" }).click();
  await expect(page.getByRole("complementary", { name: "Consultation assistant" })).toBeHidden();
  await page.getByRole("button", { name: "Show assistant" }).click();
  await expect(page.getByRole("complementary", { name: "Consultation assistant" })).toBeVisible();
  await page.getByLabel("Confirm demo patient consent").check();
  await page.getByRole("button", { name: "Start consultation" }).click();
  await expect(page.getByText("Timestamped fixture replay")).toBeVisible();
  await expect(patient.getByText("Consultation in progress")).toBeVisible();
  await page.getByRole("button", { name: "End consultation" }).click();
  const approve = page.getByRole("button", { name: "Approve treatment order" });
  await expect(approve).toBeEnabled({ timeout: 50000 });
  await expect(approve).toBeInViewport();
  await expect(page.getByText("Call ended", { exact: true })).toBeVisible();
  await expect(page.getByLabel("Call controls")).toHaveCount(0);
  await expect(patient.getByText("Your doctor is reviewing treatment")).toBeVisible();
  await expect(page.getByRole("complementary", {name:"Consultation assistant"})).toBeVisible();
  await page.getByRole("button", { name: "Edit treatment" }).first().click();
  await page
    .getByLabel("Treatment instructions")
    .fill("Arrange one synthetic vaccination appointment.");
  await page.getByRole("button", { name: "Close editor" }).click();
  await page.getByRole("button", { name: "View evidence" }).first().click();
  await expect(page.locator(".highlight")).toContainText("ordering");
  await page.locator(".assistant-tabs button").nth(1).click();
  await expect(approve).toBeInViewport();
  await capture(page, "clinician-review");
  await approve.click();
  await expect(patient.getByText("Approved by Dr. Morgan Lee")).toBeVisible();
  await patient
    .getByLabel("Demo pickup location")
    .selectOption("North district");
  await expect(
    patient.getByRole("button", { name: "Select north" }),
  ).toBeVisible();
  await capture(patient, "patient-options");
  await patient.getByRole("button", { name: "Select north" }).click();
  await patient
    .getByRole("button", { name: "Confirm pickup", exact: true })
    .click();
  await expect(
    pharmacy.getByRole("button", { name: "Confirm with pharmacy" }),
  ).toBeVisible();
  await pharmacy.getByRole("button", { name: "Confirm with pharmacy" }).click();
  await expect(
    patient.getByText("Pharmacy confirmed", { exact: true }),
  ).toBeVisible();
  await capture(pharmacy, "pharmacy-operations");
  await pharmacy
    .getByRole("button", { name: "Simulate refrigerator failure" })
    .click();
  await expect(patient.getByText("Pickup disrupted")).toBeVisible();
  await expect(
    patient.getByRole("button", { name: "Select north" }),
  ).toHaveCount(0);
  await patient.setViewportSize({ width: 375, height: 844 });
  await capture(patient, "patient-recovery");
  await expect(ops.getByText("Patient reconfirmation pending")).toBeVisible();
  await capture(ops, "supply-recovery");
  await patient.getByRole("button", { name: "Select central" }).click();
  await patient
    .getByRole("button", { name: "Confirm alternative pickup" })
    .click();
  await expect(ops.getByText("Current pickup · central")).toBeVisible();
  await ops.getByRole("button", { name: "Approve replenishment" }).click();
  await expect(
    ops.getByText("Supplier hold recorded. Receipt pending."),
  ).toBeVisible();
  const approvedVersion = await ops
    .locator("main")
    .getAttribute("data-version");
  await expect(pharmacy.locator("main")).toHaveAttribute(
    "data-version",
    approvedVersion!,
  );
  await pharmacy.getByLabel("Pharmacy location").selectOption("CENTRAL");
  await pharmacy.getByRole("button", { name: "Confirm with pharmacy" }).click();
  await pharmacy.getByRole("button", { name: "Mark ready for pickup" }).click();
  await patient.reload();
  await expect(
    patient.getByText("Ready for pickup", { exact: true }),
  ).toBeVisible();
  await expect(patient.getByText("Simulated pickup window reserved.").first()).toBeVisible();
  await capture(patient, "patient-booked");
  // Inspect persisted effects through a newly loaded role-scoped API projection.
  const stored = await ops.evaluate(() =>
    JSON.parse(sessionStorage.getItem("medlink")!),
  );
  const response = await ops.request.get("/api/workspaces/" + stored.id, {
    headers: { Authorization: "Bearer " + stored.roles.operations },
  });
  const state = await response.json();
  expect(state.reservations.map((r: { status: string }) => r.status)).toEqual([
    "DISRUPTED",
    "CONFIRMED",
  ]);
  expect(state.booking.pharmacy).toBe("CENTRAL");
  expect(state.proposals["L-N-FLU"].status).toBe("Approved");
  expect(state.order.items[0].explicit_instructions).toContain(
    "synthetic vaccination",
  );
  for (const tab of [page, pharmacy, ops]) {
    await tab.setViewportSize({ width: 375, height: 844 });
    await capture(
      tab,
      tab === page
        ? "clinician-mobile"
        : tab === pharmacy
          ? "pharmacy-mobile"
          : "operations-mobile",
    );
  }
  expect(failures).toEqual([]);
  for (const tab of [patient, pharmacy, ops]) await tab.context().close();
});

test("after-call manual selection keeps ambiguous treatment out of the draft", async ({
  page,
}) => {
  await page.goto("/clinician");
  await page.getByRole("button", { name: "Call settings", exact: true }).click();
  await page.getByLabel("Consultation source").selectOption("paste");
  await page.getByRole("button", { name: "Hide assistant" }).click();
  await expect(page.getByRole("complementary", { name: "Consultation assistant" })).toBeHidden();
  await page.getByRole("button", { name: "Show assistant" }).click();
  await expect(page.getByRole("complementary", { name: "Consultation assistant" })).toBeVisible();
  await page.getByLabel("Confirm demo patient consent").check();
  await page.getByRole("button", { name: "Start consultation" }).click();
  await page
    .getByLabel("Speaker-labelled transcript")
    .fill("Clinician: We might discuss Demo Medication A later.");
  await page.getByRole("button", { name: "End consultation" }).click();
  await expect(
    page.getByRole("button", { name: "Add Demo Medication A" }),
  ).toBeVisible({ timeout: 50000 });
  await page.getByRole("button", { name: "Add Demo Medication A" }).click();
  await expect(
    page.getByRole("button", { name: "Approve treatment order" }),
  ).toBeDisabled();
  await page.getByLabel("Quantity", { exact: true }).fill("1");
  await page
    .getByLabel("Treatment instructions")
    .fill("Physician-selected synthetic package.");
  await page.getByRole("button", { name: "Approve treatment order" }).click();
  await expect(page.getByText("Order approved", { exact: true })).toBeVisible();
});
