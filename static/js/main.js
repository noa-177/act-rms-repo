/* ============================================================
   ACT-RMS Main JavaScript — Final Version
   American College of Technology Research Management System
   ============================================================ */

'use strict';

document.addEventListener('DOMContentLoaded', function () {

  /* ============================================================
     SIDEBAR TOGGLE
     ============================================================ */
  const sidebar     = document.getElementById('sidebar');
  const toggleBtn   = document.getElementById('sidebar-toggle');
  const overlay     = document.getElementById('sidebar-overlay');
  const mainContent = document.getElementById('main-content');

  function isMobile() { return window.innerWidth <= 768; }

  function openSidebar() {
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
      }
    });
  }

  if (overlay) overlay.addEventListener('click', closeSidebar);

  document.querySelectorAll('.sidebar-link').forEach(function (link) {
    link.addEventListener('click', function () {
      if (isMobile()) closeSidebar();
    });
  });

  window.addEventListener('resize', function () {
    if (!isMobile()) closeSidebar();
  });

  /* ============================================================
     AUTO-DISMISS ALERTS after 6 seconds
     ============================================================ */
  document.querySelectorAll('.alert.alert-dismissible').forEach(function (alert) {
    setTimeout(function () {
      const bsAlert = bootstrap.Alert.getOrCreateInstance(alert);
      if (bsAlert) bsAlert.close();
    }, 6000);
  });

  /* ============================================================
     TOOLTIP INITIALIZATION
     ============================================================ */
  document.querySelectorAll('[data-bs-toggle="tooltip"]').forEach(function (el) {
    new bootstrap.Tooltip(el, { trigger: 'hover' });
  });

  /* ============================================================
     THESIS VIEWER — Block right click + keyboard shortcuts
     ============================================================ */
  const viewer = document.querySelector('.pdf-frame-wrapper');
  if (viewer) {
    viewer.addEventListener('contextmenu', function (e) {
      e.preventDefault();
      return false;
    });

    document.addEventListener('keydown', function (e) {
      const blocked = (
        (e.ctrlKey && e.key === 's') ||
        (e.ctrlKey && e.key === 'p') ||
        (e.ctrlKey && e.shiftKey && e.key === 'S')
      );
      if (blocked) {
        e.preventDefault();
        showToast('Saving and printing are disabled for this document.', 'warning');
        return false;
      }
    });
  }

/* ============================================================
   FILE UPLOAD PREVIEW — Smart validation per input type
   ============================================================ */
document.querySelectorAll('input[type="file"]').forEach(function (fileInput) {
  fileInput.addEventListener('change', function () {
    const file = this.files[0];
    if (!file) return;

    const sizeMB     = (file.size / 1024 / 1024).toFixed(2);
    const ext        = file.name.split('.').pop().toUpperCase();
    const inputName  = this.getAttribute('name') || '';

    // Determine allowed types based on input name
    const isAvatar   = inputName === 'avatar' || inputName === 'photo';
    const allowed    = isAvatar
      ? ['JPG', 'JPEG', 'PNG', 'GIF', 'WEBP']
      : ['PDF', 'DOCX'];
    const maxSizeMB  = isAvatar ? 5 : 50;
    const typeLabel  = isAvatar ? 'JPG, PNG, GIF, WEBP' : 'PDF, DOCX';

    // Find or create preview element
    let preview = this.parentNode.querySelector('.file-preview-info');
    if (!preview) {
      preview    = document.createElement('div');
      preview.className = 'file-preview-info';
      this.parentNode.insertBefore(preview, this.nextSibling);
    }

    // Validate type
    if (!allowed.includes(ext)) {
      preview.className = 'file-preview-info alert alert-danger mt-2 small';
      preview.innerHTML = `<i class="bi bi-exclamation-triangle me-2"></i>
        Invalid file type: <strong>${ext}</strong>. Allowed: ${typeLabel}`;
      this.value = '';
      return;
    }

    // Validate size
    if (parseFloat(sizeMB) > maxSizeMB) {
      preview.className = 'file-preview-info alert alert-danger mt-2 small';
      preview.innerHTML = `<i class="bi bi-exclamation-triangle me-2"></i>
        File too large: <strong>${sizeMB} MB</strong>. Max: ${maxSizeMB} MB`;
      this.value = '';
      return;
    }

    // Show preview for images
    if (isAvatar) {
      const reader = new FileReader();
      reader.onload = function (e) {
        preview.className = 'file-preview-info mt-2';
        preview.innerHTML = `
          <div class="d-flex align-items-center gap-3 p-2 bg-light rounded">
            <img src="${e.target.result}"
                 class="rounded-circle"
                 width="60" height="60"
                 style="object-fit:cover;border:2px solid #e2e8f0">
            <div>
              <div class="fw-semibold small">${file.name}</div>
              <small class="text-muted">${ext} · ${sizeMB} MB</small>
              <div class="badge bg-success ms-2">Ready to upload</div>
            </div>
          </div>`;
      };
      reader.readAsDataURL(file);
    } else {
      preview.className = 'file-preview-info alert alert-success mt-2 small';
      preview.innerHTML = `
        <i class="bi bi-file-earmark-check me-2"></i>
        <strong>${file.name}</strong> — ${ext} · ${sizeMB} MB
        <span class="badge bg-success ms-2">Ready to upload</span>`;
    }
  });
});
  /* ============================================================
     KEYWORD INPUT — Auto-add comma on Enter
     ============================================================ */
  const keywordInput = document.getElementById('keyword-input');
  if (keywordInput) {
    keywordInput.addEventListener('keydown', function (e) {
      if (e.key === 'Enter') {
        e.preventDefault();
        const current = this.value.trimEnd();
        if (current && !current.endsWith(',')) {
          this.value = current + ', ';
        }
      }
    });
  }

  /* ============================================================
     CONFIRM DIALOGS
     ============================================================ */
  document.querySelectorAll('[data-confirm]').forEach(function (el) {
    el.addEventListener('click', function (e) {
      if (!window.confirm(this.dataset.confirm || 'Are you sure?')) {
        e.preventDefault();
      }
    });
  });

  /* ============================================================
     CLICKABLE TABLE ROWS
     ============================================================ */
  document.querySelectorAll('tr[data-href]').forEach(function (row) {
    row.style.cursor = 'pointer';
    row.addEventListener('click', function () {
      window.location.href = this.dataset.href;
    });
  });

  /* ============================================================
     PROGRESS BAR ANIMATION on page load
     ============================================================ */
  document.querySelectorAll('.progress-bar[style]').forEach(function (bar) {
    const width = bar.style.width;
    bar.style.width = '0%';
    setTimeout(function () {
      bar.style.transition = 'width 1s ease';
      bar.style.width = width;
    }, 200);
  });

  /* ============================================================
     COPY TO CLIPBOARD buttons
     ============================================================ */
  document.querySelectorAll('[data-copy]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      const target = document.querySelector(this.dataset.copy);
      if (target) {
        navigator.clipboard.writeText(target.textContent.trim()).then(function () {
          btn.innerHTML = '<i class="bi bi-check-lg"></i>';
          btn.classList.add('btn-success');
          setTimeout(function () {
            btn.innerHTML = '<i class="bi bi-clipboard"></i>';
            btn.classList.remove('btn-success');
          }, 2000);
        });
      }
    });
  });

  /* ============================================================
     DRAG & DROP for file inputs
     ============================================================ */
  document.querySelectorAll('.drop-zone').forEach(function (zone) {
    zone.addEventListener('dragover', function (e) {
      e.preventDefault();
      zone.classList.add('dragover');
    });

    zone.addEventListener('dragleave', function () {
      zone.classList.remove('dragover');
    });

    zone.addEventListener('drop', function (e) {
      e.preventDefault();
      zone.classList.remove('dragover');
      const input = zone.querySelector('input[type="file"]');
      if (input && e.dataTransfer.files.length) {
        input.files = e.dataTransfer.files;
        input.dispatchEvent(new Event('change'));
      }
    });

    zone.addEventListener('click', function () {
      const input = zone.querySelector('input[type="file"]');
      if (input) input.click();
    });
  });

  /* ============================================================
     TOAST helper
     ============================================================ */
  window.showToast = function (message, type = 'info') {
    let container = document.getElementById('toast-container');
    if (!container) {
      container = document.createElement('div');
      container.id = 'toast-container';
      container.style.cssText = `
        position: fixed; top: 80px; right: 20px;
        z-index: 9999; display: flex;
        flex-direction: column; gap: 8px;
      `;
      document.body.appendChild(container);
    }

    const toast = document.createElement('div');
    toast.className = `alert alert-${type} shadow d-flex align-items-center gap-2 mb-0`;
    toast.style.cssText = 'min-width:280px;max-width:380px;animation:slideIn 0.3s ease';
    toast.innerHTML = `
      <i class="bi bi-info-circle-fill"></i>
      <span>${message}</span>
      <button class="btn-close ms-auto" style="font-size:0.7rem"></button>
    `;

    toast.querySelector('.btn-close').addEventListener('click', () => toast.remove());
    container.appendChild(toast);

    setTimeout(function () {
      toast.style.opacity    = '0';
      toast.style.transition = 'opacity 0.3s';
      setTimeout(() => toast.remove(), 300);
    }, 5000);
  };

});

/* ============================================================
   NOTIFICATION BELL — Live count poll every 30s
   ============================================================ */
function updateNotificationBadge() {
  fetch('/notifications/unread-count/')
    .then(r => r.json())
    .then(data => {
      const badge        = document.getElementById('notif-badge');
      const sidebarCount = document.getElementById('sidebar-notif-count');
      const label        = data.count > 99 ? '99+' : data.count;

      if (data.count > 0) {
        if (badge)        { badge.textContent = label;        badge.style.display = 'inline-block'; }
        if (sidebarCount) { sidebarCount.textContent = label; sidebarCount.style.display = 'inline-block'; }
      } else {
        if (badge)        badge.style.display        = 'none';
        if (sidebarCount) sidebarCount.style.display  = 'none';
      }
    })
    .catch(() => {});
}

if (document.getElementById('notification-bell')) {
  updateNotificationBadge();
  setInterval(updateNotificationBadge, 30000);
}

/* ============================================================
   CSS ANIMATIONS
   ============================================================ */
const _style = document.createElement('style');
_style.textContent = `
  @keyframes slideIn {
    from { transform: translateX(100%); opacity: 0; }
    to   { transform: translateX(0);    opacity: 1; }
  }
  @keyframes fadeIn {
    from { opacity: 0; transform: translateY(10px); }
    to   { opacity: 1; transform: translateY(0); }
  }
`;
document.head.appendChild(_style);