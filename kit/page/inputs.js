const $ = id => document.getElementById(id);
const preview = $("camera-preview");
const status = $("live-input-status");
const canvas = document.createElement("canvas");
canvas.width = 48;
canvas.height = 36;
const pixels = canvas.getContext("2d", {willReadFrequently: true});
const cameraButton = $("camera-input");
const microphoneButton = $("microphone-input");

let camera = null;
let microphone = null;
let audio = null;
let analyser = null;
let samples = null;
let previousFrame = null;
let previousTime = -1;
let motion = 0;
let frameAt = 0;
let startedSending = false;
let sending = false;

const normalize = (value, floor, ceiling) => Math.max(0, Math.min(1, (value - floor) / (ceiling - floor)));

function cameraMotion() {
  if (preview.readyState < 2 || preview.currentTime === previousTime) {
    return performance.now() - frameAt < 250 ? motion : 0;
  }
  frameAt = performance.now();
  previousTime = preview.currentTime;
  pixels.drawImage(preview, 0, 0, canvas.width, canvas.height);
  const rgba = pixels.getImageData(0, 0, canvas.width, canvas.height).data;
  const frame = new Uint8Array(rgba.length / 4);
  let difference = 0;
  for (let i = 0; i < frame.length; i++) {
    const offset = i * 4;
    frame[i] = (rgba[offset] * 3 + rgba[offset + 1] * 6 + rgba[offset + 2]) / 10;
    if (previousFrame) difference += Math.abs(frame[i] - previousFrame[i]);
  }
  motion = previousFrame ? normalize(difference / frame.length, 2, 20) : 0;
  previousFrame = frame;
  return motion;
}

function microphoneLevel() {
  analyser.getFloatTimeDomainData(samples);
  let power = 0;
  let sum = 0;
  for (const sample of samples) {
    power += sample * sample;
    sum += sample;
  }
  const variance = Math.max(0, power / samples.length - (sum / samples.length) ** 2);
  return normalize(Math.sqrt(variance), .008, .15);
}

function stopCamera() {
  camera?.getTracks().forEach(track => track.stop());
  camera = null;
  previousFrame = null;
  previousTime = -1;
  motion = 0;
  preview.srcObject = null;
  preview.hidden = true;
  $("motion-meter").value = 0;
}

function stopMicrophone() {
  microphone?.getTracks().forEach(track => track.stop());
  microphone = null;
  analyser = null;
  if (audio && audio.state !== "closed") audio.close().catch(() => {});
  audio = null;
  $("sound-meter").value = 0;
}

function showButtons() {
  cameraButton.textContent = camera ? "Disable camera" : "Enable camera";
  microphoneButton.textContent = microphone ? "Disable microphone" : "Enable microphone";
  cameraButton.setAttribute("aria-pressed", String(!!camera));
  microphoneButton.setAttribute("aria-pressed", String(!!microphone));
}

async function sendLevels() {
  if (sending || (!camera && !microphone && !startedSending)) return;
  sending = true;
  try {
    const motion = camera ? cameraMotion() : null;
    const sound = analyser ? microphoneLevel() : null;
    $("motion-meter").value = motion ?? 0;
    $("sound-meter").value = sound ?? 0;
    const response = await fetch("/inputs", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({motion, sound}),
      signal: AbortSignal.timeout(1500),
    });
    if (!response.ok) {
      status.textContent = response.status === 404
        ? "Restart the local studio to connect camera and microphone inputs."
        : "The studio rejected these input levels.";
      return;
    }
    startedSending = motion !== null || sound !== null;
    if (status.dataset.connectionError) {
      delete status.dataset.connectionError;
      status.textContent = "Live inputs connected.";
    }
  } catch {
    status.dataset.connectionError = "true";
    status.textContent = "Could not send input levels to the local studio.";
  } finally {
    sending = false;
  }
}

function monitor(button, name, isActive, start, stop) {
  button.addEventListener("click", async () => {
    button.disabled = true;
    try {
      if (isActive()) {
        stop();
        status.textContent = `${name} disabled.`;
      } else {
        const track = await start();
        track.addEventListener("ended", () => {
          stop();
          showButtons();
          status.textContent = `${name} disconnected.`;
          sendLevels();
        }, {once: true});
        status.textContent = `${name} enabled.`;
      }
    } catch (error) {
      stop();
      status.textContent = error.name === "NotAllowedError"
        ? `Allow ${name.toLowerCase()} access in your browser, then try again.`
        : `Could not start the ${name.toLowerCase()}. Check that it is available to this browser.`;
    } finally {
      showButtons();
      button.disabled = false;
      sendLevels();
    }
  });
}

monitor(cameraButton, "Camera", () => camera, async () => {
  camera = await navigator.mediaDevices.getUserMedia({video: {width: {ideal: 320}, height: {ideal: 180}}});
  preview.srcObject = camera;
  await preview.play();
  preview.hidden = false;
  return camera.getVideoTracks()[0];
}, stopCamera);

monitor(microphoneButton, "Microphone", () => microphone, async () => {
  audio = new AudioContext();
  const resumed = audio.resume();
  resumed.catch(() => {});
  microphone = await navigator.mediaDevices.getUserMedia({audio: true});
  await resumed;
  analyser = audio.createAnalyser();
  analyser.fftSize = 1024;
  samples = new Float32Array(analyser.fftSize);
  audio.createMediaStreamSource(microphone).connect(analyser);
  return microphone.getAudioTracks()[0];
}, stopMicrophone);

$("use-live-inputs").addEventListener("click", () => {
  const command = $("description");
  command.value = "React to camera motion and microphone loudness";
  command.dispatchEvent(new Event("input"));
  $("behavior-command").requestSubmit();
});

setInterval(sendLevels, 100);
window.addEventListener("pagehide", () => {
  stopCamera();
  stopMicrophone();
  showButtons();
});
