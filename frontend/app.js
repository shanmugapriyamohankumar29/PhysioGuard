const BACKEND_URL = "http://localhost:5000";
let stream = null;
let intervalId = null;
let isRunning = false;
let isSending = false;

const video = document.getElementById("webcam");
const canvas = document.getElementById("canvas");
const ctx = canvas.getContext("2d");

async function startSession() {
  try {
    stream = await navigator.mediaDevices.getUserMedia({ 
      video: { width: 640, height: 480, facingMode: "user" } 
    });

    video.srcObject = stream;
    video.style.display = "block";

    await new Promise((resolve) => {
      video.onloadeddata = () => resolve();
    });

    await video.play();

    isRunning = true;
    document.getElementById("start-btn").disabled = true;
    document.getElementById("stop-btn").disabled = false;
    document.getElementById("status-message").textContent = "🟢 Camera is live — analyzing your posture...";
    document.getElementById("status-message").className = "status-live";

    intervalId = setInterval(async () => {
      if (!isRunning || isSending) return;
      isSending = true;
      await captureAndAnalyze();
      isSending = false;
    }, 1000);

  } catch (err) {
    console.error("Camera error:", err);
    alert("Camera error: " + err.message);
  }
}

function stopSession() {
  isRunning = false;
  isSending = false;
  clearInterval(intervalId);
  intervalId = null;

  if (stream) {
    stream.getTracks().forEach(track => track.stop());
    stream = null;
  }

  video.srcObject = null;
  document.getElementById("start-btn").disabled = false;
  document.getElementById("stop-btn").disabled = true;
  document.getElementById("status-message").textContent = "Session stopped.";
  document.getElementById("status-message").className = "status-idle";

  loadHistory();
}

async function captureAndAnalyze() {
  if (!video.srcObject) return;
  if (video.videoWidth === 0) return;

  canvas.width = video.videoWidth;
  canvas.height = video.videoHeight;
  ctx.drawImage(video, 0, 0, canvas.width, canvas.height);

  const imageData = canvas.toDataURL("image/jpeg", 0.7);
  const exercise = document.getElementById("exercise-select").value;

  try {
    const response = await fetch(`${BACKEND_URL}/analyze`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ image: imageData, exercise: exercise })
    });

    if (response.ok) {
      const result = await response.json();
      updateDashboard(result);
    }

  } catch (err) {
    console.warn("Frame skipped:", err.message);
  }
}

function updateDashboard(result) {
  document.getElementById("exercise-name").textContent = result.exercise || "—";

  const acc = result.accuracy || 0;
  document.getElementById("accuracy").textContent = acc + "%";
  document.getElementById("accuracy-bar").style.width = acc + "%";

  const bar = document.getElementById("accuracy-bar");
  if (acc >= 80) bar.style.background = "#1D9E75";
  else if (acc >= 50) bar.style.background = "#BA7517";
  else bar.style.background = "#E24B4A";

  document.getElementById("angle").textContent = (result.angle || 0) + "°";
  document.getElementById("joint-name").textContent = (result.joint || "") + " angle";

  const badge = document.getElementById("status-badge");
  const s = result.status || "—";
  badge.textContent = s === "correct"            ? "✓ Correct"   :
                      s === "incorrect"          ? "✗ Incorrect" :
                      s === "no_person_detected" ? "No person"   : s;
  badge.className = "metric-value status-badge " + s;

  document.getElementById("feedback-message").textContent = result.message || "";
}

async function loadHistory() {
  try {
    const response = await fetch(`${BACKEND_URL}/history`);
    const logs = await response.json();
    const tbody = document.getElementById("history-body");

    if (logs.length === 0) {
      tbody.innerHTML = `<tr><td colspan="5" class="empty-row">No history yet. Start a session!</td></tr>`;
      return;
    }

    tbody.innerHTML = logs.map(log => {
      const time = log.timestamp ? log.timestamp.split("T")[1].substring(0, 8) : "—";
      const rowClass = log.status === "correct" ? "row-correct" : "row-incorrect";
      const statusClass = "status-" + (log.status || "");
      return `
        <tr class="${rowClass}">
          <td>${time}</td>
          <td>${log.exercise_name || "—"}</td>
          <td>${log.accuracy || 0}%</td>
          <td>${log.angle || 0}°</td>
          <td class="${statusClass}">${log.status || "—"}</td>
        </tr>`;
    }).join("");

  } catch (err) {
    console.error("Could not load history:", err);
  }
}

window.onload = loadHistory;