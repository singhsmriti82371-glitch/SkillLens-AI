let STATE = null;
let AUTH_TOKEN = localStorage.getItem("sl_auth_token") || "";
let SELECTED_JOB_ID = null;
let ACTIVE_TAB = "jobs";
let LAST_COACH = null;
let SIM_SKILLS = new Set();

function esc(v) {
  return String(v ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));
}

function toast(msg) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.classList.add("show");
  clearTimeout(window._t);
  window._t = setTimeout(() => el.classList.remove("show"), 2600);
}

function initials(name) {
  return (name || "U").trim().split(/\s+/).slice(0, 2).map((w) => w[0]?.toUpperCase() || "").join("") || "U";
}

async function api(url, opts = {}) {
  const headers = { ...(opts.headers || {}) };
  if (AUTH_TOKEN) headers["Authorization"] = `Bearer ${AUTH_TOKEN}`;
  if (!(opts.body instanceof FormData) && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }
  const res = await fetch(url, { ...opts, headers });
  const data = await res.json().catch(() => ({}));
  if (res.status === 401 && url !== "/api/auth/login" && url !== "/api/auth/register") {
    showAuthScreen();
    throw new Error(data.detail || "Please sign in.");
  }
  if (!res.ok) throw new Error(data.detail || `Something went wrong (${res.status})`);
  return data;
}

function showAuthScreen() {
  AUTH_TOKEN = "";
  localStorage.removeItem("sl_auth_token");
  document.getElementById("appShell").classList.add("hidden");
  document.getElementById("authScreen").classList.remove("hidden");
}

function showAppShell() {
  document.getElementById("authScreen").classList.add("hidden");
  document.getElementById("appShell").classList.remove("hidden");
}

function switchTab(tab) {
  ACTIVE_TAB = tab;
  document.querySelectorAll(".nav-tab").forEach((b) => b.classList.toggle("active", b.dataset.tab === tab));
  ["jobs", "tracker", "check", "coach"].forEach((t) => {
    document.getElementById(`panel-${t}`).classList.toggle("hidden", t !== tab);
  });
  if (tab === "coach" && !LAST_COACH && SELECTED_JOB_ID) {
    runCoach();
  }
  if (tab === "tracker") {
    renderTracker();
  }
}

function renderProfile() {
  const p = STATE.profile;
  const rd = STATE.readiness;
  document.getElementById("profAvatar").textContent = initials(p.name);
  document.getElementById("profName").textContent = p.name;
  document.getElementById("profHeadline").textContent = p.headline;
  document.getElementById("profLocation").textContent = p.location;
  document.getElementById("profSource").textContent = (p.source_label || "Starter").slice(0, 22);
  document.getElementById("profAvgScore").textContent = `${STATE.summary.avg_score}%`;

  document.getElementById("readinessScore").textContent = `${rd.score}%`;
  document.getElementById("readinessBar").style.width = `${rd.score}%`;
  document.getElementById("readinessLevel").textContent = `${rd.level} — ${rd.tip}`;

  document.getElementById("skillCount").textContent = p.skills.length;
  const wrap = document.getElementById("skillsChips");
  wrap.innerHTML = p.skills.map((s) => `
    <span class="skill-chip">
      <span>${esc(s)}</span>
      <button type="button" data-rm-skill="${esc(s)}" title="Remove ${esc(s)}">×</button>
    </span>
  `).join("");
  wrap.querySelectorAll("[data-rm-skill]").forEach((btn) => {
    btn.addEventListener("click", () => removeSkill(btn.dataset.rmSkill));
  });

  const dl = document.getElementById("knownSkillsList");
  if (dl && !dl.children.length && STATE.known_skills) {
    dl.innerHTML = STATE.known_skills.map((s) => `<option value="${esc(s)}"></option>`).join("");
  }
}

function renderSimulator() {
  const box = document.getElementById("simOpportunities");
  const opps = STATE.top_skill_opportunities || [];
  if (!opps.length) {
    box.innerHTML = `<span class="badge-green">You already cover all top skills!</span>`;
    return;
  }
  box.innerHTML = opps.map((o) => {
    const active = SIM_SKILLS.has(o.skill);
    return `<button type="button" class="sim-chip ${active ? "active" : ""}" data-sim="${esc(o.skill)}">
      ${active ? "✓" : "+"} ${esc(o.skill)} (${o.unlocks_jobs})
    </button>`;
  }).join("");
  box.querySelectorAll("[data-sim]").forEach((btn) => {
    btn.addEventListener("click", () => toggleSimSkill(btn.dataset.sim));
  });
}

async function toggleSimSkill(skill) {
  if (SIM_SKILLS.has(skill)) SIM_SKILLS.delete(skill);
  else SIM_SKILLS.add(skill);
  renderSimulator();

  const resBox = document.getElementById("simResult");
  const clearBtn = document.getElementById("btnClearSim");
  if (!SIM_SKILLS.size) {
    resBox.classList.add("hidden");
    clearBtn.classList.add("hidden");
    return;
  }

  const th = Number(document.getElementById("threshSlider").value);
  const res = await api("/api/simulate", {
    method: "POST",
    body: JSON.stringify({ extra_skills: [...SIM_SKILLS], threshold: th }),
  });
  resBox.classList.remove("hidden");
  clearBtn.classList.remove("hidden");
  resBox.innerHTML = `
    <div class="sim-big">+${res.avg_gain}% average fit boost!</div>
    <div>Average match jumps <strong>${res.old_avg}% → ${res.new_avg}%</strong> · unlocks <strong>${res.newly_unlocked} more strong ${res.newly_unlocked === 1 ? "role" : "roles"}</strong></div>
    ${res.boosted_jobs.length ? `<ul class="sim-list">${res.boosted_jobs.slice(0, 4).map((b) =>
      `<li><strong>${esc(b.title)}</strong>: ${b.old_score}% → <strong>${b.new_score}%</strong> (+${b.gain}%)</li>`).join("")}</ul>` : ""}
  `;
}

function statusBadge(st) {
  if (!st) return "";
  const cls = st === "Offer" ? "badge-green" : st === "Interview" ? "badge-amber" : "badge-blue";
  return `<span class="${cls}">${esc(st)}</span>`;
}

function renderJobCard(j, threshold, isSel) {
  const above = j.score >= threshold;
  const st = j.application_status || "";
  return `
    <article class="job-card ${isSel ? "selected" : ""}" data-job-id="${j.id}">
      <div class="job-head">
        <div class="job-left">
          <div class="company-sq">${esc(initials(j.company))}</div>
          <div style="min-width:0">
            <h3 class="job-title">${esc(j.title)}</h3>
            <p class="job-meta">${esc(j.company)} · ${esc(j.location)}</p>
            <p class="job-submeta">₹${Number(j.salary_lpa).toFixed(1)} LPA · ${esc(j.type)} · ${esc(j.posted)}</p>
          </div>
        </div>
        <span class="score-pill ${above ? "high" : "low"}">${j.score}% fit</span>
      </div>

      <p class="job-desc">${esc(j.description)}</p>

      <div class="chip-wrap">
        ${j.matched_skills.map((s) => `<span class="skill-chip ok">✓ ${esc(s)}</span>`).join("")}
        ${j.missing_skills.map((s) => `<span class="skill-chip miss">+ Learn ${esc(s)}</span>`).join("")}
      </div>

      <div class="job-foot">
        <div class="job-links">
          <select class="status-sel" data-status-job="${j.id}" data-stop="1" aria-label="Application status">
            <option value="">+ Save / Track</option>
            <option value="Saved" ${st === "Saved" ? "selected" : ""}>Saved</option>
            <option value="Applied" ${st === "Applied" ? "selected" : ""}>Applied</option>
            <option value="Interview" ${st === "Interview" ? "selected" : ""}>Interview</option>
            <option value="Offer" ${st === "Offer" ? "selected" : ""}>Offer</option>
          </select>
          <button type="button" class="btn btn-outline btn-sm" data-coach-job="${j.id}" data-stop="1">Prep &amp; Cover Note</button>
        </div>
        ${j.is_custom
          ? `<button type="button" class="btn-del-job" data-del-job="${j.id}" data-stop="1">Remove</button>`
          : `<span style="font-size:11.5px;color:var(--muted)">Tap for learning path</span>`}
      </div>
    </article>
  `;
}

function wireJobCards(container) {
  container.querySelectorAll(".job-card").forEach((card) => {
    card.addEventListener("click", (e) => {
      if (e.target.closest("[data-stop='1']")) return;
      SELECTED_JOB_ID = Number(card.dataset.jobId);
      LAST_COACH = null;
      renderJobs();
      renderRightTree();
    });
  });

  container.querySelectorAll("[data-status-job]").forEach((sel) => {
    sel.addEventListener("change", async () => {
      const jobId = Number(sel.dataset.statusJob);
      const val = sel.value;
      try {
        if (!val) {
          await api(`/api/applications/${jobId}`, { method: "DELETE" });
          toast("Removed from tracker.");
        } else {
          await api("/api/applications", {
            method: "POST",
            body: JSON.stringify({ job_id: jobId, status: val }),
          });
          toast(`Marked as ${val}!`);
        }
        await runMatch();
        if (ACTIVE_TAB === "tracker") renderTracker();
      } catch (err) {
        toast(err.message);
      }
    });
  });

  container.querySelectorAll("[data-coach-job]").forEach((btn) => {
    btn.addEventListener("click", () => {
      SELECTED_JOB_ID = Number(btn.dataset.coachJob);
      LAST_COACH = null;
      renderJobs();
      renderRightTree();
      switchTab("coach");
    });
  });

  container.querySelectorAll("[data-del-job]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await api(`/api/jobs/${btn.dataset.delJob}`, { method: "DELETE" });
      toast("Role removed.");
      await runMatch();
    });
  });
}

function renderJobs() {
  const jobs = STATE.jobs || [];
  const threshold = Number(document.getElementById("threshSlider").value);
  const tc = STATE.tracker_counts;
  const totalTracked = tc.Saved + tc.Applied + tc.Interview + tc.Offer;

  document.getElementById("kpiStrong").textContent = STATE.summary.strong_matches;
  document.getElementById("kpiSaved").textContent = totalTracked;
  document.getElementById("profAvgScore").textContent = `${STATE.summary.avg_score}%`;
  document.getElementById("tkSaved").textContent = tc.Saved;
  document.getElementById("tkApplied").textContent = tc.Applied;
  document.getElementById("tkInterview").textContent = tc.Interview;
  document.getElementById("tkOffer").textContent = tc.Offer;

  if (!SELECTED_JOB_ID || !jobs.some((j) => j.id === SELECTED_JOB_ID)) {
    SELECTED_JOB_ID = jobs[0]?.id || null;
  }

  const list = document.getElementById("jobsList");
  if (!jobs.length) {
    list.innerHTML = `<div class="card pad" style="text-align:center;color:var(--muted)">No roles match that filter yet. Lower the slider or try another search.</div>`;
    return;
  }
  list.innerHTML = jobs.map((j) => renderJobCard(j, threshold, j.id === SELECTED_JOB_ID)).join("");
  wireJobCards(list);
}

function renderTracker() {
  const tracked = (STATE.jobs || []).filter((j) => !!j.application_status);
  const box = document.getElementById("trackerList");
  if (!tracked.length) {
    box.innerHTML = `<div class="card pad" style="text-align:center;color:var(--muted)">No saved roles yet! On the <strong>Discover</strong> tab, choose <strong>+ Save / Track</strong> on any job you like.</div>`;
    return;
  }
  const threshold = Number(document.getElementById("threshSlider").value);
  box.innerHTML = tracked.map((j) => renderJobCard(j, threshold, j.id === SELECTED_JOB_ID)).join("");
  wireJobCards(box);
}

function renderTreeNode(node, isRoot = true) {
  const children = node.children || [];
  if (!children.length) {
    return `<div class="tree-leaf ${node.have ? "ok" : "miss"}"><span>${node.have ? "✓" : "○"}</span><span>${esc(node.name)}</span></div>`;
  }
  return `
    <div class="tree-node">
      <div class="tree-row">
        <strong style="font-size:${isRoot ? "13px" : "12px"}">${esc(node.name)}</strong>
        <span class="${node.progress === 100 ? "text-green" : "text-blue"}" style="font-size:11.5px;font-weight:700">${node.progress}%</span>
      </div>
      <div class="tree-children">${children.map((c) => renderTreeNode(c, false)).join("")}</div>
    </div>
  `;
}

function populateMockQuestions(questions) {
  const sel = document.getElementById("mockQuestionSelect");
  const list = questions && questions.length ? questions : [
    "Tell me about a project you built and the biggest challenge you solved.",
    "Why are you interested in this role?",
    "How do you learn a new skill quickly when starting a project?",
  ];
  sel.innerHTML = list.map((q) => `<option value="${esc(q)}">${esc(q)}</option>`).join("");
}

function renderRightTree() {
  const job = (STATE.jobs || []).find((j) => j.id === SELECTED_JOB_ID);
  if (!job) {
    document.getElementById("rightJobTitle").textContent = "Pick any role to view its path.";
    document.getElementById("rightTree").innerHTML = "";
    return;
  }
  document.getElementById("rightJobTitle").textContent = `${job.title} · ${job.company}`;
  document.getElementById("rightTree").innerHTML = renderTreeNode(job.skill_tree_annotated, true);

  const badge = document.getElementById("rightReadyBadge");
  if (job.rule_passed) {
    badge.textContent = "Ready to Apply";
    badge.className = "badge-green";
  } else {
    badge.textContent = "Almost Ready";
    badge.className = "badge-amber";
  }

  const trackBtn = document.getElementById("btnRightTrack");
  trackBtn.textContent = job.application_status ? `Tracked: ${job.application_status}` : "Save / Track This Role";
  document.getElementById("coachJobLabel").textContent = `Preparing for ${job.title} at ${job.company} (${job.score}% fit)`;
}

async function runMatch() {
  const search = (document.getElementById("searchInput").value || document.getElementById("searchInputMob").value || "").trim();
  const sort_by = document.getElementById("sortSelect").value;
  const threshold = Number(document.getElementById("threshSlider").value);
  const only_above = document.getElementById("onlyAboveCheck").checked;
  document.getElementById("threshLabel").textContent = `${threshold}%`;
  const oal = document.getElementById("onlyAboveLabel");
  if (oal) oal.textContent = `Hide roles below ${threshold}%`;

  STATE = await api("/api/match", {
    method: "POST",
    body: JSON.stringify({ search, sort_by, threshold, only_above }),
  });
  renderProfile();
  renderSimulator();
  renderJobs();
  renderRightTree();
  if (ACTIVE_TAB === "tracker") renderTracker();
}

async function saveSkills(newSkills) {
  const p = STATE.profile;
  await api("/api/profile", {
    method: "PUT",
    body: JSON.stringify({
      name: p.name,
      headline: p.headline,
      location: p.location,
      resume_summary: p.resume_summary,
      skills: newSkills,
    }),
  });
  LAST_COACH = null;
  SIM_SKILLS.clear();
  document.getElementById("simResult").classList.add("hidden");
  document.getElementById("btnClearSim").classList.add("hidden");
  await runMatch();
}

async function removeSkill(name) {
  await saveSkills(STATE.profile.skills.filter((s) => s.toLowerCase() !== name.toLowerCase()));
  toast(`Removed ${name}`);
}

async function runCoach() {
  if (!SELECTED_JOB_ID) return;
  const btn = document.getElementById("btnRunCoach");
  const content = document.getElementById("coachContent");
  btn.disabled = true;
  btn.textContent = "Building…";
  content.innerHTML = `<div style="font-size:12.5px;color:var(--muted)">Creating your personalized prep plan…</div>`;
  try {
    const res = await api("/api/ai-coach", {
      method: "POST",
      body: JSON.stringify({ job_id: SELECTED_JOB_ID }),
    });
    LAST_COACH = res;
    populateMockQuestions(res.interview_questions);
    content.innerHTML = `
      <div class="coach-block">
        <h4>Your Fit Summary</h4>
        <p style="margin:0;font-size:13px">${esc(res.summary)}</p>
      </div>
      <div class="coach-block">
        <h4>Ready-to-Send Cover Note</h4>
        <pre class="cover-note">${esc(res.cover_note)}</pre>
        <button id="copyCoverBtn" class="btn btn-outline btn-sm">Copy Cover Note</button>
      </div>
      <div class="coach-block">
        <h4>Stronger Resume Lines</h4>
        <ul>${res.bullet_rewrites.map((b) => `<li>${esc(b)}</li>`).join("")}</ul>
      </div>
      <div class="coach-block">
        <h4>7-Day Prep Plan</h4>
        <ul>${res.study_plan.map((b) => `<li>${esc(b)}</li>`).join("")}</ul>
      </div>
    `;
    document.getElementById("copyCoverBtn").addEventListener("click", () => {
      navigator.clipboard?.writeText(res.cover_note).then(() => toast("Cover note copied!"));
    });
  } catch (err) {
    content.innerHTML = `<div class="badge-warn">${esc(err.message)}</div>`;
  } finally {
    btn.disabled = false;
    btn.textContent = "Build My Prep Plan";
  }
}

function addChatBubble(text, who) {
  const box = document.getElementById("chatMessages");
  const div = document.createElement("div");
  div.className = `chat-msg ${who}`;
  div.textContent = text;
  box.appendChild(div);
  box.scrollTop = box.scrollHeight;
}

function wireEvents() {
  document.querySelectorAll(".nav-tab").forEach((b) => {
    b.addEventListener("click", () => switchTab(b.dataset.tab));
  });
  document.getElementById("btnJumpCoach").addEventListener("click", () => switchTab("coach"));

  document.getElementById("btnRightTrack").addEventListener("click", async () => {
    if (!SELECTED_JOB_ID) return;
    await api("/api/applications", {
      method: "POST",
      body: JSON.stringify({ job_id: SELECTED_JOB_ID, status: "Saved" }),
    });
    toast("Saved to My Applications!");
    await runMatch();
  });

  document.getElementById("btnClearSim").addEventListener("click", () => {
    SIM_SKILLS.clear();
    renderSimulator();
    document.getElementById("simResult").classList.add("hidden");
    document.getElementById("btnClearSim").classList.add("hidden");
  });

  let searchTimer;
  ["searchInput", "searchInputMob"].forEach((id) => {
    document.getElementById(id).addEventListener("input", () => {
      clearTimeout(searchTimer);
      searchTimer = setTimeout(runMatch, 180);
    });
  });
  document.getElementById("sortSelect").addEventListener("change", runMatch);
  document.getElementById("threshSlider").addEventListener("input", () => {
    const val = document.getElementById("threshSlider").value;
    document.getElementById("threshLabel").textContent = `${val}%`;
    const oal = document.getElementById("onlyAboveLabel");
    if (oal) oal.textContent = `Hide roles below ${val}%`;
    runMatch();
  });
  document.getElementById("onlyAboveCheck").addEventListener("change", runMatch);

  document.getElementById("addSkillForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const val = document.getElementById("newSkillInput").value.trim();
    if (!val) return;
    if (STATE.profile.skills.some((s) => s.toLowerCase() === val.toLowerCase())) {
      toast("You already have this skill.");
      return;
    }
    document.getElementById("newSkillInput").value = "";
    await saveSkills([...STATE.profile.skills, val]);
    toast(`Added ${val}!`);
  });

  document.getElementById("btnFillSampleJd").addEventListener("click", () => {
    document.getElementById("jdTitle").value = "Junior Python & Web Developer";
    document.getElementById("jdCompany").value = "BrightApps Studio";
    document.getElementById("jdLocation").value = "India · Remote";
    document.getElementById("jdSalary").value = "7.8";
    document.getElementById("jdDesc").value =
      "Looking for a fresher who knows Python, JavaScript, HTML, CSS, MySQL, AI Prompt Engineering, and REST APIs to build modern web apps.";
  });

  document.getElementById("addJobForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const res = await api("/api/jobs", {
        method: "POST",
        body: JSON.stringify({
          title: document.getElementById("jdTitle").value,
          company: document.getElementById("jdCompany").value,
          location: document.getElementById("jdLocation").value,
          salary_lpa: Number(document.getElementById("jdSalary").value) || 6,
          description: document.getElementById("jdDesc").value,
        }),
      });
      const box = document.getElementById("jdResult");
      box.classList.remove("hidden");
      box.innerHTML = `<strong>Added to Discover!</strong> Detected required skills: ${res.extracted_skills.map((s) => `<span class="skill-chip">${esc(s)}</span>`).join(" ")}`;
      SELECTED_JOB_ID = res.id;
      e.target.reset();
      await runMatch();
      toast("Job checked & saved!");
    } catch (err) {
      toast(err.message);
    }
  });

  document.getElementById("parseTextForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const text = document.getElementById("resumePaste").value.trim();
    if (!text) return;
    try {
      const res = await api("/api/parse-text", {
        method: "POST",
        body: JSON.stringify({ text, mode: document.getElementById("parseMode").value }),
      });
      LAST_COACH = null;
      await runMatch();
      const box = document.getElementById("parseResult");
      box.classList.remove("hidden");
      box.innerHTML = `<strong>Updated! Found ${res.extracted_skills.length} skills:</strong> ${res.extracted_skills.map((s) => `<span class="skill-chip">${esc(s)}</span>`).join(" ")}`;
      toast("Skills updated!");
    } catch (err) {
      toast(err.message);
    }
  });

  // PDF Modal
  const pdfModal = document.getElementById("pdfModal");
  ["btnOpenPdf", "btnOpenPdfSide"].forEach((id) => {
    document.getElementById(id).addEventListener("click", () => pdfModal.classList.remove("hidden"));
  });
  document.getElementById("closePdfModal").addEventListener("click", () => pdfModal.classList.add("hidden"));
  pdfModal.addEventListener("click", (e) => { if (e.target === pdfModal) pdfModal.classList.add("hidden"); });

  document.getElementById("pdfFileInput").addEventListener("change", (e) => {
    const f = e.target.files?.[0];
    document.getElementById("pdfFileName").textContent = f ? `Selected: ${f.name}` : "Click to choose a .pdf resume";
  });

  document.getElementById("pdfUploadForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const f = document.getElementById("pdfFileInput").files?.[0];
    if (!f) return;
    const fd = new FormData();
    fd.append("file", f);
    const st = document.getElementById("pdfStatus");
    st.classList.remove("hidden");
    st.textContent = "Reading your resume…";
    try {
      const res = await api("/api/upload-pdf", { method: "POST", body: fd });
      LAST_COACH = null;
      SIM_SKILLS.clear();
      await runMatch();
      st.innerHTML = `<strong>Uploaded ${esc(res.filename)}!</strong><br/>Found ${res.extracted_skills.length} skills and refreshed all job matches.`;
      toast("Resume analyzed!");
    } catch (err) {
      st.textContent = err.message;
    }
  });

  // Edit Profile Modal
  const editModal = document.getElementById("editModal");
  document.getElementById("btnEditProfile").addEventListener("click", () => {
    const p = STATE.profile;
    document.getElementById("epName").value = p.name;
    document.getElementById("epHeadline").value = p.headline;
    document.getElementById("epLocation").value = p.location;
    document.getElementById("epSummary").value = p.resume_summary;
    editModal.classList.remove("hidden");
  });
  document.getElementById("closeEditModal").addEventListener("click", () => editModal.classList.add("hidden"));
  editModal.addEventListener("click", (e) => { if (e.target === editModal) editModal.classList.add("hidden"); });
  document.getElementById("editProfileForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    await api("/api/profile", {
      method: "PUT",
      body: JSON.stringify({
        name: document.getElementById("epName").value,
        headline: document.getElementById("epHeadline").value,
        location: document.getElementById("epLocation").value,
        resume_summary: document.getElementById("epSummary").value,
        skills: STATE.profile.skills,
      }),
    });
    editModal.classList.add("hidden");
    await runMatch();
    toast("Profile saved!");
  });

  document.getElementById("btnResetProfile").addEventListener("click", async () => {
    await api("/api/profile/reset", { method: "POST" });
    LAST_COACH = null;
    SIM_SKILLS.clear();
    await runMatch();
    toast("Starter profile restored.");
  });

  document.getElementById("btnRunCoach").addEventListener("click", runCoach);

  document.getElementById("mockForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!SELECTED_JOB_ID) return;
    const question = document.getElementById("mockQuestionSelect").value;
    const answer = document.getElementById("mockAnswer").value.trim();
    const box = document.getElementById("mockFeedback");
    box.classList.remove("hidden");
    box.textContent = "Checking your answer…";
    try {
      const res = await api("/api/grade-answer", {
        method: "POST",
        body: JSON.stringify({ job_id: SELECTED_JOB_ID, question, answer }),
      });
      box.innerHTML = `
        <div class="score-badge-lg">Score: ${res.score}/10</div>
        <div><strong>What went well:</strong> ${esc(res.strength)}</div>
        <div style="margin-top:4px"><strong>How to improve:</strong> ${esc(res.improve)}</div>
        <div style="margin-top:6px"><strong>Sample polished line:</strong> <em>${esc(res.better_line)}</em></div>
      `;
    } catch (err) {
      box.textContent = err.message;
    }
  });

  document.getElementById("chatForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const q = document.getElementById("chatInput").value.trim();
    if (!q || !SELECTED_JOB_ID) return;
    document.getElementById("chatInput").value = "";
    addChatBubble(q, "user");
    try {
      const res = await api("/api/ai-chat", {
        method: "POST",
        body: JSON.stringify({ job_id: SELECTED_JOB_ID, question: q }),
      });
      addChatBubble(res.answer, "ai");
    } catch (err) {
      addChatBubble(err.message, "ai");
    }
  });
}

function wireAuthEvents() {
  const tabIn = document.getElementById("tabSignIn");
  const tabUp = document.getElementById("tabSignUp");
  const fIn = document.getElementById("loginForm");
  const fUp = document.getElementById("registerForm");

  tabIn.addEventListener("click", () => {
    tabIn.classList.add("active");
    tabUp.classList.remove("active");
    fIn.classList.remove("hidden");
    fUp.classList.add("hidden");
  });
  tabUp.addEventListener("click", () => {
    tabUp.classList.add("active");
    tabIn.classList.remove("active");
    fUp.classList.remove("hidden");
    fIn.classList.add("hidden");
  });

  fIn.addEventListener("submit", async (e) => {
    e.preventDefault();
    const err = document.getElementById("loginErr");
    err.classList.add("hidden");
    try {
      const res = await api("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({
          email: document.getElementById("loginEmail").value,
          password: document.getElementById("loginPw").value,
        }),
      });
      AUTH_TOKEN = res.token;
      localStorage.setItem("sl_auth_token", AUTH_TOKEN);
      await startWorkspace();
    } catch (ex) {
      err.textContent = ex.message;
      err.classList.remove("hidden");
    }
  });

  document.getElementById("btnDemoLogin").addEventListener("click", async () => {
    const err = document.getElementById("loginErr");
    err.classList.add("hidden");
    try {
      const res = await api("/api/auth/demo", { method: "POST" });
      AUTH_TOKEN = res.token;
      localStorage.setItem("sl_auth_token", AUTH_TOKEN);
      await startWorkspace();
    } catch (ex) {
      err.textContent = ex.message;
      err.classList.remove("hidden");
    }
  });

  const accModal = document.getElementById("accountModal");
  document.getElementById("btnOpenAccount").addEventListener("click", () => accModal.classList.remove("hidden"));
  document.getElementById("closeAccountModal").addEventListener("click", () => accModal.classList.add("hidden"));
  accModal.addEventListener("click", (e) => { if (e.target === accModal) accModal.classList.add("hidden"); });

  document.getElementById("pwChangeForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await api("/api/auth/password", {
        method: "POST",
        body: JSON.stringify({
          old_password: document.getElementById("oldPwInput").value,
          new_password: document.getElementById("newPwInput").value,
        }),
      });
      e.target.reset();
      accModal.classList.add("hidden");
      toast("Password updated!");
    } catch (ex) {
      toast(ex.message);
    }
  });

  document.getElementById("btnDeleteAccount").addEventListener("click", async () => {
    if (!confirm("Permanently delete your account and saved data?")) return;
    try {
      await api("/api/auth/account", { method: "DELETE" });
      accModal.classList.add("hidden");
      showAuthScreen();
      toast("Account deleted.");
    } catch (ex) {
      toast(ex.message);
    }
  });

  fUp.addEventListener("submit", async (e) => {
    e.preventDefault();
    const err = document.getElementById("regErr");
    err.classList.add("hidden");
    try {
      const res = await api("/api/auth/register", {
        method: "POST",
        body: JSON.stringify({
          name: document.getElementById("regName").value,
          email: document.getElementById("regEmail").value,
          password: document.getElementById("regPw").value,
          headline: document.getElementById("regHead").value,
          location: document.getElementById("regLoc").value,
        }),
      });
      AUTH_TOKEN = res.token;
      localStorage.setItem("sl_auth_token", AUTH_TOKEN);
      await startWorkspace();
      toast("Welcome to SkillLens AI!");
    } catch (ex) {
      err.textContent = ex.message;
      err.classList.remove("hidden");
    }
  });

  document.getElementById("btnLogout").addEventListener("click", async () => {
    try { await api("/api/auth/logout", { method: "POST" }); } catch {}
    showAuthScreen();
    toast("Signed out.");
  });

  document.getElementById("btnExportReport").addEventListener("click", async () => {
    try {
      const res = await fetch("/api/export-report", {
        headers: AUTH_TOKEN ? { Authorization: `Bearer ${AUTH_TOKEN}` } : {},
      });
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "skilllens_career_report.json";
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      toast(err.message);
    }
  });
}

async function startWorkspace() {
  showAppShell();
  STATE = await api("/api/state");
  SELECTED_JOB_ID = STATE.jobs[0]?.id || null;
  renderProfile();
  renderSimulator();
  renderJobs();
  renderRightTree();
  populateMockQuestions();
  const box = document.getElementById("chatMessages");
  if (!box.children.length) {
    addChatBubble("Hi! Pick any role and ask me what to learn first, how to prepare for the interview, or how to improve your resume (English, Hindi, or Hinglish).", "ai");
  }
}

async function boot() {
  wireAuthEvents();
  wireEvents();
  if (!AUTH_TOKEN) {
    showAuthScreen();
    return;
  }
  try {
    await startWorkspace();
  } catch {
    showAuthScreen();
  }
}

boot();
