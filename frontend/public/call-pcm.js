// Capture the two WebRTC roles on separate inputs, with a shared sample clock.
class CallPcm extends AudioWorkletProcessor {
  constructor() {
    super();
    this.remaining = 16000 * 120;
    this.buffer = new Int16Array(4096);
    this.used = 0;
    this.port.onmessage = () => {
      this.flush();
      this.port.postMessage("done");
      this.remaining = 0;
    };
  }

  flush() {
    if (!this.used) return;
    const chunk = this.buffer.slice(0, this.used);
    this.port.postMessage(chunk, [chunk.buffer]);
    this.used = 0;
  }

  process(inputs, outputs) {
    if (!this.remaining) return true;
    const count = Math.min(outputs[0][0].length, this.remaining);
    for (let frame = 0; frame < count; frame++) {
      for (const input of inputs) {
        const sample = input[0]?.[frame] ?? 0;
        this.buffer[this.used++] = Math.round(Math.max(-1, Math.min(1, sample)) * 32767);
      }
      if (this.used === this.buffer.length) this.flush();
    }
    this.remaining -= count;
    if (!this.remaining) {
      this.flush();
      this.port.postMessage("limit");
    }
    return true;
  }
}
registerProcessor("call-pcm", CallPcm);
