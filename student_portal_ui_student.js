const state = {
  apiBase: "",
  studentId: "1",
  foundItems: [],
  matches: [],
  selectedItem: null,
};

const DEMO_FOUND_ITEMS = [
  {
    id: 101,
    title: "Black Laptop Backpack",
    category: "Bags & Backpacks",
    location: "Main Library",
    item_date: "2026-11-20",
  },
  {
    id: 102,
    title: "Student ID Card",
    category: "IDs & Cards",
    location: "Engineering Building",
    item_date: "2026-11-21",
  },
  {
    id: 103,
    title: "Wireless Earbuds Case",
    category: "Electronics",
    location: "Student Center",
    item_date: "2026-11-22",
  },
  {
    id: 104,
    title: "Dorm & Lab Keyring",
    category: "Keys",
    location: "Lecture Hall B",
    item_date: "2026-11-19",
  },
];

const els = {
  apiBaseInput: document.getElementById("apiBaseInput"),
  studentIdInput: document.getElementById("studentIdInput"),
  applySessionBtn: document.getElementById("applySessionBtn"),
  sessionStatus: document.getElementById("sessionStatus"),
  globalAlert: document.getElementById("globalAlert"),
  tabButtons: Array.from(document.querySelectorAll(".tab-btn")),
  tabPanels: Array.from(document.querySelectorAll(".tab-panel")),
  refreshFoundBtn: document.getElementById("refreshFoundBtn"),
  filterCategory: document.getElementById("filterCategory"),
  filterLocation: document.getElementById("filterLocation"),
  filterKeyword: document.getElementById("filterKeyword"),
  clearFiltersBtn: document.getElementById("clearFiltersBtn"),
  foundItemsMeta: document.getElementById("foundItemsMeta"),
  foundItemsGrid: document.getElementById("foundItemsGrid"),
  matchesForm: document.getElementById("matchesForm"),
  lostReportIdInput: document.getElementById("lostReportIdInput"),
  browseAllFallbackBtn: document.getElementById("browseAllFallbackBtn"),
  matchesMeta: document.getElementById("matchesMeta"),
  matchesGrid: document.getElementById("matchesGrid"),
  claimForm: document.getElementById("claimForm"),
  claimFoundReportId: document.getElementById("claimFoundReportId"),
  selectedItemPreview: document.getElementById("selectedItemPreview"),
  identifyingDetailInput: document.getElementById("identifyingDetailInput"),
  claimFormError: document.getElementById("claimFormError"),
  submitClaimBtn: document.getElementById("submitClaimBtn"),
  resetClaimBtn: document.getElementById("resetClaimBtn"),
  claimReceiptCard: document.getElementById("claimReceiptCard"),
  claimReceiptJson: document.getElementById("claimReceiptJson"),
  reportForm: document.getElementById("reportForm"),
  reportKind: document.getElementById("reportKind"),
  reportTitle: document.getElementById("reportTitle"),
  reportCategory: document.getElementById("reportCategory"),
  reportLocation: document.getElementById("reportLocation"),
  reportDate: document.getElementById("reportDate"),
};

function showAlert(type, message) {
  els.globalAlert.className = `alert alert-${type}`;
  els.globalAlert.textContent = message;
  els.globalAlert.classList.remove("hidden");
}

function hideAlert() {
  els.globalAlert.classList.add("hidden");
  els.globalAlert.textContent = "";
}

function setActiveTab(tabName) {
  els.tabButtons.forEach((btn) => {
    const isSelected = btn.dataset.tab === tabName;
    btn.classList.toggle("active", isSelected);
    btn.setAttribute("aria-selected", String(isSelected));
  });
  els.tabPanels.forEach((panel) => {
    panel.classList.toggle("active", panel.id === `panel-${tabName}`);
  });
}

function buildUrl(path) {
  const base = state.apiBase.trim().replace(/\/+$/, "");
  return base ? `${base}${path}` : path;
}

function defaultHeaders(extra = {}) {
  const headers = { ...extra };
  if (state.studentId) {
    headers["X-Student-Id"] = String(state.studentId);
  }
  return headers;
}

async function apiRequest(path, options = {}) {
  const response = await fetch(buildUrl(path), {
    credentials: "include",
    ...options,
    headers: defaultHeaders(options.headers || {}),
  });

  let data = null;
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    data = await response.json();
  } else {
    const text = await response.text();
    data = text ? { message: text } : null;
  }

  return { ok: response.ok, status: response.status, data };
}

function normalizeListPayload(data) {
  if (Array.isArray(data)) return data;
  if (data && Array.isArray(data.items)) return data.items;
  if (data && Array.isArray(data.reports)) return data.reports;
  if (data && Array.isArray(data.matches)) return data.matches;
  return [];
}

function getFilteredFoundItems() {
  const cat = els.filterCategory.value.trim().toLowerCase();
  const loc = els.filterLocation.value.trim().toLowerCase();
  const kw = els.filterKeyword.value.trim().toLowerCase();

  return state.foundItems.filter((item) => {
    const itemCat = String(item.category || "").toLowerCase();
    const itemLoc = String(item.location || "").toLowerCase();
    const haystack = `${item.title || ""} ${item.category || ""} ${item.location || ""} ${item.id || ""}`.toLowerCase();

    if (cat && itemCat !== cat) return false;
    if (loc && itemLoc !== loc) return false;
    if (kw && !haystack.includes(kw)) return false;
    return true;
  });
}

function createItemCard(item, { rankIndex = null } = {}) {
  const card = document.createElement("article");
  card.className = "item-card";

  const top = document.createElement("div");
  top.className = "item-top";

  const title = document.createElement("h3");
  title.className = "item-title";
  title.textContent = item.title || `Found Item #${item.id}`;

  const badge = document.createElement("span");
  badge.className = rankIndex !== null ? "badge badge-rank" : "badge";
  badge.textContent = rankIndex !== null ? `Match #${rankIndex + 1}` : (item.category || "Found");

  top.append(title, badge);

  const list = document.createElement("ul");
  list.className = "meta-list";

  const fields = [
    ["Report ID", `#${item.id}`],
    ["Category", item.category || "—"],
    ["Location", item.location || "—"],
    ["Date Found", item.item_date || item.date || "—"],
  ];

  fields.forEach(([label, value]) => {
    const li = document.createElement("li");
    const strong = document.createElement("strong");
    strong.textContent = `${label}: `;
    li.append(strong, document.createTextNode(String(value)));
    list.appendChild(li);
  });

  const claimBtn = document.createElement("button");
  claimBtn.type = "button";
  claimBtn.className = "btn btn-primary";
  claimBtn.textContent = "Claim This Item";
  claimBtn.addEventListener("click", () => {
    openClaimForItem(item);
  });

  card.append(top, list, claimBtn);
  return card;
}

function renderFoundItems() {
  const filtered = getFilteredFoundItems();
  els.foundItemsGrid.innerHTML = "";
  els.foundItemsMeta.textContent = `Showing ${filtered.length} of ${state.foundItems.length} available found item(s).`;

  if (!filtered.length) {
    const empty = document.createElement("div");
    empty.className = "empty-state";
    empty.textContent = "No found items match the active filters.";
    els.foundItemsGrid.appendChild(empty);
    return;
  }

  filtered.forEach((item) => {
    els.foundItemsGrid.appendChild(createItemCard(item));
  });
}

async function loadFoundItems() {
  els.foundItemsMeta.textContent = "Loading available found items...";
  try {
    const res = await apiRequest("/reports/found");
    if (!res.ok) {
      if (res.status === 401 || res.status === 403) {
        showAlert("warning", `Session check returned HTTP ${res.status}. Showing sample listings until backend session is active.`);
        state.foundItems = DEMO_FOUND_ITEMS;
        renderFoundItems();
        return;
      }
      throw new Error(res.data?.error || res.data?.message || `HTTP ${res.status}`);
    }
    state.foundItems = normalizeListPayload(res.data);
    renderFoundItems();
  } catch (err) {
    state.foundItems = DEMO_FOUND_ITEMS;
    renderFoundItems();
    showAlert("info", `Backend /reports/found unreachable (${err.message}). Loaded local preview items so you can test filtering and claim selection.`);
  }
}

function renderMatches(lostReportId, items) {
  els.matchesGrid.innerHTML = "";

  if (!items.length) {
    els.matchesMeta.textContent = `No suggested matches found for Lost Report #${lostReportId}.`;
    const empty = document.createElement("div");
    empty.className = "empty-state";
    const msg = document.createElement("p");
    msg.textContent = "No matching found items are available right now.";
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "btn btn-secondary";
    btn.textContent = "Browse All Found Items";
    btn.addEventListener("click", () => setActiveTab("browse"));
    empty.append(msg, btn);
    els.matchesGrid.appendChild(empty);
    return;
  }

  els.matchesMeta.textContent = `Found ${items.length} ranked candidate(s) for Lost Report #${lostReportId} (ranked by location, closest item date, and ID).`;
  items.forEach((item, idx) => {
    els.matchesGrid.appendChild(createItemCard(item, { rankIndex: idx }));
  });
}

async function loadMatches(lostReportId) {
  els.matchesMeta.textContent = `Fetching suggested matches for Lost Report #${lostReportId}...`;
  try {
    const res = await apiRequest(`/reports/lost/${encodeURIComponent(lostReportId)}/matches`);
    if (res.status === 401 || res.status === 403) {
      showAlert("error", `Access denied (HTTP ${res.status}): verify your student session or report ownership.`);
      els.matchesMeta.textContent = `Unable to load matches (HTTP ${res.status}).`;
      els.matchesGrid.innerHTML = "";
      return;
    }
    if (!res.ok) {
      throw new Error(res.data?.error || res.data?.message || `HTTP ${res.status}`);
    }
    state.matches = normalizeListPayload(res.data);
    renderMatches(lostReportId, state.matches);
  } catch (err) {
    const fallbackMatches = DEMO_FOUND_ITEMS.slice(0, 2);
    renderMatches(lostReportId, fallbackMatches);
    showAlert("info", `Could not reach /reports/lost/${lostReportId}/matches (${err.message}). Showing sample ranked candidates.`);
  }
}

function updateSelectedItemPreview(item) {
  state.selectedItem = item || null;
  if (!item) {
    els.selectedItemPreview.classList.add("hidden");
    els.selectedItemPreview.textContent = "";
    return;
  }
  els.selectedItemPreview.classList.remove("hidden");
  els.selectedItemPreview.textContent =
    `Selected Found Item #${item.id}: ${item.title || "Untitled"} (${item.category || "General"} — ${item.location || "Campus"}, ${item.item_date || "N/A"})`;
}

function openClaimForItem(item) {
  els.claimFoundReportId.value = String(item.id);
  updateSelectedItemPreview(item);
  els.claimFormError.classList.add("hidden");
  setActiveTab("claim");
  els.identifyingDetailInput.focus();
}

async function handleClaimSubmit(event) {
  event.preventDefault();
  els.claimFormError.classList.add("hidden");
  els.claimFormError.textContent = "";

  const foundReportId = els.claimFoundReportId.value.trim();
  const identifyingDetail = els.identifyingDetailInput.value.trim();

  if (!foundReportId || Number(foundReportId) <= 0) {
    els.claimFormError.textContent = "Please enter a valid Found Report ID.";
    els.claimFormError.classList.remove("hidden");
    return;
  }

  if (!identifyingDetail) {
    els.claimFormError.textContent = "Identifying detail is required to prove ownership before submitting a claim.";
    els.claimFormError.classList.remove("hidden");
    els.identifyingDetailInput.focus();
    return;
  }

  els.submitClaimBtn.disabled = true;
  els.submitClaimBtn.textContent = "Submitting...";

  try {
    const res = await apiRequest(`/reports/found/${encodeURIComponent(foundReportId)}/claims`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ identifying_detail: identifyingDetail }),
    });

    if (res.status === 201 || res.ok) {
      showAlert("success", `Ownership claim submitted successfully (HTTP ${res.status}) for Found Item #${foundReportId}. Status: pending.`);
      els.claimReceiptCard.classList.remove("hidden");
      els.claimReceiptJson.textContent = JSON.stringify(
        res.data || { found_report_id: Number(foundReportId), status: "pending" },
        null,
        2
      );
      els.identifyingDetailInput.value = "";
      return;
    }

    if (res.status === 409) {
      showAlert("warning", res.data?.error || res.data?.message || "HTTP 409 Conflict: This item has already been returned or cannot be claimed.");
      return;
    }

    if (res.status === 401 || res.status === 403) {
      showAlert("error", `HTTP ${res.status}: Authentication or student role authorization failed.`);
      return;
    }

    showAlert("error", res.data?.error || res.data?.message || `Claim failed with HTTP ${res.status}.`);
  } catch (err) {
    showAlert("error", `Network error while submitting claim: ${err.message}`);
  } finally {
    els.submitClaimBtn.disabled = false;
    els.submitClaimBtn.textContent = "Submit Ownership Claim";
  }
}

function bindEvents() {
  els.tabButtons.forEach((btn) => {
    btn.addEventListener("click", () => setActiveTab(btn.dataset.tab));
  });

  els.applySessionBtn.addEventListener("click", () => {
    state.apiBase = els.apiBaseInput.value.trim();
    state.studentId = els.studentIdInput.value.trim() || "1";
    els.sessionStatus.textContent = `Student #${state.studentId}`;
    els.sessionStatus.className = "status-pill status-ok";
    hideAlert();
    loadFoundItems();
  });

  els.refreshFoundBtn.addEventListener("click", loadFoundItems);
  els.filterCategory.addEventListener("change", renderFoundItems);
  els.filterLocation.addEventListener("change", renderFoundItems);
  els.filterKeyword.addEventListener("input", renderFoundItems);

  els.clearFiltersBtn.addEventListener("click", () => {
    els.filterCategory.value = "";
    els.filterLocation.value = "";
    els.filterKeyword.value = "";
    renderFoundItems();
  });

  els.matchesForm.addEventListener("submit", (e) => {
    e.preventDefault();
    const reportId = els.lostReportIdInput.value.trim();
    if (!reportId || Number(reportId) <= 0) {
      showAlert("warning", "Please enter a valid Lost Report ID.");
      return;
    }
    hideAlert();
    loadMatches(reportId);
  });

  els.browseAllFallbackBtn.addEventListener("click", () => {
    setActiveTab("browse");
    loadFoundItems();
  });

  els.claimFoundReportId.addEventListener("input", () => {
    const idNum = Number(els.claimFoundReportId.value);
    const matched = [...state.foundItems, ...state.matches].find((x) => Number(x.id) === idNum);
    updateSelectedItemPreview(matched || null);
  });

  els.claimForm.addEventListener("submit", handleClaimSubmit);
  els.reportForm.addEventListener("submit", async (event) => {
    event.preventDefault();

    const reportData = {
      kind: els.reportKind.value,
      title: els.reportTitle.value.trim(),
      category: els.reportCategory.value,
      location: els.reportLocation.value,
      item_date: els.reportDate.value
    };

    if (!reportData.kind || !reportData.title ||
        !reportData.category || !reportData.location ||
        !reportData.item_date) {
      showAlert("warning", "Please complete all required fields.");
      return;
    }

    try {
      const res = await apiRequest(`/reports/${reportData.kind}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(reportData)
      });

      if (res.ok) {
        showAlert("success", `Report #${res.data.id} saved.`);
        if (reportData.kind === "lost") {
          els.lostReportIdInput.value = res.data.id;
        }
        els.reportForm.reset();
    
      } else {
        showAlert("error", res.data?.error || "Failed to submit report.");
      }
    } catch (err) {
      showAlert("error", `Network error: ${err.message}`);
    }
  });
  els.resetClaimBtn.addEventListener("click", () => {
    els.claimFoundReportId.value = "";
    els.identifyingDetailInput.value = "";
    els.claimFormError.classList.add("hidden");
    updateSelectedItemPreview(null);
  });
}

bindEvents();
loadFoundItems();
