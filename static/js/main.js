/* ============================================================
   ACT-RMS Main JavaScript — Stormy Morning Theme
   ============================================================ */

'use strict';

document.addEventListener('DOMContentLoaded', function () {

  /* ================================================================
     SIDEBAR TOGGLE — mobile slide-in + desktop icon-rail collapse
     ================================================================ */
  const sidebar     = document.getElementById('sidebar');
  const toggleBtn   = document.getElementById('sidebar-toggle');
  const overlay     = document.getElementById('sidebar-overlay');
  const mainContent = document.getElementById('main-content');

  const isMobile = () => window.innerWidth <= 768;

  function openSidebar()  {
    if (!sidebar) return;
    sidebar.classList.add('open');
    if (overlay) overlay.classList.add('active');
  }

  function closeSidebar() {
    if (!sidebar) return;
    sidebar.classList.remove('open');
    if (overlay) overlay.classList.remove('active');
  }

  if (toggleBtn) {
    toggleBtn.addEventListener('click', function () {
      if (isMobile()) {
        sidebar.classList.contains('open') ? closeSidebar() : openSidebar();
      } else {
        sidebar.classList.toggle('collapsed');
        if (mainContent) mainContent.classList.toggle('sidebar-collapsed');
        // Persist state
        localStorage.setItem('sidebarCollapsed', sidebar.classList.contains('collapsed'));
      }
    });
  }

  // Restore collapse state on page load
  if (sidebar && !isMobile()) {
    if (localStorage.getItem('sidebarCollapsed') === 'true') {
      sidebar.classList.add('collapsed');
      if (mainContent) mainContent.classList.add('sidebar-collapsed');
    }
  }

  if (overlay) overlay.addEventListener('click', closeSidebar);

  document.querySelectorAll('.sidebar-link').forEach(link => {
    link.addEventListener('click', () => { if (isMobile()) closeSidebar(); });
  });

  window.addEventListener('resize', () => { if (!isMobile()) closeSidebar(); });

  /* ================================================================
     AUTO-DISMISS ALERTS after 6 seconds
     ================================================================ */
  document.querySelectorAll('.alert.alert-dismissible').forEach(alert => {
    setTimeout(() => {
      const bsAlert = bootstrap.Alert.getOrCreateInstance(alert);
      if (bsAlert) bsAlert.close();
    }, 6000);
  });

  /* ================================================================
     TOOLTIP INITIALIZATION
     ================================================================ */
  document.querySelectorAll('[data-bs-toggle="tooltip"]').forEach(el => {
    new bootstrap.Tooltip(el, { trigger: 'hover' });
  });

  /* ================================================================
     PDF VIEWER — block right-click and print shortcuts
     ================================================================ */
  const viewer = document.querySelector('.pdf-frame-wrapper');
  if (viewer) {
    viewer.addEventListener('contextmenu', e => e.preventDefault());
    document.addEventListener('keydown', e => {
      if ((e.ctrlKey && e.key === 's') || (e.ctrlKey && e.key === 'p')) {
        e.preventDefault();
        showToast('Saving and printing are disabled for this document.', 'warning');
      }
    });
  }

  /* ================================================================
     FILE UPLOAD PREVIEW — smart per-input-type validation
     ================================================================ */
  document.querySelectorAll('input[type="file"]').forEach(fileInput => {
    fileInput.addEventListener('change', function () {
      const file      = this.files[0];
      if (!file) return;
      const sizeMB    = (file.size / 1024 / 1024).toFixed(2);
      const ext       = file.name.split('.').pop().toUpperCase();
      const inputName = this.getAttribute('name') || '';
      const isAvatar  = inputName === 'avatar' || inputName === 'photo';
      const allowed   = isAvatar ? ['JPG','JPEG','PNG','GIF','WEBP'] : ['PDF','DOCX'];
      const maxMB     = isAvatar ? 5 : 50;
      const typeLabel = isAvatar ? 'JPG, PNG, GIF, WEBP' : 'PDF, DOCX';

      let preview = this.parentNode.querySelector('.file-preview-info');
      if (!preview) {
        preview = document.createElement('div');
        preview.className = 'file-preview-info';
        this.parentNode.insertBefore(preview, this.nextSibling);
      }

      if (!allowed.includes(ext)) {
        preview.className = 'file-preview-info alert alert-danger mt-2 small';
        preview.innerHTML = `<i class="bi bi-exclamation-triangle me-2"></i>Invalid file type: <strong>${ext}</strong>. Allowed: ${typeLabel}`;
        this.value = '';
        return;
      }
      if (parseFloat(sizeMB) > maxMB) {
        preview.className = 'file-preview-info alert alert-danger mt-2 small';
        preview.innerHTML = `<i class="bi bi-exclamation-triangle me-2"></i>File too large: <strong>${sizeMB} MB</strong>. Max: ${maxMB} MB`;
        this.value = '';
        return;
      }

      if (isAvatar) {
        const reader = new FileReader();
        reader.onload = e => {
          preview.className = 'file-preview-info mt-2';
          preview.innerHTML = `
            <div class="d-flex align-items-center gap-3 p-3 rounded-3" style="background:var(--soft-fog)">
              <img src="${e.target.result}" class="rounded-circle" width="56" height="56"
                   style="object-fit:cover;border:2px solid var(--border-color)">
              <div>
                <div class="fw-semibold small">${file.name}</div>
                <small class="text-muted">${ext} · ${sizeMB} MB</small>
                <span class="badge bg-success ms-2">Ready</span>
              </div>
            </div>`;
        };
        reader.readAsDataURL(file);
      } else {
        preview.className = 'file-preview-info alert alert-success mt-2 small';
        preview.innerHTML = `
          <i class="bi bi-file-earmark-check me-2"></i>
          <strong>${file.name}</strong> — ${ext} · ${sizeMB} MB
          <span class="badge bg-success ms-2">Ready</span>`;
      }
    });
  });

  /* ================================================================
     CONFIRM DIALOGS
     ================================================================ */
  document.querySelectorAll('[data-confirm]').forEach(el => {
    el.addEventListener('click', e => {
      if (!window.confirm(el.dataset.confirm || 'Are you sure?')) e.preventDefault();
    });
  });

  /* ================================================================
     CLICKABLE TABLE ROWS
     ================================================================ */
  document.querySelectorAll('tr[data-href]').forEach(row => {
    row.style.cursor = 'pointer';
    row.addEventListener('click', () => window.location.href = row.dataset.href);
  });

  /* ================================================================
     PROGRESS BAR ANIMATION
     ================================================================ */
  document.querySelectorAll('.progress-bar[style]').forEach(bar => {
    const width = bar.style.width;
    bar.style.width = '0%';
    setTimeout(() => { bar.style.transition = 'width 1s ease'; bar.style.width = width; }, 200);
  });

  /* ================================================================
     COPY TO CLIPBOARD
     ================================================================ */
  document.querySelectorAll('[data-copy]').forEach(btn => {
    btn.addEventListener('click', () => {
      const target = document.querySelector(btn.dataset.copy);
      if (target) {
        navigator.clipboard.writeText(target.textContent.trim()).then(() => {
          const orig = btn.innerHTML;
          btn.innerHTML = '<i class="bi bi-check-lg"></i>';
          btn.classList.add('btn-success');
          setTimeout(() => { btn.innerHTML = orig; btn.classList.remove('btn-success'); }, 2000);
        });
      }
    });
  });

  /* ================================================================
     DRAG & DROP file zones
     ================================================================ */
  document.querySelectorAll('.file-upload-zone').forEach(zone => {
    zone.addEventListener('dragover', e => { e.preventDefault(); zone.classList.add('dragover'); });
    zone.addEventListener('dragleave', () => zone.classList.remove('dragover'));
    zone.addEventListener('drop', e => {
      e.preventDefault();
      zone.classList.remove('dragover');
      const input = zone.querySelector('input[type="file"]');
      if (input && e.dataTransfer.files.length) {
        input.files = e.dataTransfer.files;
        input.dispatchEvent(new Event('change'));
      }
    });
    zone.addEventListener('click', () => {
      const input = zone.querySelector('input[type="file"]');
      if (input) input.click();
    });
  });

  /* ================================================================
     TOAST helper
     ================================================================ */
  window.showToast = function (message, type = 'info') {
    let container = document.getElementById('toast-container');
    if (!container) {
      container = document.createElement('div');
      container.id = 'toast-container';
      container.style.cssText = 'position:fixed;top:80px;right:20px;z-index:9999;display:flex;flex-direction:column;gap:8px;';
      document.body.appendChild(container);
    }

    const iconMap = {
      success: 'bi-check-circle-fill',
      danger:  'bi-exclamation-octagon-fill',
      warning: 'bi-exclamation-triangle-fill',
      info:    'bi-info-circle-fill',
    };

    const toast = document.createElement('div');
    toast.className = `alert alert-${type} shadow d-flex align-items-center gap-2 mb-0`;
    toast.style.cssText = 'min-width:280px;max-width:380px;animation:slideIn 0.3s ease;border-radius:10px;';
    toast.innerHTML = `
      <i class="bi ${iconMap[type] || iconMap.info} flex-shrink-0"></i>
      <span class="flex-grow-1">${message}</span>
      <button class="btn-close btn-close-sm" style="font-size:0.7rem"></button>`;
    toast.querySelector('.btn-close').addEventListener('click', () => toast.remove());
    container.appendChild(toast);

    setTimeout(() => {
      toast.style.opacity = '0';
      toast.style.transition = 'opacity 0.3s';
      setTimeout(() => toast.remove(), 300);
    }, 5000);
  };

});

/* ================================================================
   NOTIFICATION BELL — live polling every 30 seconds
   ================================================================ */
function updateNotificationBadge() {
  fetch('/notifications/unread-count/')
    .then(r => r.json())
    .then(data => {
      const badge  = document.getElementById('notif-badge');
      const sbBadge = document.getElementById('sidebar-notif-count');
      const label  = data.count > 99 ? '99+' : data.count;
      if (data.count > 0) {
        if (badge)   { badge.textContent   = label; badge.style.display   = 'inline-block'; }
        if (sbBadge) { sbBadge.textContent = label; sbBadge.style.display = 'inline-block'; }
      } else {
        if (badge)   badge.style.display   = 'none';
        if (sbBadge) sbBadge.style.display = 'none';
      }
    }).catch(() => {});
}

if (document.getElementById('notification-bell')) {
  updateNotificationBadge();
  setInterval(updateNotificationBadge, 30000);
}

/* ================================================================
   CSS ANIMATIONS injected at runtime
   ================================================================ */
const _style = document.createElement('style');
_style.textContent = `
  @keyframes slideIn {
    from { transform: translateX(100%); opacity: 0; }
    to   { transform: translateX(0);    opacity: 1; }
  }
  @keyframes fadeUp {
    from { transform: translateY(15px); opacity: 0; }
    to   { transform: translateY(0);    opacity: 1; }
  }
`;
document.head.appendChild(_style);