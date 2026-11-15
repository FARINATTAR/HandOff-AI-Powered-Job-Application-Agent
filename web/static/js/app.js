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
    });
  });

  // Profile Fetcher
  async function fetchProfile() {
    const preview = document.getElementById("profile-preview");
    try {
      const res = await fetch("/api/resume/profile");
      const data = await res.json();
      if (!data.personal) {
        preview.innerHTML = "<p style='color: var(--text-muted);'>No resume uploaded yet. Drop a PDF/DOCX file above!</p>";
        return;
      }
      const p = data.personal;
      preview.innerHTML = `
        <div class="grid-2">
          <div>
            <p style="font-size: 13px; color: var(--text-muted);">Candidate Name</p>
            <p style="font-size: 16px; font-weight: 600;">${p.first_name} ${p.last_name}</p>
          </div>
          <div>
            <p style="font-size: 13px; color: var(--text-muted);">Email Address</p>
            <p style="font-size: 15px;">${p.email}</p>
          </div>
          <div>
            <p style="font-size: 13px; color: var(--text-muted);">Phone Number</p>
            <p style="font-size: 15px;">${p.phone || 'N/A'}</p>
          </div>
          <div>
            <p style="font-size: 13px; color: var(--text-muted);">LinkedIn</p>
            <p style="font-size: 14px;">${p.linkedin ? `<a href="${p.linkedin}" target="_blank" style="color: #818cf8;">Profile</a>` : 'N/A'}</p>
          </div>
        </div>
        <div style="margin-top: 20px;">
          <p style="font-size: 13px; color: var(--text-muted); margin-bottom: 8px;">Detected Skills</p>
          <div style="display: flex; flex-wrap: wrap; gap: 6px;">
            ${(data.skills || []).map(s => `<span class="badge badge-info">${s}</span>`).join('')}
          </div>
        </div>
      `;
    } catch (err) {
      preview.innerHTML = `<p style="color: var(--danger);">Failed to load profile: ${err.message}</p>`;
    }
  }

  // Resume Dropzone & Upload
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
    uploadStatus.innerHTML = `<span style="color: var(--accent-primary);">Uploading & parsing ${file.name}...</span>`;
    const formData = new FormData();
    formData.append("file", file);

    try {
      const res = await fetch("/api/resume/upload", {
        method: "POST",
        body: formData,
      });
      const result = await res.json();
      if (result.success) {
        uploadStatus.innerHTML = `<span style="color: var(--success);">✓ Successfully parsed resume for ${result.name}!</span>`;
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

    applyConsole.innerText = `[agent] Initiating job application workflow for: ${jobUrl}\n`;
    reviewCard.style.display = "none";
    agentSpinner.style.display = "inline";
    btnStartAgent.disabled = true;

    try {
      const res = await fetch("/api/apply/start", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url: jobUrl, job_description: jobDesc }),
      });
      const data = await res.json();
      agentSpinner.style.display = "none";
      btnStartAgent.disabled = false;

      if (!data.success) {
        applyConsole.innerText += `[agent] Error: ${data.error}\n`;
        return;
      }

      currentJobSession = data;
      applyConsole.innerText += `[agent] Form filled! ${data.filled_fields.length} personal fields matched.\n`;
      applyConsole.innerText += `[agent] AI generated answers for ${Object.keys(data.generated_answers).length} questions.\n`;
      applyConsole.innerText += `[agent] Paused at review gate awaiting your approval.\n`;

      // Render Review Card
      reviewCard.style.display = "block";
      reviewContent.innerHTML = `
        <p style="font-size: 14px; margin-bottom: 12px;"><strong>Page:</strong> ${data.page_title}</p>
        <div style="margin-bottom: 16px;">
          <h4 style="font-size: 13px; color: var(--text-muted); margin-bottom: 6px;">FILLED FIELDS:</h4>
          ${data.filled_fields.map(f => `
            <div style="font-size: 13px; padding: 4px 0; border-bottom: 1px solid rgba(255,255,255,0.05);">
              ✓ <strong>${f.label || f.field_name}:</strong> <span style="color: #34d399;">${f.value_filled}</span>
            </div>
          `).join('')}
        </div>
        ${Object.keys(data.generated_answers).length > 0 ? `
          <div>
            <h4 style="font-size: 13px; color: var(--text-muted); margin-bottom: 6px;">AI GENERATED ANSWERS:</h4>
            ${Object.entries(data.generated_answers).map(([k, v]) => `
              <div style="background: rgba(15,23,42,0.6); padding: 10px; border-radius: 6px; margin-bottom: 8px; font-size: 13px;">
                <p style="color: #a5b4fc; font-weight: 600; margin-bottom: 4px;">Field: ${k}</p>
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
    applyConsole.innerText += `[agent] Submitting application...\n`;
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

  document.getElementById("btn-skip").addEventListener("click", () => {
    reviewCard.style.display = "none";
    applyConsole.innerText += `[agent] Application skipped by user.\n`;
  });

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
    batchSummaryContent.innerHTML = `<span style="color: var(--accent-primary);">Processing batch of ${urls.length} URLs...</span>`;

    try {
      const res = await fetch("/api/batch/start", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ urls: urls }),
      });
      const summary = await res.json();
      btnStartBatch.disabled = false;

      batchSummaryContent.innerHTML = `
        <div style="display: flex; gap: 16px; margin-bottom: 16px;">
          <div class="card" style="padding: 12px 20px; flex: 1; text-align: center;">
            <p style="font-size: 12px; color: var(--text-muted);">TOTAL</p>
            <p style="font-size: 20px; font-weight: 700;">${summary.total}</p>
          </div>
          <div class="card" style="padding: 12px 20px; flex: 1; text-align: center;">
            <p style="font-size: 12px; color: var(--text-muted);">SUBMITTED</p>
            <p style="font-size: 20px; font-weight: 700; color: #34d399;">${summary.submitted}</p>
          </div>
          <div class="card" style="padding: 12px 20px; flex: 1; text-align: center;">
            <p style="font-size: 12px; color: var(--text-muted);">SKIPPED</p>
            <p style="font-size: 20px; font-weight: 700; color: #fbbf24;">${summary.skipped}</p>
          </div>
          <div class="card" style="padding: 12px 20px; flex: 1; text-align: center;">
            <p style="font-size: 12px; color: var(--text-muted);">FAILED</p>
            <p style="font-size: 20px; font-weight: 700; color: #f87171;">${summary.failed}</p>
          </div>
        </div>
      `;
    } catch (err) {
      btnStartBatch.disabled = false;
      batchSummaryContent.innerHTML = `<span style="color: var(--danger);">Batch error: ${err.message}</span>`;
    }
  });

  // Sandbox Test Runner
  const btnRunTests = document.getElementById("btn-run-tests");
  const testResultsBox = document.getElementById("test-results-box");

  btnRunTests.addEventListener("click", async () => {
    btnRunTests.disabled = true;
    testResultsBox.style.display = "block";
    testResultsBox.innerText = "[test] Running complete HandOff test suite...\n";

    try {
      const res = await fetch("/api/test/run", { method: "POST" });
      const data = await res.json();
      btnRunTests.disabled = false;
      testResultsBox.innerText = data.output;
    } catch (err) {
      btnRunTests.disabled = false;
      testResultsBox.innerText += `[test] Error running tests: ${err.message}\n`;
    }
  });
});

