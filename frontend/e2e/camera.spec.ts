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
    await doctor.getByLabel("Confirm demo patient consent").check();
    await doctor.getByRole("button",{name:"Start consultation"}).click();
    await patient.getByRole("button",{name:"Join with camera"}).click();
    await expect(doctor.getByLabel("Your camera",{exact:true})).toBeVisible();
    await expect(patient.getByLabel("Your camera",{exact:true})).toBeVisible();
    await expect(doctor.getByLabel("Live patient camera")).toBeVisible({timeout:30000});
    await expect(patient.getByLabel("Live doctor camera")).toBeVisible({timeout:30000});
    await doctor.getByRole("button",{name:"Unmute microphone"}).click();
    await expect(doctor.getByRole("button",{name:"Mute microphone"})).toBeVisible();
    await patient.getByRole("button",{name:"Unmute microphone"}).click();
    await expect(patient.getByRole("button",{name:"Mute microphone"})).toBeVisible();
    await doctor.getByLabel("Speaker-labelled transcript").fill("Clinician: We might discuss Demo Medication A later.");
    await doctor.getByRole("button",{name:"End consultation"}).click();
    await expect(patient.getByLabel("Live doctor camera")).toHaveCount(0,{timeout:30000});
    await expect(doctor.getByRole("button",{name:"Add Demo Medication A"})).toBeVisible({timeout:50000});
  } finally { await browser.close(); }
});
