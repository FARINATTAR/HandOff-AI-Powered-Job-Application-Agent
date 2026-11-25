document.addEventListener("DOMContentLoaded", () => {
  // Tab Switching
  const navItems = document.querySelectorAll(".nav-item");
  const tabPanes = document.querySelectorAll(".tab-pane");

  navItems.forEach((item) => {
    item.addEventListener("click", () => {
      navItems.forEach((n) => n.classList.remove("active"));
      tabPanes.forEach((p) => p.classList.remove("active"));

      item.classList.add("active");
      const targetTab = document.getElementById(item.dataset.tab);
      if (targetTab) targetTab.classList.add("active");

      if (item.dataset.tab === "tab-resume") {
        fetchProfile();
      }
      if (item.dataset.tab === "tab-radar") {
        fetchRadarLeads();
      }
      if (item.dataset.tab === "tab-history") {
        fetchHistory();
      }
    });
  });

  // Profile Fetcher
  async function fetchProfile() {
    const preview = document.getElementById("profile-preview");
    try {
      const res = await fetch("/api/resume/profile");
      const data = await res.json();
      if (!data.personal) {
        preview.innerHTML = '<p style="color: var(--text-tertiary);">No resume uploaded yet. Drop a file above to get started.</p>';
        return;
      }
      const p = data.personal;
      preview.innerHTML = `
        <div class="grid-2">
          <div>
            <p class="profile-field-label">Name</p>
            <p class="profile-field-value">${p.first_name} ${p.last_name}</p>
          </div>
          <div>
            <p class="profile-field-label">Email</p>
            <p class="profile-field-value">${p.email}</p>
          </div>
          <div>
            <p class="profile-field-label">Phone</p>
            <p class="profile-field-value">${p.phone || 'N/A'}</p>
          </div>
          <div>
            <p class="profile-field-label">LinkedIn</p>
            <p class="profile-field-value">${p.linkedin ? `<a href="${p.linkedin}" target="_blank" style="color: var(--accent);">${p.linkedin}</a>` : 'N/A'}</p>
          </div>
        </div>
        <div style="margin-top: 20px;">
          <p class="profile-field-label" style="margin-bottom: 8px;">Skills</p>
          <div style="display: flex; flex-wrap: wrap; gap: 6px;">
            ${(data.skills || []).map(s => `<span class="tag tag-accent">${s}</span>`).join('')}
          </div>
        </div>
      `;

      // Populate preferences inputs
      if (document.getElementById("pref-current-ctc")) {
        document.getElementById("pref-current-ctc").value = p.current_ctc || "";
        document.getElementById("pref-expected-ctc").value = p.expected_ctc || "";
        document.getElementById("pref-notice-period").value = p.notice_period || "Immediate";
        document.getElementById("pref-location").value = p.city || p.location || "";
        document.getElementById("pref-company").value = p.current_company || "";
        document.getElementById("pref-experience").value = p.total_experience_years || "";
        if (document.getElementById("pref-work-auth")) {
          document.getElementById("pref-work-auth").value = p.work_authorization || "Yes";
          document.getElementById("pref-sponsorship").value = p.requires_sponsorship || "No";
          document.getElementById("pref-disability").value = p.disability_status || "No";
          document.getElementById("pref-veteran").value = p.veteran_status || "No";
          document.getElementById("pref-relocate").value = p.willing_to_relocate || "Yes";
          document.getElementById("pref-gender").value = p.gender || "Prefer not to say";
          document.getElementById("pref-ai-instructions").value = p.custom_ai_instructions || "";
          document.getElementById("pref-custom-answers").value = (p.custom_answers && Object.keys(p.custom_answers).length > 0)
            ? JSON.stringify(p.custom_answers, null, 2)
            : "";
        }
      }
    } catch (err) {
      preview.innerHTML = `<p style="color: var(--danger);">Failed to load profile: ${err.message}</p>`;
    }
  }

  // Resume Dropzone and Upload
  const dropzone = document.getElementById("dropzone");
  const fileInput = document.getElementById("file-input");
  const uploadStatus = document.getElementById("upload-status");

  dropzone.addEventListener("click", () => fileInput.click());
  dropzone.addEventListener("dragover", (e) => {
    e.preventDefault();
    dropzone.classList.add("dragover");
  });
  dropzone.addEventListener("dragleave", () => dropzone.classList.remove("dragover"));
  dropzone.addEventListener("drop", (e) => {
    e.preventDefault();
    dropzone.classList.remove("dragover");
    if (e.dataTransfer.files.length > 0) {
      uploadFile(e.dataTransfer.files[0]);
    }
  });

  fileInput.addEventListener("change", (e) => {
    if (e.target.files.length > 0) {
      uploadFile(e.target.files[0]);
    }
  });

  async function uploadFile(file) {
    uploadStatus.innerHTML = `<span style="color: var(--accent);">Uploading ${file.name}...</span>`;
    const formData = new FormData();
    formData.append("file", file);

    try {
      const res = await fetch("/api/resume/upload", {
        method: "POST",
        body: formData,
      });
      const result = await res.json();
      if (result.success) {
        uploadStatus.innerHTML = `<span style="color: var(--success);">Parsed resume for ${result.name}</span>`;
        fetchProfile();
      } else {
        uploadStatus.innerHTML = `<span style="color: var(--danger);">Error: ${result.error}</span>`;
      }
    } catch (err) {
      uploadStatus.innerHTML = `<span style="color: var(--danger);">Upload failed: ${err.message}</span>`;
    }
  }

  // Single Apply Agent Execution
  const btnStartAgent = document.getElementById("btn-start-agent");
  const applyConsole = document.getElementById("apply-console");
  const reviewCard = document.getElementById("review-card");
  const reviewContent = document.getElementById("review-content");
  const agentSpinner = document.getElementById("agent-spinner");

  let currentJobSession = null;

  btnStartAgent.addEventListener("click", async () => {
    const jobUrl = document.getElementById("input-job-url").value.trim();
    const jobDesc = document.getElementById("input-job-desc").value.trim();

    if (!jobUrl) {
      alert("Please enter a valid job URL.");
      return;
    }

    const checkShowBrowser = document.getElementById("check-show-browser");
    const isHeadless = checkShowBrowser ? !checkShowBrowser.checked : false;

    applyConsole.innerText = `[agent] Starting application for: ${jobUrl}\n`;
    reviewCard.style.display = "none";
    agentSpinner.style.display = "inline";
    btnStartAgent.disabled = true;

    try {
      const res = await fetch("/api/apply/start", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url: jobUrl, job_description: jobDesc, headless: isHeadless }),
      });
      const data = await res.json();
      agentSpinner.style.display = "none";
      btnStartAgent.disabled = false;

      if (!data.success) {
        applyConsole.innerText += `[agent] Error: ${data.error}\n`;
        return;
      }

      currentJobSession = data;
      applyConsole.innerText += `[agent] Filled ${data.filled_fields.length} fields from resume.\n`;
      applyConsole.innerText += `[agent] Generated answers for ${Object.keys(data.generated_answers).length} questions.\n`;
      applyConsole.innerText += `[agent] Waiting for your review.\n`;

      // Render Review Card
      reviewCard.style.display = "block";
      reviewContent.innerHTML = `
        <p style="font-size: 14px; margin-bottom: 12px;"><strong>Page:</strong> ${data.page_title}</p>
        <div style="margin-bottom: 16px;">
          <h4 class="card-title" style="margin-bottom: 8px;">Filled Fields</h4>
          ${data.filled_fields.map(f => `
            <div class="field-row">
              <span class="field-key">${f.label || f.field_name}</span>
              <span class="field-val">${f.value_filled}</span>
            </div>
          `).join('')}
        </div>
        ${Object.keys(data.generated_answers).length > 0 ? `
          <div>
            <h4 class="card-title" style="margin-bottom: 8px;">Generated Answers</h4>
            ${Object.entries(data.generated_answers).map(([k, v]) => `
              <div class="ai-answer-block">
                <p class="ai-answer-label">${k}</p>
                <p>${v}</p>
              </div>
            `).join('')}
          </div>
        ` : ''}
      `;
    } catch (err) {
      agentSpinner.style.display = "none";
      btnStartAgent.disabled = false;
      applyConsole.innerText += `[agent] Failed: ${err.message}\n`;
    }
  });

  // Review Actions
  const btnApprove = document.getElementById("btn-approve");
  btnApprove.addEventListener("click", async () => {
    if (!currentJobSession) return;
    btnApprove.disabled = true;
    applyConsole.innerText += `[agent] Submitting application in browser...\n`;
    try {
      const res = await fetch("/api/apply/submit", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: currentJobSession.session_id }),
      });
      const data = await res.json();
      reviewCard.style.display = "none";
      if (data.success) {
        applyConsole.innerText += `[agent] Submission result: ${data.status || 'submitted successfully'}\n`;
      } else {
        applyConsole.innerText += `[agent] Submission notice: ${data.error || data.detail || 'completed'}\n`;
      }
      currentJobSession = null;
    } catch (err) {
      applyConsole.innerText += `[agent] Submit error: ${err.message}\n`;
    } finally {
      btnApprove.disabled = false;
    }
  });

  const btnKeepOpen = document.getElementById("btn-keep-open");
  if (btnKeepOpen) {
    btnKeepOpen.addEventListener("click", () => {
      applyConsole.innerText += `[agent] Browser window kept open on your desktop! You can inspect, edit, or submit manually.\n`;
    });
  }

  const btnCloseBrowser = document.getElementById("btn-close-browser");
  if (btnCloseBrowser) {
    btnCloseBrowser.addEventListener("click", async () => {
      if (currentJobSession) {
        try {
          await fetch("/api/apply/close", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ session_id: currentJobSession.session_id }),
          });
        } catch (err) {
          console.error(err);
        }
      }
      reviewCard.style.display = "none";
      applyConsole.innerText += `[agent] Browser window closed.\n`;
    });
  }

  // Batch Applications Runner
  const btnStartBatch = document.getElementById("btn-start-batch");
  const batchSummaryContent = document.getElementById("batch-summary-content");

  btnStartBatch.addEventListener("click", async () => {
    const rawUrls = document.getElementById("batch-urls-input").value;
    const urls = rawUrls.split("\n").map(u => u.trim()).filter(u => u && !u.startsWith("#"));

    if (urls.length === 0) {
      alert("Please enter at least one job URL.");
      return;
    }

    btnStartBatch.disabled = true;
    batchSummaryContent.innerHTML = `<span class="spinner-text">Processing ${urls.length} URLs...</span>`;

    try {
      const res = await fetch("/api/batch/start", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ urls: urls }),
      });
      const summary = await res.json();
      btnStartBatch.disabled = false;

      batchSummaryContent.innerHTML = `
        <div class="stat-cards">
          <div class="stat-card">
            <p class="stat-label">Total</p>
            <p class="stat-value">${summary.total}</p>
          </div>
          <div class="stat-card">
            <p class="stat-label">Submitted</p>
            <p class="stat-value" style="color: var(--success);">${summary.submitted}</p>
          </div>
          <div class="stat-card">
            <p class="stat-label">Skipped</p>
            <p class="stat-value" style="color: var(--warning);">${summary.skipped}</p>
          </div>
          <div class="stat-card">
            <p class="stat-label">Failed</p>
            <p class="stat-value" style="color: var(--danger);">${summary.failed}</p>
          </div>
        </div>
      `;
    } catch (err) {
      btnStartBatch.disabled = false;
      batchSummaryContent.innerHTML = `<span style="color: var(--danger);">Batch error: ${err.message}</span>`;
    }
  });

  // Test Runner
  const btnRunTests = document.getElementById("btn-run-tests");
  const testResultsBox = document.getElementById("test-results-box");

  btnRunTests.addEventListener("click", async () => {
    btnRunTests.disabled = true;
    testResultsBox.style.display = "block";
    testResultsBox.innerText = "[test] Running test suite...\n";

    try {
      const res = await fetch("/api/test/run", { method: "POST" });
      const data = await res.json();
      btnRunTests.disabled = false;
      testResultsBox.innerText = data.output;
    } catch (err) {
      btnRunTests.disabled = false;
      testResultsBox.innerText += `[test] Error: ${err.message}\n`;
    }
  });

  // History Fetcher & Clear
  async function fetchHistory() {
    const container = document.getElementById("history-container");
    try {
      const res = await fetch("/api/history");
      const records = await res.json();
      if (!records || records.length === 0) {
        container.innerHTML = '<p style="color: var(--text-tertiary);">No applications recorded yet.</p>';
        return;
      }
      container.innerHTML = `
        <div style="display: flex; flex-direction: column; gap: 10px;">
          ${records.map(r => {
            const statusClass = r.status === 'submitted' ? 'tag-success' : (r.status === 'skipped' ? 'tag-warning' : 'tag-danger');
            return `
              <div style="border: 1px solid var(--border); border-radius: 6px; padding: 12px 14px; background: var(--bg);">
                <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px;">
                  <div>
                    <span style="font-weight: 600; font-size: 14px;">${r.company}</span>
                    <span style="color: var(--text-tertiary); font-size: 13px; margin-left: 6px;">${r.role}</span>
                  </div>
                  <span class="tag ${statusClass}">${r.status}</span>
                </div>
                <div style="display: flex; justify-content: space-between; align-items: center; font-size: 12px; color: var(--text-tertiary);">
                  <span>${r.timestamp}</span>
                  <span>Filled: ${r.fields_filled_count} | AI Answers: ${r.ai_answers_count}</span>
                  <a href="${r.job_url}" target="_blank" style="color: var(--accent); text-decoration: none;">View Job</a>
                </div>
              </div>
            `;
          }).join('')}
        </div>
      `;
    } catch (err) {
      container.innerHTML = `<p style="color: var(--danger);">Failed to load history: ${err.message}</p>`;
    }
  }

  const btnClearHistory = document.getElementById("btn-clear-history");
  if (btnClearHistory) {
    btnClearHistory.addEventListener("click", async () => {
      if (confirm("Clear all application history?")) {
        await fetch("/api/history", { method: "DELETE" });
        fetchHistory();
      }
    });
  }

  // Application Preferences Saver
  const btnSavePrefs = document.getElementById("btn-save-prefs");
  const prefsStatus = document.getElementById("prefs-status");
  if (btnSavePrefs) {
    btnSavePrefs.addEventListener("click", async () => {
      prefsStatus.innerHTML = '<span style="color: var(--accent);">Saving preferences...</span>';
      let parsedCustomAnswers = {};
      const customAnswersRaw = document.getElementById("pref-custom-answers") ? document.getElementById("pref-custom-answers").value.trim() : "";
      if (customAnswersRaw) {
        try {
          parsedCustomAnswers = JSON.parse(customAnswersRaw);
        } catch (e) {
          prefsStatus.innerHTML = '<span style="color: var(--danger);">Invalid JSON in Custom Q&A Overrides!</span>';
          return;
        }
      }

      const payload = {
        current_ctc: document.getElementById("pref-current-ctc").value.trim(),
        expected_ctc: document.getElementById("pref-expected-ctc").value.trim(),
        notice_period: document.getElementById("pref-notice-period").value.trim(),
        location: document.getElementById("pref-location").value.trim(),
        city: document.getElementById("pref-location").value.trim(),
        current_company: document.getElementById("pref-company").value.trim(),
        total_experience_years: document.getElementById("pref-experience").value.trim(),
        work_authorization: document.getElementById("pref-work-auth") ? document.getElementById("pref-work-auth").value : "Yes",
        requires_sponsorship: document.getElementById("pref-sponsorship") ? document.getElementById("pref-sponsorship").value : "No",
        disability_status: document.getElementById("pref-disability") ? document.getElementById("pref-disability").value : "No",
        veteran_status: document.getElementById("pref-veteran") ? document.getElementById("pref-veteran").value : "No",
        willing_to_relocate: document.getElementById("pref-relocate") ? document.getElementById("pref-relocate").value : "Yes",
        gender: document.getElementById("pref-gender") ? document.getElementById("pref-gender").value : "Prefer not to say",
        custom_ai_instructions: document.getElementById("pref-ai-instructions") ? document.getElementById("pref-ai-instructions").value.trim() : "",
        custom_answers: parsedCustomAnswers,
      };
      try {
        const res = await fetch("/api/resume/update", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        const data = await res.json();
        if (data.success) {
          prefsStatus.innerHTML = '<span style="color: var(--success);">Preferences saved!</span>';
        } else {
          prefsStatus.innerHTML = `<span style="color: var(--danger);">Error: ${data.error}</span>`;
        }
      } catch (err) {
        prefsStatus.innerHTML = `<span style="color: var(--danger);">Failed: ${err.message}</span>`;
      }
    });
  }

  // ─────────────────────────────────────────────
  // LinkedIn Saved Posts Radar
  // ─────────────────────────────────────────────
  const radarLeadsContainer = document.getElementById("radar-leads-container");
  const btnScanRadar = document.getElementById("btn-scan-radar");
  const radarSpinner = document.getElementById("radar-spinner");
  const btnClearLeads = document.getElementById("btn-clear-leads");
  const emailDraftCard = document.getElementById("email-draft-card");
  const draftRecipient = document.getElementById("draft-recipient");
  const draftSubject = document.getElementById("draft-subject");
  const draftBody = document.getElementById("draft-body");
  const btnCopyEmail = document.getElementById("btn-copy-email");
  const btnOpenMailto = document.getElementById("btn-open-mailto");
  const btnCloseEmailDraft = document.getElementById("btn-close-email-draft");

  async function fetchRadarLeads() {
    if (!radarLeadsContainer) return;
    try {
      const res = await fetch("/api/linkedin/leads");
      const leads = await res.json();
      if (!Array.isArray(leads) || leads.length === 0) {
        radarLeadsContainer.innerHTML = '<p style="color: var(--text-tertiary);">No leads scanned yet. Click "Scan Saved Posts" to fetch hiring posts.</p>';
        return;
      }

      radarLeadsContainer.innerHTML = `
        <div style="margin-bottom: 12px; font-size: 13px; color: var(--text-secondary);">
          Showing <strong>${leads.length}</strong> extracted job leads from your saved posts.
        </div>
        ${leads.map((l) => {
          let badgeClass = "badge-ats";
          let badgeLabel = "ATS Link";
          if (l.lead_type === "email") {
            badgeClass = "badge-email";
            badgeLabel = "Recruiter Email";
          } else if (l.lead_type === "form") {
            badgeClass = "badge-form";
            badgeLabel = "Application Form";
          } else if (l.lead_type === "external_link") {
            badgeClass = "badge-ats";
            badgeLabel = "Careers Link";
          }

          const hasAtsOrForm = l.application_links && l.application_links.length > 0;
          const hasEmail = l.emails && l.emails.length > 0;
          const targetUrl = hasAtsOrForm ? l.application_links[0] : "";

          return `
            <div class="lead-card" id="lead-${l.id}">
              <div class="lead-header">
                <div>
                  <div class="lead-author">${escapeHtml(l.author || 'Recruiter')}</div>
                  ${l.author_headline ? `<div class="lead-headline">${escapeHtml(l.author_headline)}</div>` : ''}
                </div>
                <span class="tag ${badgeClass}">${badgeLabel}</span>
              </div>
              <div class="lead-meta">
                <span class="lead-role">${escapeHtml(l.role || 'Software Engineer')}</span>
                <span style="color: var(--text-tertiary);">•</span>
                <span class="lead-company">${escapeHtml(l.company || 'Hiring Company')}</span>
              </div>
              <div class="lead-text">${escapeHtml(l.post_text || '')}</div>
              <div class="lead-actions">
                ${hasAtsOrForm ? `
                  <button class="btn btn-primary btn-apply-lead" data-url="${escapeHtml(targetUrl)}" style="font-size: 12.5px; padding: 6px 12px;">
                    Apply with HandOff
                  </button>
                  <a href="${escapeHtml(targetUrl)}" target="_blank" class="btn btn-secondary" style="font-size: 12.5px; padding: 6px 12px; text-decoration: none;">
                    Open Portal
                  </a>
                ` : ''}
                ${hasEmail ? `
                  <button class="btn btn-secondary btn-draft-email" data-id="${l.id}" style="font-size: 12.5px; padding: 6px 12px;">
                    Draft Cold Email (${escapeHtml(l.emails[0])})
                  </button>
                ` : ''}
                ${l.post_url ? `
                  <a href="${escapeHtml(l.post_url)}" target="_blank" style="font-size: 12.5px; color: var(--accent); margin-left: auto; text-decoration: none;">
                    Original Post ↗
                  </a>
                ` : ''}
              </div>
            </div>
          `;
        }).join('')}
      `;

      // Attach handlers to dynamically generated buttons
      document.querySelectorAll(".btn-apply-lead").forEach((btn) => {
        btn.addEventListener("click", () => {
          const url = btn.dataset.url;
          // Switch to Apply Tab and populate input
          const applyTabNav = document.querySelector('[data-tab="tab-apply"]');
          if (applyTabNav) applyTabNav.click();
          const inputUrl = document.getElementById("input-job-url");
          if (inputUrl) {
            inputUrl.value = url;
            inputUrl.focus();
          }
        });
      });

      document.querySelectorAll(".btn-draft-email").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const leadId = btn.dataset.id;
          btn.textContent = "Drafting...";
          try {
            const draftRes = await fetch("/api/linkedin/draft-email", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ lead_id: leadId }),
            });
            const draftData = await draftRes.json();
            if (draftData.success) {
              draftRecipient.value = draftData.recipient;
              draftSubject.value = draftData.subject;
              draftBody.value = draftData.body;
              btnOpenMailto.href = `mailto:${encodeURIComponent(draftData.recipient)}?subject=${encodeURIComponent(draftData.subject)}&body=${encodeURIComponent(draftData.body)}`;
              emailDraftCard.style.display = "block";
              emailDraftCard.scrollIntoView({ behavior: "smooth" });
            }
          } catch (err) {
            alert(`Error drafting email: ${err.message}`);
          } finally {
            btn.textContent = "Draft Cold Email";
          }
        });
      });

    } catch (err) {
      radarLeadsContainer.innerHTML = `<p style="color: var(--danger);">Failed to load radar leads: ${err.message}</p>`;
    }
  }

  if (btnScanRadar) {
    btnScanRadar.addEventListener("click", async () => {
      const limitInput = document.getElementById("radar-limit-input");
      const showBrowserCheck = document.getElementById("check-radar-show-browser");
      const limit = limitInput ? parseInt(limitInput.value, 10) || 15 : 15;
      const headless = showBrowserCheck ? !showBrowserCheck.checked : false;

      btnScanRadar.disabled = true;
      if (radarSpinner) radarSpinner.style.display = "inline";

      try {
        const res = await fetch("/api/linkedin/scan", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ limit: limit, headless: headless }),
        });
        const data = await res.json();
        if (data.status === "needs_login") {
          alert(`LinkedIn Authentication Notice:\n${data.message}`);
        } else if (data.status === "success") {
          alert(`Scan complete! Found ${data.total} job leads.`);
          fetchRadarLeads();
        } else {
          alert(`Scan notice: ${data.message}`);
          fetchRadarLeads();
        }
      } catch (err) {
        alert(`Failed to scan saved posts: ${err.message}`);
      } finally {
        btnScanRadar.disabled = false;
        if (radarSpinner) radarSpinner.style.display = "none";
      }
    });
  }

  if (btnClearLeads) {
    btnClearLeads.addEventListener("click", async () => {
      if (confirm("Clear all scanned LinkedIn leads?")) {
        await fetch("/api/linkedin/leads", { method: "DELETE" });
        fetchRadarLeads();
      }
    });
  }

  if (btnCloseEmailDraft) {
    btnCloseEmailDraft.addEventListener("click", () => {
      emailDraftCard.style.display = "none";
    });
  }

  if (btnCopyEmail) {
    btnCopyEmail.addEventListener("click", () => {
      const fullText = `Subject: ${draftSubject.value}\n\n${draftBody.value}`;
      navigator.clipboard.writeText(fullText).then(() => {
        const orig = btnCopyEmail.textContent;
        btnCopyEmail.textContent = "Copied!";
        setTimeout(() => { btnCopyEmail.textContent = orig; }, 2000);
      });
    });
  }

  function escapeHtml(text) {
    if (!text) return "";
    return String(text)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }
});
