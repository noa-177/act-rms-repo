/* ============================================================
   ACT-RMS Smart Registration — Stormy Morning
   Updated for BSC-CS, BSC-BA, MSC-CS, MSC-BA programs
   ============================================================ */

document.addEventListener('DOMContentLoaded', function () {

  const firstNameInput  = document.getElementById('id_first_name');
  const lastNameInput   = document.getElementById('id_last_name');
  const usernameInput   = document.getElementById('id_username');
  const password1Input  = document.getElementById('id_password1');
  const studentIdInput  = document.getElementById('id_student_id');
  const roleSelect      = document.getElementById('id_role');

  /* ----------------------------------------------------------------
     STUDENT ID — Show / Hide based on role
     ---------------------------------------------------------------- */
  function findStudentIdWrapper() {
    if (!studentIdInput) return null;
    return (
      studentIdInput.closest('.col-md-6') ||
      studentIdInput.closest('.form-group') ||
      studentIdInput.closest('.mb-3') ||
      studentIdInput.parentElement
    );
  }

  function updateStudentIdHint() {
    if (!studentIdInput) return;
    const existing = studentIdInput.parentNode.querySelector('.sid-format-hint');
    const hint = existing || document.createElement('small');
    hint.className = 'sid-format-hint form-text text-muted d-block mt-1';

    const program = studentIdInput.value.match(/\/(BSC-CS|BSC-BA|MSC-CS|MSC-BA)/);
    if (program) {
      const examples = {
        'BSC-CS': '001/BSC-CS-B1/2022',
        'BSC-BA': '001/BSC-BA-B1/2022',
        'MSC-CS': '001/MSC-CS-B1/2024',
        'MSC-BA': '001/MSC-BA-B1/2024',
      };
      hint.innerHTML = `Example for <strong>${program[1]}</strong>: <code>${examples[program[1]]}</code>`;
    } else {
      hint.innerHTML = 'Format: <code>NNN/PROGRAM-BX/YYYY</code> — Programs: BSC-CS, BSC-BA, MSC-CS, MSC-BA';
    }
    if (!existing) studentIdInput.parentNode.appendChild(hint);
  }

  function toggleStudentIdVisibility() {
    if (!roleSelect || !studentIdInput) return;
    const wrapper   = findStudentIdWrapper();
    const isStudent = roleSelect.value === 'student';
    if (wrapper) wrapper.style.display = isStudent ? '' : 'none';
    studentIdInput.required = isStudent;
    if (!isStudent) {
      studentIdInput.value = '';
      studentIdInput.classList.remove('is-valid', 'is-invalid');
      const fb = studentIdInput.parentNode.querySelector('.sid-feedback');
      if (fb) fb.innerHTML = '';
    } else {
      updateStudentIdHint();
    }
  }

  if (roleSelect && studentIdInput) {
    toggleStudentIdVisibility();
    roleSelect.addEventListener('change', toggleStudentIdVisibility);
  }

  /* ----------------------------------------------------------------
     USERNAME SUGGESTIONS
     ---------------------------------------------------------------- */
  function buildSuggestionBox() {
    let box = document.getElementById('username-suggestions');
    if (!box) {
      box = document.createElement('div');
      box.id = 'username-suggestions';
      box.className = 'mt-2';
      usernameInput.parentNode.appendChild(box);
    }
    return box;
  }

  let usernameTimer;
  function fetchSuggestions() {
    if (!firstNameInput || !lastNameInput || !usernameInput) return;
    const fullName = `${firstNameInput.value} ${lastNameInput.value}`.trim();
    if (fullName.length < 3) return;

    fetch(`/accounts/suggest-username/?full_name=${encodeURIComponent(fullName)}`)
      .then(r => r.json())
      .then(data => {
        const box = buildSuggestionBox();
        if (!data.suggestions || !data.suggestions.length) { box.innerHTML = ''; return; }
        box.innerHTML = `
          <small class="text-muted d-block mb-1">Suggested usernames:</small>
          <div class="d-flex gap-2 flex-wrap">
            ${data.suggestions.map(s => `
              <button type="button"
                      class="btn btn-sm btn-outline-primary username-suggestion-btn"
                      data-username="${s}">${s}</button>`).join('')}
          </div>`;
        box.querySelectorAll('.username-suggestion-btn').forEach(btn =>
          btn.addEventListener('click', () => {
            usernameInput.value = btn.dataset.username;
            checkUsernameAvailability();
          })
        );
      }).catch(() => {});
  }

  [firstNameInput, lastNameInput].forEach(el => {
    if (el) el.addEventListener('input', () => {
      clearTimeout(usernameTimer);
      usernameTimer = setTimeout(fetchSuggestions, 500);
    });
  });

  /* ----------------------------------------------------------------
     LIVE USERNAME AVAILABILITY
     ---------------------------------------------------------------- */
  function checkUsernameAvailability() {
    if (!usernameInput || usernameInput.value.trim().length < 3) return;
    fetch(`/accounts/check-username/?username=${encodeURIComponent(usernameInput.value.trim())}`)
      .then(r => r.json())
      .then(data => {
        let fb = usernameInput.parentNode.querySelector('.username-feedback');
        if (!fb) {
          fb = document.createElement('div');
          fb.className = 'username-feedback small mt-1';
          usernameInput.parentNode.appendChild(fb);
        }
        if (data.available) {
          fb.innerHTML = '<i class="bi bi-check-circle-fill text-success me-1"></i>Username is available';
          usernameInput.classList.replace('is-invalid', 'is-valid');
          usernameInput.classList.add('is-valid');
        } else {
          fb.innerHTML = '<i class="bi bi-x-circle-fill text-danger me-1"></i>Username is already taken';
          usernameInput.classList.replace('is-valid', 'is-invalid');
          usernameInput.classList.add('is-invalid');
        }
      }).catch(() => {});
  }

  if (usernameInput) {
    let debounce;
    usernameInput.addEventListener('input', () => {
      clearTimeout(debounce);
      debounce = setTimeout(checkUsernameAvailability, 400);
    });
  }

  /* ----------------------------------------------------------------
     STUDENT ID LIVE VALIDATION (updated pattern)
     ---------------------------------------------------------------- */
  const VALID_PROGRAMS = ['BSC-CS', 'BSC-BA', 'MSC-CS', 'MSC-BA'];

  function validateStudentIdLocally(sid) {
    const pattern = /^\d{3}\/(BSC-CS|BSC-BA|MSC-CS|MSC-BA)-B[1-9]\d?\/\d{4}$/;
    if (!pattern.test(sid)) {
      return { valid: false, reason: `Invalid format. Use NNN/PROGRAM-BX/YYYY — Programs: ${VALID_PROGRAMS.join(', ')}` };
    }
    const year = parseInt(sid.split('/')[2], 10);
    const currentYear = new Date().getFullYear();
    if (year < 2015 || year > currentYear + 1) {
      return { valid: false, reason: `Year must be between 2015 and ${currentYear + 1}.` };
    }
    return { valid: true };
  }

  if (studentIdInput) {
    let sidTimer;
    studentIdInput.addEventListener('input', function () {
      clearTimeout(sidTimer);
      sidTimer = setTimeout(() => {
        const sid = this.value.trim();
        if (!sid) return;

        // Local format check first (instant)
        const localCheck = validateStudentIdLocally(sid);
        if (!localCheck.valid) {
          showSidFeedback(false, localCheck.reason);
          return;
        }

        // Server check for duplicates
        fetch(`/accounts/check-student-id/?student_id=${encodeURIComponent(sid)}`)
          .then(r => r.json())
          .then(data => showSidFeedback(data.valid, data.reason))
          .catch(() => {});

        updateStudentIdHint();
      }, 400);
    });
  }

  function showSidFeedback(isValid, reason) {
    if (!studentIdInput) return;
    let fb = studentIdInput.parentNode.querySelector('.sid-feedback');
    if (!fb) {
      fb = document.createElement('div');
      fb.className = 'sid-feedback small mt-1';
      studentIdInput.parentNode.appendChild(fb);
    }
    if (isValid) {
      fb.innerHTML = '<i class="bi bi-check-circle-fill text-success me-1"></i>Valid Student ID';
      studentIdInput.classList.add('is-valid');
      studentIdInput.classList.remove('is-invalid');
    } else {
      fb.innerHTML = `<i class="bi bi-x-circle-fill text-danger me-1"></i>${reason || 'Invalid Student ID'}`;
      studentIdInput.classList.add('is-invalid');
      studentIdInput.classList.remove('is-valid');
    }
  }

  /* ----------------------------------------------------------------
     PASSWORD STRENGTH METER
     ---------------------------------------------------------------- */
  function calculateStrength(pwd) {
    let s = 0;
    if (pwd.length >= 12)          s++;
    if (pwd.length >= 16)          s++;
    if (/[a-z]/.test(pwd))        s++;
    if (/[A-Z]/.test(pwd))        s++;
    if (/[0-9]/.test(pwd))        s++;
    if (/[^a-zA-Z0-9]/.test(pwd)) s++;
    if (s <= 2) return { level: 'Weak',        color: '#C0392B', pct: 25 };
    if (s <= 3) return { level: 'Medium',      color: '#D4A017', pct: 50 };
    if (s <= 4) return { level: 'Strong',      color: '#2E8B57', pct: 75 };
    return           { level: 'Very Strong', color: '#1B5E3B', pct: 100 };
  }

  function buildStrengthMeter(input) {
    let wrap = document.getElementById('password-strength-wrap');
    if (wrap) return wrap;
    wrap = document.createElement('div');
    wrap.id = 'password-strength-wrap';
    wrap.className = 'mt-3';
    wrap.innerHTML = `
      <div class="d-flex justify-content-between align-items-center mb-1">
        <small class="text-muted">Password Strength</small>
        <small id="ps-label" class="fw-semibold"></small>
      </div>
      <div class="progress" style="height:5px">
        <div id="ps-bar" class="progress-bar" style="width:0%;transition:width 0.4s ease"></div>
      </div>
      <ul id="ps-checklist" class="list-unstyled small mt-2 mb-0" style="columns:2;gap:1rem">
        <li data-req="length"><i class="bi bi-circle me-1"></i>12+ characters</li>
        <li data-req="upper"><i class="bi bi-circle me-1"></i>Uppercase</li>
        <li data-req="lower"><i class="bi bi-circle me-1"></i>Lowercase</li>
        <li data-req="number"><i class="bi bi-circle me-1"></i>Number</li>
        <li data-req="special"><i class="bi bi-circle me-1"></i>Special char</li>
      </ul>`;
    input.parentNode.appendChild(wrap);
    return wrap;
  }

  function updateChecklist(pwd) {
    const checks = {
      length:  pwd.length >= 12,
      upper:   /[A-Z]/.test(pwd),
      lower:   /[a-z]/.test(pwd),
      number:  /[0-9]/.test(pwd),
      special: /[^a-zA-Z0-9]/.test(pwd),
    };
    Object.keys(checks).forEach(key => {
      const li   = document.querySelector(`#ps-checklist li[data-req="${key}"]`);
      if (!li) return;
      const icon = li.querySelector('i');
      if (checks[key]) {
        icon.className = 'bi bi-check-circle-fill text-success me-1';
        li.style.color = '#2E8B57';
      } else {
        icon.className = 'bi bi-circle me-1';
        li.style.color = '';
      }
    });
  }

  if (password1Input) {
    buildStrengthMeter(password1Input);
    password1Input.addEventListener('input', function () {
      const pwd   = this.value;
      const bar   = document.getElementById('ps-bar');
      const label = document.getElementById('ps-label');
      if (!pwd) { if (bar) bar.style.width = '0%'; if (label) label.textContent = ''; return; }
      const res = calculateStrength(pwd);
      if (bar)   { bar.style.width = res.pct + '%'; bar.style.background = res.color; }
      if (label) { label.textContent = res.level; label.style.color = res.color; }
      updateChecklist(pwd);
    });

    // Generate button
    if (!document.getElementById('gen-pwd-btn')) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.id   = 'gen-pwd-btn';
      btn.className = 'btn btn-sm btn-outline-secondary mt-2';
      btn.innerHTML = '<i class="bi bi-stars me-1"></i>Generate Strong Password';
      password1Input.parentNode.appendChild(btn);
      btn.addEventListener('click', () => {
        const pwd = generatePassword();
        password1Input.type = 'text';
        password1Input.value = pwd;
        password1Input.dispatchEvent(new Event('input'));
        const p2 = document.getElementById('id_password2');
        if (p2) { p2.type = 'text'; p2.value = pwd; }
        if (window.showToast) showToast(`Password generated: ${pwd}`, 'success');
      });
    }
  }

  function generatePassword(len = 16) {
    const u = 'ABCDEFGHJKLMNPQRSTUVWXYZ';
    const l = 'abcdefghijkmnpqrstuvwxyz';
    const n = '23456789';
    const s = '!@#$%^&*()_+-=';
    const all = u + l + n + s;
    let pwd = u[rnd(u)] + l[rnd(l)] + n[rnd(n)] + s[rnd(s)];
    for (let i = 4; i < len; i++) pwd += all[rnd(all)];
    return pwd.split('').sort(() => Math.random() - 0.5).join('');
  }

  function rnd(str) { return Math.floor(Math.random() * str.length); }

});