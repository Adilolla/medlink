// Short, explicitly requested local demo clips. Never mix speakers or persist audio.
export function pcmWav(samples: Float32Array, sampleRate = 16000): Blob {
  const bytes = new ArrayBuffer(44 + samples.length * 2);
  const view = new DataView(bytes);
  const tag = (offset: number, value: string) => {
    for (let i = 0; i < value.length; i++) view.setUint8(offset + i, value.charCodeAt(i));
  };
  tag(0, "RIFF"); view.setUint32(4, bytes.byteLength - 8, true);
  tag(8, "WAVE"); tag(12, "fmt "); view.setUint32(16, 16, true);
  view.setUint16(20, 1, true); view.setUint16(22, 1, true);
  view.setUint32(24, sampleRate, true); view.setUint32(28, sampleRate * 2, true);
  view.setUint16(32, 2, true); view.setUint16(34, 16, true);
  tag(36, "data"); view.setUint32(40, samples.length * 2, true);
  for (let i = 0; i < samples.length; i++) {
    const x = Math.max(-1, Math.min(1, samples[i]));
    view.setInt16(44 + i * 2, x < 0 ? x * 32768 : x * 32767, true);
  }
  return new Blob([bytes], { type: "audio/wav" });
}

// Captures the selected WebRTC audio track only, for up to 10 seconds.
// AudioWorklet is local; no third-party speech service is used.
export async function captureSpeech(stream: MediaStream, signal: AbortSignal, seconds = 10): Promise<File> {
  const tracks = stream.getAudioTracks().filter(t => t.readyState === "live" && t.enabled);
  if (!tracks.length) throw new Error("Unmute the selected speaker first.");
  const context = new AudioContext({ sampleRate: 16000 });
  let source: MediaStreamAudioSourceNode | undefined;
  let processor: AudioWorkletNode | undefined;
  let timer: ReturnType<typeof setTimeout> | undefined;
  let onAbort: (() => void) | undefined;
  try {
    if (context.sampleRate !== 16000 || !context.audioWorklet) throw new Error("Local capture is unavailable in this browser; use typed notes.");
    await context.resume();
    await context.audioWorklet.addModule("/pcm-capture.js");
    if (signal.aborted) throw new DOMException("Capture cancelled", "AbortError");
    source = context.createMediaStreamSource(new MediaStream(tracks));
    processor = new AudioWorkletNode(context, "medlink-pcm", { numberOfInputs: 1, numberOfOutputs: 1, outputChannelCount: [1] });
    const samples = new Float32Array(Math.round(16000 * seconds));
    let count = 0;
    await new Promise<void>((resolve, reject) => {
      const finish = () => resolve();
      onAbort = () => reject(new DOMException("Capture cancelled", "AbortError"));
      signal.addEventListener("abort", onAbort, { once: true });
      if (signal.aborted) { onAbort(); return; }
      processor!.port.onmessage = (event: MessageEvent<Float32Array>) => {
        const data = event.data.subarray(0, samples.length - count);
        samples.set(data, count); count += data.length;
        if (count >= samples.length) finish();
      };
      source!.connect(processor!);
      processor!.connect(context.destination); // The worklet emits silence, not playback.
      timer = setTimeout(finish, seconds * 1000 + 1000);
    });
    if (count < 1600 || !samples.subarray(0, count).some(x => Math.abs(x) > 0.003)) {
      throw new Error("No audible speech captured. Check the microphone and try again.");
    }
    return new File([pcmWav(samples.subarray(0, count))], "demo-speech.wav", { type: "audio/wav" });
  } finally {
    clearTimeout(timer);
    if (onAbort) signal.removeEventListener("abort", onAbort);
    if (processor) { processor.port.onmessage = null; processor.disconnect(); }
    source?.disconnect();
    await context.close();
  }
}
