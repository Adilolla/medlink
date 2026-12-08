import { useCallback, useEffect, useRef, useState } from "react";
import { Bundle, callSignal } from "./api";

export function StreamVideo({ stream, muted = false, className, label }: { stream: MediaStream; muted?: boolean; className?: string; label: string }) {
  const ref = useRef<HTMLVideoElement>(null);
  useEffect(() => { const el = ref.current; if (el) { el.srcObject = stream; void el.play().catch(() => {}); } return () => { if (el) el.srcObject = null; }; }, [stream]);
  return <video ref={ref} autoPlay playsInline muted={muted} className={className} aria-label={label}/>;
}

// Explicit opt-in. The local demo uses direct WebRTC with no external ICE service.
export function useCallMedia(bundle: Bundle, role: "clinician" | "patient", ended: boolean) {
  const [local, setLocal] = useState<MediaStream | null>(null);
  const [remote, setRemote] = useState<MediaStream | null>(null);
  const [status, setStatus] = useState("Camera off");
  const [error, setError] = useState("");
  const [starting, setStarting] = useState(false);
  const [mic, setMic] = useState(false);
  const streamRef = useRef<MediaStream | null>(null);
  const stopped = useRef(false);
  const mounted = useRef(true);
  const stop = useCallback(() => {
    stopped.current = true;
    streamRef.current?.getTracks().forEach(t => t.stop());
    streamRef.current = null;
    setLocal(null); setRemote(null); setMic(false); setStatus("Camera off");
  }, []);
  useEffect(() => { mounted.current = true; return () => { mounted.current = false; stopped.current = true; streamRef.current?.getTracks().forEach(t => t.stop()); streamRef.current = null; }; }, []);
  useEffect(() => { if (ended) stop(); }, [ended, stop]);
  async function start() {
    if (starting || local || ended) return false;
    if (!navigator.mediaDevices?.getUserMedia || !window.RTCPeerConnection) { setError("Camera calls require a supported browser on localhost or HTTPS."); return false; }
    stopped.current = false; setStarting(true); setError("");
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: { width: { ideal: 1280 }, height: { ideal: 720 } }, audio: true });
      if (stopped.current || !mounted.current) { stream.getTracks().forEach(t => t.stop()); return false; }
      // Microphone is initially muted; the user can explicitly unmute it.
      stream.getAudioTracks().forEach(t => { t.enabled = false; });
      streamRef.current = stream; setLocal(stream); setStatus("Waiting for other participant"); return true;
    } catch (e) { setError("Could not open camera/microphone: " + (e as Error).message); return false; }
    finally { setStarting(false); }
  }
  function toggleMic() { if (!local) return; const next = !mic; local.getAudioTracks().forEach(t => { t.enabled = next; }); setMic(next); }
  useEffect(() => {
    if (!local || ended) return;
    const client = crypto.randomUUID();
    const abort = new AbortController();
    let active = true, peerId: string | null = null, pc: RTCPeerConnection | null = null;
    let pending: RTCIceCandidateInit[] = [];
    let timer: ReturnType<typeof setTimeout>;
    let outbox: {kind: string; target: string; payload: string}[] = [];
    const queue = (kind: string, target: string, payload: unknown) => outbox.push({kind, target, payload: JSON.stringify(payload)});
    function connect(id: string | null) {
      pc?.close(); pc = null; peerId = id; pending = []; outbox = []; setRemote(null);
      setStatus(id ? "Connecting…" : "Waiting for other participant");
      if (!id) return;
      const connection = new RTCPeerConnection({ iceServers: [] }); pc = connection;
      local!.getTracks().forEach(t => connection.addTrack(t, local!));
      connection.ontrack = e => { if (active && pc === connection) setRemote(new MediaStream(e.streams[0]?.getTracks() ?? [e.track])); };
      connection.onicecandidate = e => { if (active && pc === connection && e.candidate) queue("ice", id, e.candidate.toJSON()); };
      connection.onconnectionstatechange = () => { if (active && pc === connection) { setStatus(connection.connectionState === "connected" ? "Connected" : connection.connectionState === "failed" ? "Connection failed — rejoin camera" : connection.connectionState === "disconnected" ? "Connection interrupted" : "Connecting…"); } };
    }
    async function poll() {
      try {
        const reply = await callSignal(bundle, role, client, undefined, abort.signal);
        if (!active) return;
        if (role === "patient" && peerId && !reply.peer) { stop(); return; }
        if (reply.peer !== peerId) {
          connect(reply.peer);
          if (role === "clinician" && pc && peerId) { const offer = await pc.createOffer(); await pc.setLocalDescription(offer); queue("offer", peerId, offer); }
        }
        for (const msg of reply.messages) {
          if (!active || !pc || msg.from !== peerId) continue;
          if (msg.kind === "ice") {
            const ice = JSON.parse(msg.payload) as RTCIceCandidateInit;
            if (pc.remoteDescription) await pc.addIceCandidate(ice); else pending.push(ice);
          } else if ((msg.kind === "offer" && role === "patient") || (msg.kind === "answer" && role === "clinician")) {
            await pc.setRemoteDescription(JSON.parse(msg.payload) as RTCSessionDescriptionInit);
            for (const ice of pending) await pc.addIceCandidate(ice); pending = [];
            if (msg.kind === "offer") { const answer = await pc.createAnswer(); await pc.setLocalDescription(answer); queue("answer", msg.from, answer); }
          }
        }
        while (active && outbox.length) { const msg = outbox.shift()!; await callSignal(bundle, role, client, msg, abort.signal); }
      } catch (e) { if (active) { setStatus("Call connection interrupted — retrying"); if ((e as Error).message.includes("consultation has ended")) { stop(); return; } } }
      if (active) timer = setTimeout(poll, 500);
    }
    void poll();
    return () => { active = false; clearTimeout(timer); abort.abort(); pc?.close(); void callSignal(bundle, role, client, {kind:"leave", target:peerId ?? client,payload:""}).catch(() => {}); };
  }, [bundle, role, local, ended, stop]);
  return {local, remote, status, error, starting, mic, toggleMic, start, stop};
}
