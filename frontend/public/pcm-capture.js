class MedLinkPCM extends AudioWorkletProcessor {
  process(inputs) {
    const channel = inputs[0]?.[0];
    if (channel?.length) this.port.postMessage(channel.slice());
    // Output buffers remain zero, so the capture never echoes the call.
    return true;
  }
}
registerProcessor('medlink-pcm', MedLinkPCM);
