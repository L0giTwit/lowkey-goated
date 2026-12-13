/* Screen 1: Authentication (Login, Registration, Verification, Forgot Password, Local Demo Adapter) */

import { api } from "../api/client.js";
import { openSheet, showToast } from "../components/shell.js";
import { state } from "../store/state.js";
import { escapeHtml, icon } from "../utils/format.js";

export function renderAuth(container) {
  let mode = "login"; // login | register | forgot

  const draw = () => {
    container.innerHTML = `
      <div class="auth-split">
        <section class="auth-editorial">
          <div>
            <div style="display:flex;align-items:center;gap:10px;margin-bottom:40px">
              <span class="brand-mark" style="background:var(--accent);color:var(--dark-surface)">${icon("route", 17)}</span>
              <span style="font-size:19px;font-weight:700;letter-spacing:-0.03em">SaathRide</span>
            </div>
            <h1>Same route.<br>Shared journey.</h1>
            <p>
              Coordinate term-break trips to railway stations and airports with verified university students and staff travelling along your corridor.
            </p>
          </div>

          <div class="auth-points">
            <div class="auth-point"><span class="auth-point-dot"></span><span>University email domain verification and campus-only isolation</span></div>
            <div class="auth-point"><span class="auth-point-dot"></span><span>Explainable road-corridor matching and common public pickup voting</span></div>
            <div class="auth-point"><span class="auth-point-dot"></span><span>Digital trip records with zero commercial fares, wallets, or live tracking</span></div>
          </div>
        </section>

        <section class="auth-form-col">
          <div class="auth-card page-enter">
            <div style="margin-bottom:20px">
              <h2 style="margin:0 0 4px;font-size:24px;font-weight:700;letter-spacing:-0.02em">
                ${mode === "login" ? "Sign in to campus account" : mode === "register" ? "Create campus account" : "Reset password"}
              </h2>
              <p class="label-sm" style="margin:0">
                ${mode === "login" ? "Use your verified university email address." : mode === "register" ? "Available to university students and staff." : "Request a reset link through your university identity provider."}
              </p>
            </div>

            ${
              mode !== "forgot"
                ? `<div class="tabs full" style="margin-bottom:20px">
                    <button type="button" class="${mode === "login" ? "active" : ""}" id="tab-login">Sign in</button>
                    <button type="button" class="${mode === "register" ? "active" : ""}" id="tab-register">Register</button>
                  </div>`
                : ""
            }

            <div id="auth-error-banner" class="banner banner-error hidden" style="margin-bottom:16px"></div>

            ${
              mode === "login"
                ? `
              <form id="login-form" class="stack">
                <div class="field">
                  <label for="auth-email">University email</label>
                  <input class="input" id="auth-email" type="email" required autocomplete="email" placeholder="name@campus.ac.in">
                </div>
                <div class="field">
                  <div style="display:flex;justify-content:space-between;align-items:center">
                    <label for="auth-password">Password</label>
                    <button type="button" class="btn-ghost" id="btn-forgot" style="border:0;font-size:12px;padding:2px 4px">Forgot password?</button>
                  </div>
                  <input class="input" id="auth-password" type="password" required autocomplete="current-password" placeholder="Enter your password">
                </div>
                <button type="submit" class="btn btn-accent btn-full" id="auth-submit-btn">
                  <span>Sign in</span>
                  ${icon("arrowRight", 16)}
                </button>
              </form>

              <div class="banner" style="margin-top:20px;display:block">
                <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:8px">
                  <strong style="color:var(--text-primary);font-size:12px">Demo environment shortcuts</strong>
                  <label style="display:flex;align-items:center;gap:6px;font-size:12px;cursor:pointer">
                    <input type="checkbox" id="toggle-sim-mode" ${state.useOfflineMock ? "checked" : ""}>
                    <span>Offline simulator</span>
                  </label>
                </div>
                <div class="chip-group">
                  <button type="button" class="chip" data-demo="student1@campus.ac.in">Student 1</button>
                  <button type="button" class="chip" data-demo="student2@campus.ac.in">Student 2</button>
                  <button type="button" class="chip" data-demo="faculty1@campus.ac.in">Staff</button>
                  <button type="button" class="chip" data-demo="safety.admin@campus.ac.in">Admin</button>
                </div>
              </div>
            `
                : mode === "register"
                  ? `
              <form id="register-form" class="stack">
                <div class="field">
                  <label for="reg-name">Full name</label>
                  <input class="input" id="reg-name" required minlength="2" placeholder="Ananya Sharma">
                </div>
                <div class="field">
                  <label for="reg-email">University email</label>
                  <input class="input" id="reg-email" type="email" required placeholder="ananya@campus.ac.in">
                </div>
                <div class="grid-2">
                  <div class="field">
                    <label for="reg-password">Password</label>
                    <input class="input" id="reg-password" type="password" required minlength="8" placeholder="8+ characters">
                  </div>
                  <div class="field">
                    <label for="reg-role">Campus identity</label>
                    <select class="select" id="reg-role">
                      <option value="STUDENT">Student</option>
                      <option value="STAFF">Staff / Faculty</option>
                    </select>
                  </div>
                </div>
                <div class="field">
                  <label for="reg-affil">Hostel or department (optional)</label>
                  <input class="input" id="reg-affil" placeholder="e.g. Hostel Block A">
                </div>
                <p class="label-sm" style="margin:0">
                  Admin privileges are assigned strictly through verified institutional claims, never via public sign-up.
                </p>
                <button type="submit" class="btn btn-accent btn-full" id="reg-submit-btn">
                  <span>Create verified account</span>
                  ${icon("arrowRight", 16)}
                </button>
              </form>
            `
                  : `
              <div class="stack">
                <div class="field">
                  <label for="forgot-email">University email</label>
                  <input class="input" id="forgot-email" type="email" placeholder="name@campus.ac.in">
                </div>
                <div class="banner banner-info">
                  In Amazon Cognito deployments, password resets are handled through the Cognito Hosted UI / verification code flow. In local/Render demo mode, contact your campus administrator to reset credentials.
                </div>
                <button type="button" class="btn btn-outline btn-full" id="btn-back-login">Back to sign in</button>
              </div>
            `
            }

            <div style="margin-top:16px;padding-top:14px;border-top:1px solid var(--border);display:flex;justify-content:space-between;align-items:center">
              <span class="label-sm">API: <code style="font-size:11px">${escapeHtml(state.apiBase)}</code></span>
              <button type="button" class="btn btn-ghost btn-sm" id="btn-conn-settings">Connection</button>
            </div>
          </div>
        </section>
      </div>
    `;

    const tabLogin = container.querySelector("#tab-login");
    const tabReg = container.querySelector("#tab-register");
    if (tabLogin) tabLogin.onclick = () => { mode = "login"; draw(); };
    if (tabReg) tabReg.onclick = () => { mode = "register"; draw(); };

    const forgotBtn = container.querySelector("#btn-forgot");
    if (forgotBtn) forgotBtn.onclick = () => { mode = "forgot"; draw(); };

    const backBtn = container.querySelector("#btn-back-login");
    if (backBtn) backBtn.onclick = () => { mode = "login"; draw(); };

    const simToggle = container.querySelector("#toggle-sim-mode");
    if (simToggle) {
      simToggle.onchange = () => {
        state.setOfflineMock(simToggle.checked);
        showToast(simToggle.checked ? "Offline simulated adapter enabled" : "Live backend API enabled");
      };
    }

    container.querySelectorAll("[data-demo]").forEach((btn) => {
      btn.onclick = async () => {
        const email = btn.dataset.demo;
        const emailEl = container.querySelector("#auth-email");
        const passEl = container.querySelector("#auth-password");
        if (emailEl && passEl) {
          emailEl.value = email;
          passEl.value = "SaathRideDemo#2026";
          container.querySelector("#login-form").requestSubmit();
        }
      };
    });

    container.querySelector("#btn-conn-settings").onclick = () => {
      openSheet(
        "Backend connection",
        `
        <div class="stack">
          <div class="field">
            <label for="sheet-api-base">API base URL</label>
            <input class="input" id="sheet-api-base" value="${escapeHtml(state.apiBase)}">
          </div>
          <button type="button" class="btn btn-dark btn-full" id="save-api-btn">Save connection</button>
        </div>
        `,
        (bodyEl) => {
          bodyEl.querySelector("#save-api-btn").onclick = () => {
            const val = bodyEl.querySelector("#sheet-api-base").value;
            if (val) {
              state.setApiBase(val);
              showToast("Backend URL updated");
              draw();
            }
          };
        }
      );
    };

    const showErr = (msg) => {
      const b = container.querySelector("#auth-error-banner");
      if (b) {
        b.textContent = msg;
        b.classList.remove("hidden");
      }
    };

    const loginForm = container.querySelector("#login-form");
    if (loginForm) {
      loginForm.onsubmit = async (e) => {
        e.preventDefault();
        const btn = container.querySelector("#auth-submit-btn");
        btn.disabled = true;
        try {
          const res = await api.auth.login({
            university_email: container.querySelector("#auth-email").value.trim(),
            password: container.querySelector("#auth-password").value
          });
          state.setSession(res.access_token, res.user);
          showToast(`Welcome back, ${res.user.full_name}`);
          window.location.hash = "#/dashboard";
        } catch (err) {
          showErr(err.message);
        } finally {
          btn.disabled = false;
        }
      };
    }

    const regForm = container.querySelector("#register-form");
    if (regForm) {
      regForm.onsubmit = async (e) => {
        e.preventDefault();
        const btn = container.querySelector("#reg-submit-btn");
        btn.disabled = true;
        try {
          const res = await api.auth.register({
            full_name: container.querySelector("#reg-name").value.trim(),
            university_email: container.querySelector("#reg-email").value.trim(),
            password: container.querySelector("#reg-password").value,
            role: container.querySelector("#reg-role").value,
            campus_affiliation: container.querySelector("#reg-affil").value.trim() || null
          });
          state.setSession(res.access_token, res.user);
          showToast(`Account created for ${res.user.full_name}`);
          window.location.hash = "#/dashboard";
        } catch (err) {
          showErr(err.message);
        } finally {
          btn.disabled = false;
        }
      };
    }
  };

  draw();
}
