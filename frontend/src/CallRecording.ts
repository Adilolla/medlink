import { useEffect, useRef, useState } from "react";

function wav(chunks: Int16Array[]): Blob | null {
  const size = chunks.reduce((sum, chunk) => sum + chunk.byteLength, 0);
  if (!size) return null;
  const bytes = new ArrayBuffer(44 + size);
  const view = new DataView(bytes);
  for (const [offset, text] of [[0, "RIFF"], [8, "WAVEfmt "], [36, "data"]] as const) {
    for (let i = 0; i < text.length; i++) view.setUint8(offset + i, text.charCodeAt(i));
  }
  view.setUint32(4, size + 36, true);
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 2, true);
  view.setUint32(24, 16000, true);
  view.setUint32(28, 64000, true);
  view.setUint16(32, 4, true);
  view.setUint16(34, 16, true);
  view.setUint32(40, size, true);
  let offset = 44;
  for (const chunk of chunks) {
    for (const sample of chunk) {
      view.setInt16(offset, sample, true);
      offset += 2;
    }
  }
  return new Blob([bytes], { type: "audio/wav" });
}

class CallRecorder {
  private readonly context = new AudioContext({ sampleRate: 16000 });
  private node?: AudioWorkletNode;
  private sources: MediaStreamAudioSourceNode[] = [];
  private chunks: Int16Array[] = [];
  private closed = false;
  private flushed?: () => void;

  async start(onLimit: () => void) {
    if (this.context.sampleRate !== 16000) throw new Error("Unsupported audio sample rate.");
    await this.context.audioWorklet.addModule("/call-pcm.js");
    if (this.closed) return;
    const node = new AudioWorkletNode(this.context, "call-pcm", {
      numberOfInputs: 2, numberOfOutputs: 1, channelCount: 1, channelCountMode: "explicit",
    });
    this.node = node;
    node.port.onmessage = ({ data }) => {
      if (data === "done") this.flushed?.();
      else if (data === "limit") onLimit();
      else if (data instanceof Int16Array) this.chunks.push(data);
    };
    node.connect(this.context.destination); // The worklet's output is silent.
    await this.context.resume();
  }

  connect(local: MediaStream | null, remote: MediaStream | null) {
    this.sources.forEach(source => source.disconnect());
    this.sources = [];
    const node = this.node;
    if (!node || this.closed || !local || !remote) return;
    [local, remote].forEach((stream, index) => {
      const track = stream?.getAudioTracks()[0];
      if (!track || track.readyState !== "live") return;
      const source = this.context.createMediaStreamSource(new MediaStream([track]));
      source.connect(node, 0, index);
      this.sources.push(source);
    });
  }

  dispose() {
    if (this.closed) return;
    this.closed = true;
    this.sources.forEach(source => source.disconnect());
    this.node?.disconnect();
    this.node?.port.close();
    this.chunks = [];
    void this.context.close();
  }

  async finish() {
    if (this.node) {
      await new Promise<void>(resolve => {
        const timer = setTimeout(resolve, 400);
        this.flushed = () => { clearTimeout(timer); resolve(); };
        this.node!.port.postMessage("stop");
      });
    }
    const result = wav(this.chunks);
    this.dispose();
    return result;
  }
}

export function useCallRecording(enabled: boolean, local: MediaStream | null, remote: MediaStream | null) {
  const recorder = useRef<CallRecorder | null>(null);
  const streams = useRef({local, remote});
  streams.current = {local, remote};
  const [status, setStatus] = useState<"waiting" | "recording" | "limit" | "unavailable">("waiting");
  const ready = !!local?.getAudioTracks().length && !!remote?.getAudioTracks().length;

  useEffect(() => {
    if (!enabled || !ready || recorder.current) return;
    let current: CallRecorder | undefined;
    try {
      current = new CallRecorder();
      recorder.current = current;
      const active = current;
      void active.start(() => setStatus("limit")).then(() => {
        if (recorder.current !== active) return;
        active.connect(streams.current.local, streams.current.remote);
        setStatus("recording");
      }).catch(() => {
        if (recorder.current !== active) return;
        active.dispose();
        recorder.current = null;
        setStatus("unavailable");
      });
    } catch {
      current?.dispose();
      setStatus("unavailable");
    }
  }, [enabled, ready]);
  useEffect(() => {
    if (enabled) recorder.current?.connect(local, remote);
  }, [enabled, local, remote]);
  useEffect(() => () => { recorder.current?.dispose(); recorder.current = null; }, []);

  return {
    status,
    async finish() {
      const active = recorder.current;
      recorder.current = null;
      return active ? active.finish() : null;
    },
  };
}
