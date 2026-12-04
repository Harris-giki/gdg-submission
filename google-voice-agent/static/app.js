// Rahbar browser client for the Gemini Live server: mic -> 16 kHz PCM16 over a WebSocket,
// 24 kHz PCM16 back to the speaker, live captions, and the IRIS automation steps.
const $ = (id) => document.getElementById(id);
let ws, micCtx, micStream, spkCtx, playAt = 0, sessionId = null, poll = null, shotVer = -1;
const playing = new Set();

const setStatus = (s) => ($("status").textContent = s);
const logEvent = (o) => { $("events").textContent = JSON.stringify(o, null, 1) + "\n" + $("events").textContent; };

// ---- captions: merge streaming fragments into the current bubble
let lastWho = null, bubble = null;
function caption(who, text) {
  if (who !== lastWho || !bubble) {
    bubble = document.createElement("p");
    bubble.className = who;
    bubble.innerHTML = `<b>${who === "agent" ? "Rahbar" : "You"}</b><span></span>`;
    $("captions").appendChild(bubble);
    lastWho = who;
  }
  bubble.querySelector("span").textContent += text;
  $("captions").scrollTop = $("captions").scrollHeight;
}

// ---- speaker
function play(buf) {
  const pcm = new Int16Array(buf);
  const f = new Float32Array(pcm.length);
  for (let i = 0; i < pcm.length; i++) f[i] = pcm[i] / 32768;
  const ab = spkCtx.createBuffer(1, f.length, 24000);
  ab.copyToChannel(f, 0);
  const src = spkCtx.createBufferSource();
  src.buffer = ab;
  src.connect(spkCtx.destination);
  playAt = Math.max(playAt, spkCtx.currentTime + 0.03);
  src.start(playAt);
  playAt += ab.duration;
  playing.add(src);
  src.onended = () => playing.delete(src);
}
function stopPlayback() { playing.forEach((s) => { try { s.stop(); } catch {} }); playing.clear(); playAt = 0; }

// ---- mic: downsample to 16 kHz, send ~40 ms chunks
async function startMic() {
  micStream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
  micCtx = new AudioContext();
  await micCtx.audioWorklet.addModule("/static/mic-worklet.js");
  const node = new AudioWorkletNode(micCtx, "mic-tap");
  micCtx.createMediaStreamSource(micStream).connect(node);
  const ratio = micCtx.sampleRate / 16000;
  let pending = [], pos = 0;
  node.port.onmessage = (e) => {
    const x = e.data;
    while (pos < x.length) { pending.push(x[Math.floor(pos)]); pos += ratio; }
    pos -= x.length;
    if (pending.length >= 640 && ws && ws.readyState === 1) {
      const out = new Int16Array(pending.length);
      for (let i = 0; i < pending.length; i++) out[i] = Math.max(-1, Math.min(1, pending[i])) * 0x7fff;
      ws.send(out.buffer);
      pending = [];
    }
  };
}

function stopCall() {
  if (ws && ws.readyState === 1) ws.send(JSON.stringify({ type: "stop" }));
  micStream && micStream.getTracks().forEach((t) => t.stop());
  micCtx && micCtx.close();
  micCtx = micStream = null;
  $("start").disabled = false; $("stop").disabled = true; $("typed").hidden = true;
}

$("start").onclick = async () => {
  $("start").disabled = true;
  spkCtx = spkCtx || new AudioContext({ sampleRate: 24000 });
  await spkCtx.resume();
  try { await startMic(); } catch (e) { setStatus("microphone blocked: " + e.message); $("start").disabled = false; return; }
  ws = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws`);
  ws.binaryType = "arraybuffer";
  ws.onopen = () => { ws.send(JSON.stringify({ type: "start", email: $("email").value })); setStatus("connecting to Gemini…"); };
  ws.onmessage = (e) => {
    if (typeof e.data !== "string") return play(e.data);
    const ev = JSON.parse(e.data);
    switch (ev.type) {
      case "ready": sessionId = ev.sessionId; setStatus(`on call · ${ev.model}`); $("stop").disabled = false; $("typed").hidden = false; break;
      case "caption": caption(ev.who, ev.text); break;
      case "interrupted": stopPlayback(); break;
      case "turn_complete": lastWho = null; break;
      case "tool": logEvent(ev); break;
      case "automation_trigger": $("auto").hidden = false; $("taxData").textContent = JSON.stringify(ev.tax_data, null, 1); logEvent({ type: ev.type }); break;
      case "automation_started": logEvent(ev); startPolling(ev.sessionId); break;
      case "error": logEvent(ev); setStatus("error: " + ev.message); break;
      case "ended": setStatus("call ended"); stopCall(); break;
    }
  };
  ws.onclose = () => { if (!$("start").disabled) return; stopCall(); };
};
$("stop").onclick = stopCall;
$("typed").onsubmit = (e) => { e.preventDefault(); const t = $("typedText").value.trim(); if (t && ws) { ws.send(JSON.stringify({ type: "text", text: t })); caption("user", t); lastWho = null; $("typedText").value = ""; } };

// ---- IRIS automation (via this server's relay to the automation server)
function startPolling(sid) {
  sessionId = sid;
  clearInterval(poll);
  poll = setInterval(async () => {
    const r = await fetch(`/api/automation/state/${sid}?have=${shotVer}`);
    if (!r.ok) return;
    const s = await r.json();
    $("step").textContent = `${s.status} · ${s.progress ?? 0}% · ${s.currentStep ?? ""}`;
    if (s.screenshots && s.screenshots.length) { $("shot").src = s.screenshots[s.screenshots.length - 1]; shotVer = s.screenshotVersion; }
    $("captcha").hidden = !s.captcha;
    if (s.captcha) $("captchaImg").src = s.captcha.image;
    $("review").hidden = s.status !== "awaiting_confirmation";
    if (s.review) $("reviewText").textContent = JSON.stringify(s.review, null, 1);
    if (["completed", "error"].includes(s.status)) { clearInterval(poll); if (s.error) $("step").textContent += " · " + s.error; }
  }, 1500);
}
$("captcha").onsubmit = async (e) => {
  e.preventDefault();
  await fetch(`/api/automation/captcha/${sessionId}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ answer: $("captchaAns").value }) });
  $("captchaAns").value = "";
};
$("review").onclick = async (e) => {
  const d = e.target.dataset.d;
  if (!d) return;
  await fetch(`/api/automation/decision/${sessionId}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ decision: d }) });
};
