/* ============================================================
   Smart Registration — Username Suggestions, Password Strength,
   Password Generator, Student ID Validation, Role-Based Toggle
   ============================================================ */

document.addEventListener('DOMContentLoaded', function () {

  const fullNameInput   = document.getElementById('id_first_name');
  const lastNameInput   = document.getElementById('id_last_name');
  const usernameInput   = document.getElementById('id_username');
  const password1Input  = document.getElementById('id_password1');
  const studentIdInput  = document.getElementById('id_student_id');
  const roleSelect      = document.getElementById('id_role');

  /* ---------------------------------------------------------
     ROLE-BASED STUDENT ID TOGGLE
     --------------------------------------------------------- */
  function findFieldWrapper(field) {
    return (
      field.closest('.col-md-6') ||
      field.closest('.form-group') ||
      field.closest('.mb-3') ||
      field.parentElement
    );
  }

  function toggleStudentIdVisibility() {
    if (!roleSelect || !studentIdInput) {
      console.warn('[registration.js] role select or student_id field not found on this page.');
      return;
    }
    const wrapper = findFieldWrapper(studentIdInput);
    const isStudent = roleSelect.value === 'student';

    if (wrapper) {
      wrapper.style.display = isStudent ? '' : 'none';
    }
    studentIdInput.required = isStudent;
    if (!isStudent) {
      studentIdInput.value = '';
      studentIdInput.classList.remove('is-valid', 'is-invalid');
      const fb = studentIdInput.parentNode.querySelector('.sid-feedback');
      if (fb) fb.innerHTML = '';
    }
  }

  if (roleSelect && studentIdInput) {
    toggleStudentIdVisibility();  // run immediately on page load
    roleSelect.addEventListener('change', toggleStudentIdVisibility);
  }

  /* ---------------------------------------------------------
     USERNAME SUGGESTIONS
     --------------------------------------------------------- */
  function buildSuggestionBox(input) {
    let box = document.getElementById('username-suggestions');
    if (!box) {
      box = document.createElement('div');
      box.id = 'username-suggestions';
      box.className = 'mt-2';
      input.parentNode.appendChild(box);
    }
    return box;
  }

  let usernameTimer;
  function fetchSuggestions() {
    if (!fullNameInput || !lastNameInput || !usernameInput) return;
    const fullName = `${fullNameInput.value} ${lastNameInput.value}`.trim();
    if (fullName.length < 3) return;

    fetch(`/accounts/suggest-username/?full_name=${encodeURIComponent(fullName)}`)
      .then(r => r.json())
      .then(data => {
        const box = buildSuggestionBox(usernameInput);
        if (!data.suggestions || !data.suggestions.length) {
          box.innerHTML = '';
          return;
        }
        box.innerHTML = `
          <small class="text-muted d-block mb-1">Suggested usernames:</small>
          <div class="d-flex gap-2 flex-wrap">
            ${data.suggestions.map(s => `
              <button type="button" class="btn btn-sm btn-outline-primary username-suggestion-btn"
                      data-username="${s}">${s}</button>
            `).join('')}
          </div>`;

        box.querySelectorAll('.username-suggestion-btn').forEach(btn => {
          btn.addEventListener('click', function () {
            usernameInput.value = this.dataset.username;
            checkUsernameAvailability();
          });
        });
      });
  }

  if (fullNameInput) fullNameInput.addEventListener('input', () => {
    clearTimeout(usernameTimer);
    usernameTimer = setTimeout(fetchSuggestions, 500);
  });
  if (lastNameInput) lastNameInput.addEventListener('input', () => {
    clearTimeout(usernameTimer);
    usernameTimer = setTimeout(fetchSuggestions, 500);
  });

  /* ---------------------------------------------------------
     LIVE USERNAME AVAILABILITY CHECK
     --------------------------------------------------------- */
  function checkUsernameAvailability() {
    if (!usernameInput || usernameInput.value.trim().length < 3) return;

    fetch(`/accounts/check-username/?username=${encodeURIComponent(usernameInput.value.trim())}`)
      .then(r => r.json())
      .then(data => {
        let feedback = usernameInput.parentNode.querySelector('.username-feedback');
        if (!feedback) {
          feedback = document.createElement('div');
          feedback.className = 'username-feedback small mt-1';
          usernameInput.parentNode.appendChild(feedback);
        }
        if (data.available) {
          feedback.innerHTML = '<i class="bi bi-check-circle-fill text-success me-1"></i>Username is available';
          usernameInput.classList.remove('is-invalid');
          usernameInput.classList.add('is-valid');
        } else {
          feedback.innerHTML = '<i class="bi bi-x-circle-fill text-danger me-1"></i>Username is already taken';
          usernameInput.classList.remove('is-valid');
          usernameInput.classList.add('is-invalid');
        }
      });
  }

  if (usernameInput) {
    let debounce;
    usernameInput.addEventListener('input', function () {
      clearTimeout(debounce);
      debounce = setTimeout(checkUsernameAvailability, 400);
    });
  }

  /* ---------------------------------------------------------
     STUDENT ID LIVE VALIDATION
     --------------------------------------------------------- */
  if (studentIdInput) {
    let sidTimer;
    studentIdInput.addEventListener('input', function () {
      clearTimeout(sidTimer);
      sidTimer = setTimeout(() => {
        const sid = studentIdInput.value.trim();
        if (!sid) return;

        fetch(`/accounts/check-student-id/?student_id=${encodeURIComponent(sid)}`)
          .then(r => r.json())
          .then(data => {
            let feedback = studentIdInput.parentNode.querySelector('.sid-feedback');
            if (!feedback) {
              feedback = document.createElement('div');
              feedback.className = 'sid-feedback small mt-1';
              studentIdInput.parentNode.appendChild(feedback);
            }
            if (data.valid) {
              feedback.innerHTML = '<i class="bi bi-check-circle-fill text-success me-1"></i>Valid Student ID';
              studentIdInput.classList.remove('is-invalid');
              studentIdInput.classList.add('is-valid');
            } else {
              feedback.innerHTML = `<i class="bi bi-x-circle-fill text-danger me-1"></i>${data.reason}`;
              studentIdInput.classList.remove('is-valid');
              studentIdInput.classList.add('is-invalid');
            }
          });
      }, 500);
    });

    if (!studentIdInput.parentNode.querySelector('.sid-format-hint')) {
      const hint = document.createElement('small');
      hint.className = 'sid-format-hint text-muted d-block mt-1';
      hint.innerHTML = 'Format: <code>NNN/PROGRAM-BX/YYYY</code> e.g. <code>001/BSC-B1/2022</code> — Programs: BSC, MSC, PHD';
      studentIdInput.parentNode.appendChild(hint);
    }
  }

  /* ---------------------------------------------------------
     PASSWORD STRENGTH METER
     --------------------------------------------------------- */
  function calculateStrength(password) {
    let score = 0;
    if (password.length >= 12) score++;
    if (password.length >= 16) score++;
    if (/[a-z]/.test(password)) score++;
    if (/[A-Z]/.test(password)) score++;
    if (/[0-9]/.test(password)) score++;
    if (/[^a-zA-Z0-9]/.test(password)) score++;

    if (score <= 2) return { level: 'Weak',        color: '#ef4444', pct: 25  };
    if (score <= 3) return { level: 'Medium',      color: '#f59e0b', pct: 50  };
    if (score <= 4) return { level: 'Strong',      color: '#10b981', pct: 75  };
    return                 { level: 'Very Strong', color: '#059669', pct: 100 };
  }

  function buildStrengthMeter(input) {
    let wrap = document.getElementById('password-strength-wrap');
    if (!wrap) {
      wrap = document.createElement('div');
      wrap.id = 'password-strength-wrap';
      wrap.className = 'mt-2';
      wrap.innerHTML = `
        <div class="d-flex justify-content-between mb-1">
          <small class="text-muted">Password Strength</small>
          <small id="password-strength-label" class="fw-bold"></small>
        </div>
        <div class="progress" style="height:6px">
          <div id="password-strength-bar" class="progress-bar" style="width:0%"></div>
        </div>
        <ul id="password-requirements" class="list-unstyled small mt-2 mb-0">
          <li data-req="length"><i class="bi bi-circle"></i> At least 12 characters</li>
          <li data-req="upper"><i class="bi bi-circle"></i> One uppercase letter</li>
          <li data-req="lower"><i class="bi bi-circle"></i> One lowercase letter</li>
          <li data-req="number"><i class="bi bi-circle"></i> One number</li>
          <li data-req="special"><i class="bi bi-circle"></i> One special character</li>
        </ul>
      `;
      input.parentNode.appendChild(wrap);
    }
    return wrap;
  }

  function updateRequirementChecklist(password) {
    const checks = {
      length:  password.length >= 12,
      upper:   /[A-Z]/.test(password),
      lower:   /[a-z]/.test(password),
      number:  /[0-9]/.test(password),
      special: /[^a-zA-Z0-9]/.test(password),
    };
    Object.keys(checks).forEach(key => {
      const li = document.querySelector(`#password-requirements li[data-req="${key}"]`);
      if (!li) return;
      const icon = li.querySelector('i');
      if (checks[key]) {
        icon.className = 'bi bi-check-circle-fill text-success';
        li.classList.add('text-success');
      } else {
        icon.className = 'bi bi-circle text-muted';
        li.classList.remove('text-success');
      }
    });
  }

  if (password1Input) {
    buildStrengthMeter(password1Input);

    password1Input.addEventListener('input', function () {
      const password = this.value;
      const bar   = document.getElementById('password-strength-bar');
      const label = document.getElementById('password-strength-label');
      if (!bar || !label) return;

      if (!password) {
        bar.style.width = '0%';
        label.textContent = '';
        return;
      }

      const result = calculateStrength(password);
      bar.style.width = result.pct + '%';
      bar.style.backgroundColor = result.color;
      label.textContent = result.level;
      label.style.color = result.color;

      updateRequirementChecklist(password);
    });

    if (!document.getElementById('generate-password-btn')) {
      const genBtn = document.createElement('button');
      genBtn.type = 'button';
      genBtn.id = 'generate-password-btn';
      genBtn.className = 'btn btn-sm btn-outline-secondary mt-2';
      genBtn.innerHTML = '<i class="bi bi-magic me-1"></i>Generate Strong Password';
      password1Input.parentNode.appendChild(genBtn);

      genBtn.addEventListener('click', function () {
        const generated = generateStrongPassword();
        password1Input.value = generated;
        password1Input.type = 'text';
        password1Input.dispatchEvent(new Event('input'));

        const password2Input = document.getElementById('id_password2') || document.querySelector('input[name="password2"]');
        if (password2Input) {
          password2Input.value = generated;
          password2Input.type = 'text';
        }

        if (window.showToast) {
          showToast(`Generated password: ${generated}`, 'success');
        }
      });
    }
  }

  function generateStrongPassword(length = 16) {
    const upper   = 'ABCDEFGHJKLMNPQRSTUVWXYZ';
    const lower   = 'abcdefghijkmnpqrstuvwxyz';
    const numbers = '23456789';
    const special = '!@#$%^&*()_+-=';
    const all     = upper + lower + numbers + special;

    let password = '';
    password += upper[Math.floor(Math.random() * upper.length)];
    password += lower[Math.floor(Math.random() * lower.length)];
    password += numbers[Math.floor(Math.random() * numbers.length)];
    password += special[Math.floor(Math.random() * special.length)];

    for (let i = password.length; i < length; i++) {
      password += all[Math.floor(Math.random() * all.length)];
    }

    return password.split('').sort(() => Math.random() - 0.5).join('');
  }

});