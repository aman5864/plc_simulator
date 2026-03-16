/* ===================================================================
   simulation.js – Simulation page real-time updates & process SVG
   =================================================================== */

let simPollingId = null;

/**
 * Get the currently selected session id.
 */
function getSessionId() {
  const sel = document.getElementById('sim-session');
  return sel ? sel.value : null;
}

/**
 * Perform a simulation control action (start/stop/pause/resume/reset).
 */
function simAction(action) {
  const sid = getSessionId();
  if (!sid) { alert('Select a session first'); return; }

  fetch(`/api/simulator/sessions/${sid}/${action}/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': getCookie('csrftoken') },
  })
    .then(r => r.json())
    .then(d => {
      const msg = document.getElementById('sim-status-msg');
      msg.innerHTML = `<span class="text-success"><i class="fas fa-check me-1"></i>${d.status || 'done'}</span>`;

      if (action === 'start' || action === 'resume') startPolling(sid);
      if (action === 'stop' || action === 'reset') stopPolling();
    })
    .catch(() => alert('Action failed'));
}

/**
 * Inject a fault into the running simulation.
 */
function injectFault(faultType, params, scenarioId) {
  const sid = getSessionId();
  if (!sid) { alert('Select a session first'); return; }

  fetch(`/api/simulator/sessions/${sid}/inject/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': getCookie('csrftoken') },
    body: JSON.stringify({
      fault_type: faultType,
      parameters: params || {},
      scenario_id: scenarioId,
    }),
  })
    .then(r => r.json())
    .then(d => {
      const msg = document.getElementById('sim-status-msg');
      msg.innerHTML = `<span class="text-danger"><i class="fas fa-bolt me-1"></i>Injected: ${faultType}</span>`;
    });
}

function clearFault(faultType) {
  const sid = getSessionId();
  if (!sid) return;
  fetch(`/api/simulator/sessions/${sid}/clear-fault/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': getCookie('csrftoken') },
    body: JSON.stringify({ fault_type: faultType }),
  }).then(r => r.json()).then(() => {
    const msg = document.getElementById('sim-status-msg');
    msg.innerHTML = `<span class="text-success"><i class="fas fa-check me-1"></i>Cleared: ${faultType}</span>`;
  });
}

function clearAllFaults() {
  const sid = getSessionId();
  if (!sid) return;
  fetch(`/api/simulator/sessions/${sid}/clear-fault/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': getCookie('csrftoken') },
    body: JSON.stringify({}),
  }).then(() => {
    const msg = document.getElementById('sim-status-msg');
    msg.innerHTML = `<span class="text-success"><i class="fas fa-broom me-1"></i>All faults cleared</span>`;
  });
}

/* ─── Polling ─────────────────────────────────────────────────────── */

function startPolling(sid) {
  stopPolling();
  simPollingId = setInterval(() => fetchState(sid), 500);
}

function stopPolling() {
  if (simPollingId) { clearInterval(simPollingId); simPollingId = null; }
}

function fetchState(sid) {
  fetch(`/api/simulator/sessions/${sid}/state/`)
    .then(r => r.json())
    .then(state => {
      if (!state.cycle_number) return;
      updateLiveKPIs(state);
      updateIOTable(state);
      updateProcessSVG(state);
      updateActiveFaults(state);
      updateProcessStatus(state);
    })
    .catch(() => {});
}

/* ─── UI update helpers ───────────────────────────────────────────── */

function updateLiveKPIs(state) {
  setText('live-cycle', state.cycle_number);
  setText('live-products', state.process?.total_products ?? '—');
  setText('live-rejected', state.process?.total_rejected ?? '—');
  setText('live-speed', (state.process?.conveyor_speed ?? 0).toFixed(1));
  setText('live-faults', (state.active_faults || []).length);
}

function updateIOTable(state) {
  const areas = { ...state.inputs, ...state.outputs, ...state.markers };
  for (const [addr, val] of Object.entries(areas)) {
    const cell = document.getElementById('io-' + addr);
    if (cell) {
      cell.textContent = val ? 'TRUE' : 'FALSE';
      cell.className = 'io-val ' + (val ? 'text-success' : 'text-secondary');
    }
  }
}

function updateProcessSVG(state) {
  // LEDs
  setLed('sensor-led', state.inputs?.['I0.0']);
  setLed('safety-led', state.inputs?.['I0.1'], '#22c55e', '#ef4444');
  setLed('motor-led', state.outputs?.['Q0.0']);
  setLed('fault-led', state.system_fault, '#ef4444', '#94a3b8');

  // Reject arm
  const arm = document.getElementById('reject-arm');
  if (arm) arm.setAttribute('fill', state.outputs?.['Q0.1'] ? '#ef4444' : '#94a3b8');

  // Products
  const g = document.getElementById('products-group');
  if (g && state.process?.products) {
    g.innerHTML = '';
    state.process.products.forEach(p => {
      const x = 80 + (p.position / 1000) * 840;
      const circle = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
      circle.setAttribute('cx', x);
      circle.setAttribute('cy', 130);
      circle.setAttribute('r', 12);
      circle.setAttribute('fill', p.defective ? '#ef4444' : '#3b82f6');
      circle.setAttribute('stroke', '#fff');
      circle.setAttribute('stroke-width', '2');
      g.appendChild(circle);
    });
  }
}

function updateActiveFaults(state) {
  const list = document.getElementById('active-faults-list');
  if (!list) return;
  const faults = state.active_faults || [];
  if (faults.length === 0) {
    list.innerHTML = '<li class="list-group-item text-muted small">None</li>';
  } else {
    list.innerHTML = faults.map(f =>
      `<li class="list-group-item list-group-item-danger small">
        <i class="fas fa-bolt me-1"></i>${f}
      </li>`
    ).join('');
  }
}

function updateProcessStatus(state) {
  const badge = document.getElementById('process-status');
  if (!badge) return;
  if (state.system_fault) {
    badge.className = 'badge bg-danger';
    badge.textContent = 'FAULT';
  } else if (state.system_running) {
    badge.className = 'badge bg-success';
    badge.textContent = 'Running';
  } else {
    badge.className = 'badge bg-secondary';
    badge.textContent = 'Stopped';
  }
}

/* ─── Utility ─────────────────────────────────────────────────────── */
function setLed(id, val, onColor, offColor) {
  const el = document.getElementById(id);
  if (el) el.setAttribute('fill', val ? (onColor || '#22c55e') : (offColor || '#94a3b8'));
}

function setText(id, val) {
  const el = document.getElementById(id);
  if (el) el.textContent = val;
}

/* ─── Auto-poll if session is already selected ────────────────────── */
document.addEventListener('DOMContentLoaded', () => {
  const sel = document.getElementById('sim-session');
  if (sel) {
    sel.addEventListener('change', () => {
      const sid = sel.value;
      if (sid) startPolling(sid); else stopPolling();
    });
  }
});
