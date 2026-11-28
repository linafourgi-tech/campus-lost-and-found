const state = { apiBase: "", claims: [], selectedId: null, detail: null };

const $ = (id) => document.getElementById(id);
const els = {
  apiBaseInput: $("apiBaseInput"), applySessionBtn: $("applySessionBtn"), sessionStatus: $("sessionStatus"),
  globalAlert: $("globalAlert"), refreshClaimsBtn: $("refreshClaimsBtn"), statusFilter: $("statusFilter"),
  claimsMeta: $("claimsMeta"), claimsList: $("claimsList"), claimDetail: $("claimDetail"),
  detailTitle: $("detailTitle"), detailMeta: $("detailMeta"), detailText: $("detailText"),
  approveBtn: $("approveBtn"), rejectBtn: $("rejectBtn"), handoverBtn: $("handoverBtn"),
};

function showAlert(type, message) {
  els.globalAlert.className = `alert alert-${type}`;
  els.globalAlert.textContent = message;
}
function hideAlert() { els.globalAlert.className = "alert hidden"; els.globalAlert.textContent = ""; }

function buildUrl(path) {
  const base = state.apiBase.trim().replace(/\/+$/, "");
  return base ? `${base}${path}` : path;
}

async function apiRequest(path, options = {}) {
  const response = await fetch(buildUrl(path), { credentials: "include", ...options });
  let data = null;
  if ((response.headers.get("content-type") || "").includes("application/json")) {
    data = await response.json();
  }
  return { ok: response.ok, status: response.status, data };
}

function errorText(res) {
  if (res.status === 401) return "Sign in first (HTTP 401).";
  if (res.status === 403) return "This account is not staff (HTTP 403).";
  if (res.status === 404) return "Claim not found (HTTP 404).";
  return res.data?.error || `Request failed (HTTP ${res.status}).`;
}

function itemReturned(claim) { return Boolean(claim.item_returned); }

function badge(status, returned) {
  const span = document.createElement("span");
  const label = returned ? "returned" : status;
  span.className = `badge badge-${status}`;
  span.textContent = label;
  return span;
}

function renderClaims() {
  const filter = els.statusFilter.value;
  const rows = state.claims.filter((c) => !filter || c.status === filter);
  els.claimsList.innerHTML = "";
  els.claimsMeta.textContent = `Showing ${rows.length} of ${state.claims.length} claim(s).`;

  if (!rows.length) {
    const empty = document.createElement("div");
    empty.className = "empty-state";
    empty.textContent = "No claims match this filter.";
    els.claimsList.appendChild(empty);
    return;
  }

  rows.forEach((claim) => {
    const card = document.createElement("article");
    card.className = "item-card" + (claim.id === state.selectedId ? " selected" : "");
    const top = document.createElement("div");
    top.className = "item-top";
    const title = document.createElement("h3");
    title.className = "item-title";
    title.textContent = claim.title || `Found item #${claim.found_report_id}`;
    top.append(title, badge(claim.status, itemReturned(claim)));

    const meta = document.createElement("ul");
    meta.className = "meta-list";
    [["Claim", `#${claim.id}`], ["Found report", `#${claim.found_report_id}`]].forEach(([k, v]) => {
      const li = document.createElement("li");
      const strong = document.createElement("strong");
      strong.textContent = `${k}: `;
      li.append(strong, document.createTextNode(v));
      meta.appendChild(li);
    });

    const open = document.createElement("button");
    open.type = "button";
    open.className = "btn btn-secondary";
    open.textContent = "Open claim";
    open.addEventListener("click", () => openClaim(claim.id));

    card.append(top, meta, open);
    els.claimsList.appendChild(card);
  });
}

async function loadClaims() {
  els.claimsMeta.textContent = "Loading claims...";
  try {
    const res = await apiRequest("/staff/claims");
    if (!res.ok) {
      showAlert("error", errorText(res));
      els.claimsMeta.textContent = "Could not load claims.";
      els.sessionStatus.textContent = "No staff session";
      els.sessionStatus.className = "status-pill status-neutral";
      return;
    }
    hideAlert();
    state.claims = Array.isArray(res.data) ? res.data : [];
    els.sessionStatus.textContent = "Staff session active";
    els.sessionStatus.className = "status-pill status-ok";
    renderClaims();
  } catch (err) {
    showAlert("error", `Cannot reach the server: ${err.message}`);
    els.claimsMeta.textContent = "Could not load claims.";
  }
}

function renderDetail() {
  const d = state.detail;
  if (!d) { els.claimDetail.classList.add("hidden"); return; }
  els.claimDetail.classList.remove("hidden");
  els.detailTitle.textContent = `Claim #${d.id ?? state.selectedId}`;
  els.detailMeta.innerHTML = "";
  Object.entries(d).forEach(([key, value]) => {
    if (key === "identifying_detail") return;
    const li = document.createElement("li");
    const strong = document.createElement("strong");
    strong.textContent = `${key}: `;
    li.append(strong, document.createTextNode(String(value ?? "—")));
    els.detailMeta.appendChild(li);
  });
  els.detailText.textContent = d.identifying_detail || "No detail provided.";

  const list = state.claims.find((c) => c.id === state.selectedId) || {};
  const status = list.status || d.status;
  els.approveBtn.disabled = status !== "pending";
  els.rejectBtn.disabled = status !== "pending";
  els.handoverBtn.disabled = !(status === "approved" && !itemReturned(list));
}

function setActionsDisabled(disabled) {
  els.approveBtn.disabled = disabled;
  els.rejectBtn.disabled = disabled;
  els.handoverBtn.disabled = disabled;
}

// Show an empty panel for the selected claim and keep the buttons disabled.
function showPlaceholder(id, message) {
  state.detail = null;
  els.claimDetail.classList.remove("hidden");
  els.detailTitle.textContent = `Claim #${id}`;
  els.detailMeta.innerHTML = "";
  els.detailText.textContent = message;
  setActionsDisabled(true);
}

async function openClaim(id) {
  state.selectedId = id;
  renderClaims();
  showPlaceholder(id, "Loading claim details...");

  let res;
  try {
    res = await apiRequest(`/staff/claims/${id}`);
  } catch (err) {
    if (state.selectedId !== id) return;
    showPlaceholder(id, "Could not load this claim.");
    showAlert("error", `Cannot reach the server: ${err.message}`);
    return;
  }

  // Another claim was selected while this one was loading: ignore this answer.
  if (state.selectedId !== id) return;

  if (!res.ok) {
    showPlaceholder(id, "Could not load this claim.");
    showAlert("error", errorText(res));
    return;
  }
  hideAlert();
  state.detail = res.data;
  renderDetail();
}

async function postAction(path, body, successMessage) {
  if (!state.detail) return;
  setActionsDisabled(true);
  try {
    const res = await apiRequest(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (!res.ok) {
      showAlert(res.status === 409 ? "warning" : "error", errorText(res));
      renderDetail();
      return;
    }
    await loadClaims();
    if (state.selectedId) await openClaim(state.selectedId);
    showAlert("success", successMessage);
  } catch (err) {
    showAlert("error", `Cannot reach the server: ${err.message}`);
    renderDetail();
  }
}

els.approveBtn.addEventListener("click", () =>
  postAction(`/staff/claims/${state.selectedId}/review`, { verified: true }, "Claim approved."));
els.rejectBtn.addEventListener("click", () =>
  postAction(`/staff/claims/${state.selectedId}/review`, { verified: false }, "Claim rejected."));
els.handoverBtn.addEventListener("click", () =>
  postAction(`/staff/claims/${state.selectedId}/handover`, {}, "Handover recorded. Item marked as returned."));

els.applySessionBtn.addEventListener("click", () => { state.apiBase = els.apiBaseInput.value.trim(); loadClaims(); });
els.refreshClaimsBtn.addEventListener("click", loadClaims);
els.statusFilter.addEventListener("change", renderClaims);

loadClaims();
