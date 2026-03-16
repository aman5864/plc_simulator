/* ===================================================================
   dashboard.js – shared utilities & global status polling
   =================================================================== */

/**
 * Read a Django CSRF cookie.
 */
function getCookie(name) {
  const v = document.cookie.match('(^|;)\\s*' + name + '\\s*=\\s*([^;]+)');
  return v ? v.pop() : '';
}

/**
 * Poll the global dashboard summary and update top-bar badges.
 */
function pollGlobalStatus() {
  fetch('/api/simulator/dashboard-summary/')
    .then(r => r.json())
    .then(d => {
      const statusBadge = document.getElementById('global-status-badge');
      const alarmBadge  = document.getElementById('global-alarm-badge');
      const alarmCount  = document.getElementById('alarm-count');

      if (d.running_sessions > 0) {
        statusBadge.className = 'badge bg-success';
        statusBadge.innerHTML = '<i class="fas fa-circle me-1"></i> Running (' + d.running_sessions + ')';
      } else {
        statusBadge.className = 'badge bg-secondary';
        statusBadge.innerHTML = '<i class="fas fa-circle me-1"></i> Idle';
      }

      if (d.active_alarms > 0) {
        alarmBadge.classList.remove('d-none');
        alarmCount.textContent = d.active_alarms;
      } else {
        alarmBadge.classList.add('d-none');
      }
    })
    .catch(() => {});
}

// Start global polling every 3 seconds
document.addEventListener('DOMContentLoaded', () => {
  pollGlobalStatus();
  setInterval(pollGlobalStatus, 3000);
});
