let settings;
let events = [];
let keyCount = 0;
let mouseCount = 0;
let lastMouseTime = 0;
let sessionEnded = false;

function record(type, count = 1) {
  events.push({ type: type, t: Date.now(), count: count });
}

function countMouse() {
  const now = Date.now();
  if (now - lastMouseTime > 200) {
    mouseCount += 1;
    lastMouseTime = now;
  }
}

function collectEvents() {
  if (keyCount > 0) record('key_batch', keyCount);
  if (mouseCount > 0) record('mouse_batch', mouseCount);
  keyCount = 0;
  mouseCount = 0;
  const batch = events;
  events = [];
  return batch;
}

async function sendActivityData() {
  if (sessionEnded) return;
  const batch = collectEvents();
  try {
    const response = await fetch(settings.activityUrl, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ events: batch })
    });
    if (response.status === 401) {
      showMessage('Your login has expired. Please log in again.');
      sessionEnded = true;
      window.location.href = '/login';
      return;
    }
    const data = await response.json();
    showLiveStatus(data);
    showMessage('');
  } catch (error) {
    events = batch.concat(events);
    showMessage('Connection problem - data will be sent again automatically.');
  }
}

function showLiveStatus(data) {
  document.getElementById('distractions').textContent = data.distractions;
  if (data.current_focus !== null) {
    const focus = document.getElementById('focus');
    focus.textContent = Math.round(data.current_focus) + '%';
    focus.className = data.current_focus >= 60 ? 'big ok' : 'big warn';
    document.getElementById('bar').style.width = data.current_focus + '%';
  }
}

function showMessage(text) {
  document.getElementById('status').textContent = text;
}

function updateTimer() {
  const start = new Date(settings.startTime.slice(0, 23));
  const seconds = Math.max(0, Math.floor((Date.now() - start) / 1000));
  const two = (n) => String(n).padStart(2, '0');
  document.getElementById('timer').textContent =
    two(Math.floor(seconds / 3600)) + ':' + two(Math.floor(seconds / 60) % 60) + ':' + two(seconds % 60);
}

async function endSession() {
  sessionEnded = true;
  document.getElementById('end').disabled = true;
  showMessage('Generating your report...');
  try {
    const response = await fetch(settings.endUrl, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ events: collectEvents() })
    });
    const data = await response.json();
    window.location.href = data.report_url;
  } catch (error) {
    sessionEnded = false;
    document.getElementById('end').disabled = false;
    showMessage('Could not end the session. Please try again.');
  }
}

function startSession(config) {
  settings = config;
  document.addEventListener('visibilitychange', function () {
    record(document.visibilityState === 'hidden' ? 'visibility_hidden' : 'visibility_visible');
  });
  window.addEventListener('blur', function () { record('window_blur'); });
  window.addEventListener('focus', function () { record('window_focus'); });
  document.addEventListener('keydown', function () { keyCount += 1; });
  document.addEventListener('mousemove', countMouse);
  document.addEventListener('click', countMouse);
  document.addEventListener('wheel', countMouse);
  document.getElementById('end').addEventListener('click', endSession);
  updateTimer();
  setInterval(updateTimer, 1000);
  setInterval(sendActivityData, settings.intervalMs);
}
