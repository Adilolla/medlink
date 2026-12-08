import { test, expect, chromium } from "@playwright/test";

test("role-specific webcam streams with synthetic browser media", async ({ baseURL }) => {
  const browser = await chromium.launch({ args:["--use-fake-device-for-media-stream","--use-fake-ui-for-media-stream"] });
  try {
    const dc = await browser.newContext({ permissions:["camera","microphone"] });
    const pc = await browser.newContext({ permissions:["camera","microphone"] });
    const doctor = await dc.newPage(), patient = await pc.newPage();
    await doctor.goto(baseURL + "/demo");
    await doctor.getByRole("button", {name:"Start demo", exact:true}).click();
    const doctorLink = doctor.getByRole("link",{name:"Open Doctor"});
    const patientLink = doctor.getByRole("link",{name:"Open Patient"});
    await expect(doctorLink).toBeVisible();
    const doctorUrl = await doctorLink.getAttribute("href"), patientUrl = await patientLink.getAttribute("href");
    await doctor.goto(doctorUrl!); await patient.goto(patientUrl!);
    await doctor.getByRole("button",{name:"Join with camera and microphone"}).click();
    await expect(doctor.getByLabel("Your camera",{exact:true})).toBeVisible({timeout:15000});
    await patient.getByRole("button",{name:"Join with camera"}).click();
    await expect(patient.getByLabel("Your camera",{exact:true})).toBeVisible();
    await expect(doctor.getByLabel("Live patient camera")).toBeVisible({timeout:30000});
    await expect(patient.getByLabel("Live doctor camera")).toBeVisible({timeout:30000});
    for (const [page, label] of [[doctor, "Live patient camera"], [patient, "Live doctor camera"]] as const) {
      const video = page.getByLabel(label);
      await expect.poll(() => video.evaluate(el => (el as HTMLVideoElement).videoWidth), {timeout:15000}).toBeGreaterThan(0);
    }
    await doctor.getByRole("button",{name:"Turn camera off"}).click();
    await expect(patient.getByLabel("Live doctor camera")).toHaveCount(0,{timeout:30000});
  } finally { await browser.close(); }
});
