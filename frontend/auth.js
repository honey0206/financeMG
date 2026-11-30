const authMessage = document.querySelector("#authMessage");
const authForms = {
  login: document.querySelector("#loginForm"),
  register: document.querySelector("#registerForm"),
  setup: document.querySelector("#setupForm")
};

function showMessage(message, success=false) {
  authMessage.textContent = message;
  authMessage.className = "auth-message" + (success ? " success" : "");
}

function switchMode(mode) {
  document.querySelectorAll(".auth-tabs button").forEach(button => {
    button.classList.toggle("active", button.dataset.mode === mode);
  });
  Object.entries(authForms).forEach(([name, form]) => {
    form.classList.toggle("hidden", name !== mode);
  });
  showMessage("");
}

document.querySelector(".auth-tabs").addEventListener("click", event => {
  const button = event.target.closest("[data-mode]");
  if (button) switchMode(button.dataset.mode);
});

async function submitForm(form, path, payload, successMessage, redirectOnSuccess) {
  const button = form.querySelector('button[type="submit"]');
  button.disabled = true;
  showMessage("");
  try {
    const response = await fetch(path, {
      method: "POST",
      headers: {"Content-Type":"application/json"},
      body: JSON.stringify(payload)
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.error || "Request failed.");
    if (redirectOnSuccess) {
      window.location.replace("/");
      return;
    }
    switchMode("login");
    showMessage(successMessage || data.message, true);
    authForms.login.elements.email.value = payload.email;
  } catch (error) {
    showMessage(error.message);
  } finally {
    button.disabled = false;
  }
}

authForms.login.addEventListener("submit", event => {
  event.preventDefault();
  const form = event.currentTarget;
  submitForm(form, "/api/auth/login", {
    email: form.elements.email.value.trim(),
    password: form.elements.password.value
  }, "", true);
});

authForms.register.addEventListener("submit", event => {
  event.preventDefault();
  const form = event.currentTarget;
  const password = form.elements.password.value;
  if (password !== form.elements.confirm_password.value) {
    showMessage("Passwords do not match.");
    return;
  }
  submitForm(form, "/api/auth/register", {
    name: form.elements.name.value.trim(),
    email: form.elements.email.value.trim(),
    password
  }, "Account created. You can now sign in.", false);
});

authForms.setup.addEventListener("submit", event => {
  event.preventDefault();
  const form = event.currentTarget;
  const password = form.elements.password.value;
  if (password !== form.elements.confirm_password.value) {
    showMessage("Passwords do not match.");
    return;
  }
  submitForm(form, "/api/auth/setup-existing", {
    email: form.elements.email.value.trim(),
    setup_token: form.elements.setup_token.value,
    password
  }, "", true);
});
