import { test, expect, chromium, type Page } from "@playwright/test";

const hardware = process.env.MEDLINK_REAL_MEDIA === "1";

async function mediaState(page: Page, label: string) {
  return page.getByLabel(label, { exact: true }).evaluate((el) => {
    const video = el as HTMLVideoElement;
    const stream = video.srcObject as MediaStream | null;
    return {
      frames: video.getVideoPlaybackQuality().totalVideoFrames,
      muted: video.muted,
      video: stream?.getVideoTracks()[0]?.readyState,
      audio: stream?.getAudioTracks()[0]?.enabled,
    };
  });
}

test("Doctor and Patient exchange video, mute, and release media on end call", async ({ baseURL }) => {
  const browser = await chromium.launch(hardware
    ? { channel: "chrome", headless: false }
    : { args: ["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"] });
  try {
    const dc = await browser.newContext({ permissions: ["camera", "microphone"] });
    const pc = await browser.newContext({ permissions: ["camera", "microphone"] });
    const doctor = await dc.newPage(), patient = await pc.newPage();
    await doctor.goto(baseURL + "/demo");
    await doctor.getByRole("button", { name: "Start demo", exact: true }).click();
    const doctorUrl = await doctor.getByRole("link", { name: "Open Doctor" }).getAttribute("href");
    const patientUrl = await doctor.getByRole("link", { name: "Open Patient" }).getAttribute("href");
    await doctor.goto(doctorUrl!);
    await doctor.getByRole("button", { name: "Join with camera and microphone" }).click();
    await expect(doctor.getByLabel("Your camera", { exact: true })).toBeVisible({ timeout: 20000 });
    await doctor.getByLabel("Confirm demo patient consent").check();
    await doctor.getByRole("button", { name: "Start consultation" }).click();
    await patient.goto(patientUrl!);
    await patient.getByRole("button", { name: "Join with camera", exact: true }).click();

    for (const [page, remote] of [[doctor, "Live patient camera"], [patient, "Live doctor camera"]] as const) {
      for (const label of ["Your camera", remote]) {
        await expect(page.getByLabel(label, { exact: true })).toBeVisible({ timeout: 20000 });
        await expect.poll(async () => (await mediaState(page, label)).frames, { timeout: 15000 }).toBeGreaterThan(2);
        expect((await mediaState(page, label)).video).toBe("live");
      }
      expect(await mediaState(page, "Your camera")).toMatchObject({ muted: true, audio: false });
      await page.getByRole("button", { name: "Unmute microphone", exact: true }).click();
      expect((await mediaState(page, "Your camera")).audio).toBe(true);
      await page.getByRole("button", { name: "Mute microphone", exact: true }).click();
      expect((await mediaState(page, "Your camera")).audio).toBe(false);
    }
    const tracks = await Promise.all([doctor, patient].map(page =>
      page.getByLabel("Your camera", { exact: true }).evaluateHandle(el =>
        ((el as HTMLVideoElement).srcObject as MediaStream).getTracks())));
    await doctor.getByRole("button", { name: "End consultation", exact: true }).click();
    await expect(patient.getByText("Your doctor is reviewing treatment")).toBeVisible();
    await expect(patient.getByRole("button", { name: "Join with camera", exact: true })).toHaveCount(0);
    for (const trackList of tracks) {
      await expect.poll(() => trackList.evaluate(list => list.every(t => t.readyState === "ended"))).toBe(true);
    }
    await doctor.reload();
    await expect(doctor.getByRole("button", { name: "Review treatment", exact: true })).toBeDisabled();
    await doctor.getByLabel("Speaker-labelled transcript").fill("Clinician: I order one package of Demo Medication A.");
    await doctor.getByRole("button", { name: "Review treatment", exact: true }).click();
    await expect(doctor.getByRole("button", { name: "Approve treatment order" })).toBeVisible({ timeout: 45000 });
  } finally {
    await browser.close();
  }
});

test("consented live audio opens clinician review through local Whisper", async ({ baseURL }) => {
  const sample = process.env.MEDLINK_TEST_SPEECH_WAV;
  test.skip(!sample, "Set MEDLINK_TEST_SPEECH_WAV to a synthetic speech WAV to exercise local Whisper.");
  const browser = await chromium.launch({args: [
    "--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream",
    "--use-file-for-fake-audio-capture=" + sample,
  ]});
  try {
    const doctor = await browser.newPage({ permissions: ["camera", "microphone"] });
    const patient = await browser.newPage({ permissions: ["camera", "microphone"] });
    await doctor.goto(baseURL + "/demo");
    await doctor.getByRole("button", {name:"Start demo", exact:true}).click();
    const doctorUrl = await doctor.getByRole("link", {name:"Open Doctor"}).getAttribute("href");
    const patientUrl = await doctor.getByRole("link", {name:"Open Patient"}).getAttribute("href");
    await doctor.goto(doctorUrl!);
    await doctor.getByRole("button", {name:"Join with camera and microphone"}).click();
    await expect(doctor.getByLabel("Your camera", {exact:true})).toBeVisible();
    await doctor.getByLabel("Confirm demo patient consent").check();
    await doctor.getByRole("button", {name:"Start consultation"}).click();
    await patient.goto(patientUrl!);
    await patient.getByRole("button", {name:"Join with camera", exact:true}).click();
    await expect(doctor.getByLabel("Live patient camera")).toBeVisible();
    await expect(doctor.getByText("Recording for local Whisper", {exact:false})).toHaveCount(0);
    await patient.getByRole("button", {name:"Allow local transcription"}).click();
    await expect(doctor.getByText("Recording for local Whisper", {exact:false})).toBeVisible();
    await doctor.getByRole("button", {name:"Unmute microphone", exact:true}).click();
    // Allow the prerecorded synthetic treatment statement to pass through the worklet.
    await doctor.waitForTimeout(9000);
    const result = doctor.waitForResponse(r => r.url().endsWith("/consultation/live-audio"));
    await doctor.getByRole("button", {name:"End consultation", exact:true}).click();
    const response = await result;
    const review = await response.json();
    expect(response.status(), JSON.stringify(review.detail)).toBe(200);
    expect(review.order).toBeNull();
    expect(review.consultation.mode).toBe("live");
    expect(review.consultation.segments.every((s: {speaker:string}) => s.speaker === "Clinician")).toBe(true);
    expect(review.consultation.segments.map((s: {text:string}) => s.text).join(" ")).toMatch(/medication/i);
    await expect(doctor.getByRole("button", {name:"Approve treatment order"})).toBeVisible();
    await expect(patient.getByText("Your doctor is reviewing treatment")).toBeVisible();
    await expect(patient.getByText("Approved by Dr. Morgan Lee")).toHaveCount(0);
  } finally {
    await browser.close();
  }
});
