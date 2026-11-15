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
  document.getElementById("btn-approve").addEventListener("click", async () => {
    if (!currentJobSession) return;
    applyConsole.innerText += `[agent] Submitting application in browser...\n`;
    try {
      const res = await fetch("/api/apply/submit", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: currentJobSession.session_id }),
      });
      const data = await res.json();
      reviewCard.style.display = "none";
      applyConsole.innerText += `[agent] Submission result: ${data.status}\n`;
    } catch (err) {
      applyConsole.innerText += `[agent] Submit error: ${err.message}\n`;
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
      const payload = {
        current_ctc: document.getElementById("pref-current-ctc").value.trim(),
        expected_ctc: document.getElementById("pref-expected-ctc").value.trim(),
        notice_period: document.getElementById("pref-notice-period").value.trim(),
        location: document.getElementById("pref-location").value.trim(),
        city: document.getElementById("pref-location").value.trim(),
        current_company: document.getElementById("pref-company").value.trim(),
        total_experience_years: document.getElementById("pref-experience").value.trim(),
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
});
