/* ============================================================
   ACT-CTRS Main JavaScript
   American College of Technology — Thesis Repository System
   ============================================================ */

'use strict';

/* ============================================================
   SIDEBAR TOGGLE
   ============================================================ */
document.addEventListener('DOMContentLoaded', function () {

  const sidebar        = document.getElementById('sidebar');
  const toggleBtn      = document.getElementById('sidebar-toggle');
  const overlay        = document.getElementById('sidebar-overlay');
  const mainContent    = document.getElementById('main-content');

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

  function isMobile() {
    return window.innerWidth <= 768;
  }

  if (toggleBtn) {
    toggleBtn.addEventListener('click', function () {
      if (isMobile()) {
        sidebar.classList.contains('open') ? closeSidebar() : openSidebar();
      } else {
        // Desktop: collapse/expand
        sidebar.classList.toggle('collapsed');
        if (mainContent) {
          mainContent.classList.toggle('sidebar-collapsed');
        }
      }
    });
  }

  if (overlay) {
    overlay.addEventListener('click', closeSidebar);
  }

  // Close sidebar on mobile when a link is clicked
  document.querySelectorAll('.sidebar-link').forEach(function (link) {
    link.addEventListener('click', function () {
      if (isMobile()) closeSidebar();
    });
  });

  // Handle window resize
  window.addEventListener('resize', function () {
    if (!isMobile()) {
      closeSidebar();
    }
  });

  /* ============================================================
     AUTO-DISMISS ALERTS
     ============================================================ */
  document.querySelectorAll('.alert.alert-dismissible').forEach(function (alert) {
    setTimeout(function () {
      const bsAlert = bootstrap.Alert.getOrCreateInstance(alert);
      if (bsAlert) bsAlert.close();
    }, 5000);
  });

  /* ============================================================
     ACTIVE SIDEBAR LINK HIGHLIGHT
     ============================================================ */
  const currentPath = window.location.pathname;
  document.querySelectorAll('.sidebar-link').forEach(function (link) {
    const href = link.getAttribute('href');
    if (href && href !== '/' && currentPath.startsWith(href)) {
      link.classList.add('active');
    }
  });

  /* ============================================================
     TOOLTIP INITIALIZATION
     ============================================================ */
  const tooltipElements = document.querySelectorAll('[data-bs-toggle="tooltip"]');
  tooltipElements.forEach(function (el) {
    new bootstrap.Tooltip(el, { trigger: 'hover' });
  });

  /* ============================================================
     CLIPBOARD COPY BUTTONS
     ============================================================ */
  document.querySelectorAll('[data-copy]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      const target = document.querySelector(btn.dataset.copy);
      if (target) {
        navigator.clipboard.writeText(target.textContent.trim()).then(function () {
          const original = btn.innerHTML;
          btn.innerHTML = '<i class="bi bi-check-lg"></i>';
          btn.classList.add('btn-success');
          setTimeout(function () {
            btn.innerHTML = original;
            btn.classList.remove('btn-success');
          }, 2000);
        });
      }
    });
  });

  /* ============================================================
     THESIS VIEWER — PREVENT RIGHT CLICK & DOWNLOAD
     ============================================================ */
  const viewer = document.querySelector('.pdf-frame-wrapper');
  if (viewer) {
    viewer.addEventListener('contextmenu', function (e) {
      e.preventDefault();
      return false;
    });

    // Disable keyboard shortcuts for saving
    document.addEventListener('keydown', function (e) {
      const blocked = (
        (e.ctrlKey && e.key === 's') ||   // Ctrl+S (Save)
        (e.ctrlKey && e.key === 'p') ||   // Ctrl+P (Print)
        (e.ctrlKey && e.shiftKey && e.key === 'S')  // Ctrl+Shift+S
      );
      if (blocked && viewer) {
        e.preventDefault();
        showToast('Download and print are disabled for this document.', 'warning');
        return false;
      }
    });
  }

  /* ============================================================
     SEARCH — LIVE CHARACTER COUNTER
     ============================================================ */
  const searchInput = document.getElementById('thesis-search');
  if (searchInput) {
    searchInput.addEventListener('input', function () {
      const val = this.value.trim();
      // Auto-submit after 3+ characters with a short delay
      clearTimeout(this._searchTimer);
      if (val.length >= 3) {
        this._searchTimer = setTimeout(function () {
          const form = searchInput.closest('form');
          if (form) form.submit();
        }, 800);
      }
    });
  }

  /* ============================================================
     KEYWORD INPUT TAG HELPER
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
     FILE UPLOAD PREVIEW
     ============================================================ */
  const fileInput = document.querySelector('input[type="file"]');
  if (fileInput) {
    fileInput.addEventListener('change', function () {
      const file = this.files[0];
      if (!file) return;

      const sizeMB = (file.size / 1024 / 1024).toFixed(2);
      const ext    = file.name.split('.').pop().toUpperCase();
      const allowed = ['PDF', 'DOCX'];

      let existing = document.getElementById('file-preview-info');
      if (!existing) {
        existing = document.createElement('div');
        existing.id = 'file-preview-info';
        fileInput.parentNode.insertBefore(existing, fileInput.nextSibling);
      }

      if (!allowed.includes(ext)) {
        existing.className = 'alert alert-danger mt-2 small';
        existing.innerHTML = `<i class="bi bi-exclamation-triangle me-2"></i>
          Invalid file type: <strong>${ext}</strong>. Only PDF and DOCX are allowed.`;
        this.value = '';
        return;
      }

      if (parseFloat(sizeMB) > 50) {
        existing.className = 'alert alert-danger mt-2 small';
        existing.innerHTML = `<i class="bi bi-exclamation-triangle me-2"></i>
          File too large: <strong>${sizeMB} MB</strong>. Maximum size is 50 MB.`;
        this.value = '';
        return;
      }

      existing.className = 'alert alert-success mt-2 small';
      existing.innerHTML = `
        <i class="bi bi-file-earmark-check me-2"></i>
        <strong>${file.name}</strong> — ${ext} · ${sizeMB} MB
      `;
    });
  }

  /* ============================================================
     TOAST NOTIFICATION HELPER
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
    toast.className = `alert alert-${type} shadow-sm d-flex align-items-center gap-2 mb-0`;
    toast.style.cssText = 'min-width:280px; animation: slideIn 0.3s ease;';
    toast.innerHTML = `
      <i class="bi bi-info-circle-fill"></i>
      <span>${message}</span>
    `;
    container.appendChild(toast);
    setTimeout(function () {
      toast.style.opacity = '0';
      toast.style.transition = 'opacity 0.3s';
      setTimeout(() => toast.remove(), 300);
    }, 4000);
  };

  /* ============================================================
     CONFIRM DIALOGS FOR DESTRUCTIVE ACTIONS
     ============================================================ */
  document.querySelectorAll('[data-confirm]').forEach(function (el) {
    el.addEventListener('click', function (e) {
      const message = this.dataset.confirm || 'Are you sure?';
      if (!window.confirm(message)) {
        e.preventDefault();
      }
    });
  });

  /* ============================================================
     TABLE ROW CLICK — Navigate to linked page
     ============================================================ */
  document.querySelectorAll('tr[data-href]').forEach(function (row) {
    row.style.cursor = 'pointer';
    row.addEventListener('click', function () {
      window.location.href = this.dataset.href;
    });
  });

});

/* ============================================================
   CSS ANIMATION FOR TOAST
   ============================================================ */
const style = document.createElement('style');
style.textContent = `
  @keyframes slideIn {
    from { transform: translateX(100%); opacity: 0; }
    to   { transform: translateX(0);   opacity: 1; }
  }
`;
document.head.appendChild(style);