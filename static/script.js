/* JWASH — Frontend application wired to Flask + SQLite backend */

const CATEGORIES = [
  "All",
  "Shirts",
  "T-Shirts",
  "Trousers & Jeans",
  "Bedding & Towels",
  "Ethnic & Winter",
  "Other",
];

const STAGES = ["pending", "received", "ready", "delivered"];
const STAGE_LABELS = {
  pending: "Submitted",
  received: "Received",
  ready: "Ready",
  delivered: "Delivered",
};
const STAGE_FULL_LABELS = {
  pending: "Submitted — waiting for staff",
  received: "Received by laundry",
  ready: "Ready for pickup",
  delivered: "Delivered",
};
const NEXT_STAGE = {
  pending: "received",
  received: "ready",
  ready: "delivered",
};

const state = {
  user: null,
  garments: [],
  orders: [],
  staffOrders: [],
  staffStats: null,
  wardrobeCategory: "All",
  wardrobeSearch: "",
  orderCategory: "All",
  selectedGarmentIds: new Set(),
  myOrdersFilter: "all",
  activeTab: null,
};

// ------------------ API & UI helpers ------------------

async function api(url, options = {}) {
  const opts = {
    credentials: "same-origin",
    ...options,
  };
  if (opts.body && !(opts.body instanceof FormData) && typeof opts.body !== "string") {
    opts.headers = { "Content-Type": "application/json", ...(opts.headers || {}) };
    opts.body = JSON.stringify(opts.body);
  }
  const res = await fetch(url, opts);
  let data = null;
  const contentType = res.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    data = await res.json();
  }
  if (!res.ok) {
    const errMsg = (data && data.error) || `Request failed (${res.status})`;
    const err = new Error(errMsg);
    err.status = res.status;
    throw err;
  }
  return data;
}

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str == null ? "" : String(str);
  return div.innerHTML;
}

function formatDate(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  return (
    d.toLocaleDateString(undefined, { day: "numeric", month: "short" }) +
    " " +
    d.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" })
  );
}

function showToast(message, type = "info") {
  const container = document.getElementById("toast-container");
  const toast = document.createElement("div");
  toast.className = "toast" + (type !== "info" ? " " + type : "");
  toast.textContent = message;
  container.appendChild(toast);
  setTimeout(() => {
    toast.remove();
  }, 3400);
}

// ------------------ Modal ------------------

const modalBackdrop = document.getElementById("modal-backdrop");
const modalTitle = document.getElementById("modal-title");
const modalBody = document.getElementById("modal-body");

function openModal(title, contentNodeOrHtml) {
  modalTitle.textContent = title;
  modalBody.innerHTML = "";
  if (typeof contentNodeOrHtml === "string") {
    modalBody.innerHTML = contentNodeOrHtml;
  } else {
    modalBody.appendChild(contentNodeOrHtml);
  }
  modalBackdrop.hidden = false;
}

function closeModal() {
  modalBackdrop.hidden = true;
  modalBody.innerHTML = "";
}

document.getElementById("modal-close-btn").addEventListener("click", closeModal);
modalBackdrop.addEventListener("click", (e) => {
  if (e.target === modalBackdrop) closeModal();
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && !modalBackdrop.hidden) closeModal();
});

function openImageLightbox(src, caption) {
  const wrap = document.createElement("div");
  wrap.innerHTML =
    `<img class="lightbox-img" src="${escapeHtml(src)}" alt="${escapeHtml(caption)}">` +
    `<p style="margin:10px 0 0 0;font-weight:600;text-align:center;">${escapeHtml(caption)}</p>`;
  openModal("Garment Photo", wrap);
}

function openQrModal(order) {
  const wrap = document.createElement("div");
  wrap.className = "qr-modal-wrap";
  wrap.innerHTML =
    `<img src="${escapeHtml(order.qrUrl)}" alt="QR Code for ${escapeHtml(order.key)}">` +
    `<p class="mono" style="margin:12px 0 4px 0;font-weight:700;">${escapeHtml(order.key)}</p>` +
    `<p style="margin:0;color:var(--text-muted);font-size:0.85rem;">Laundry ID <b>${escapeHtml(order.laundryId)}</b> &middot; ${escapeHtml(order.studentName)} (${escapeHtml(order.room)})</p>`;
  openModal("Laundry Ticket QR", wrap);
}

// ------------------ Auth & Navigation ------------------

const studentRoleBtn = document.getElementById("role-student");
const staffRoleBtn = document.getElementById("role-staff");
const studentPanel = document.getElementById("student-auth-panel");
const staffPanel = document.getElementById("staff-auth-panel");
const modeSigninBtn = document.getElementById("mode-signin-btn");
const modeRegisterBtn = document.getElementById("mode-register-btn");
const studentSigninForm = document.getElementById("student-signin-form");
const studentRegisterForm = document.getElementById("student-register-form");
const studentAuthError = document.getElementById("student-auth-error");
const staffAuthError = document.getElementById("staff-auth-error");

function setAuthRole(role) {
  studentRoleBtn.classList.toggle("active", role === "student");
  staffRoleBtn.classList.toggle("active", role === "staff");
  studentPanel.hidden = role !== "student";
  staffPanel.hidden = role !== "staff";
  studentAuthError.hidden = true;
  staffAuthError.hidden = true;
}

function setStudentAuthMode(mode) {
  const isSignin = mode === "signin";
  modeSigninBtn.classList.toggle("active", isSignin);
  modeRegisterBtn.classList.toggle("active", !isSignin);
  studentSigninForm.hidden = !isSignin;
  studentRegisterForm.hidden = isSignin;
  studentAuthError.hidden = true;
}

studentRoleBtn.addEventListener("click", () => setAuthRole("student"));
staffRoleBtn.addEventListener("click", () => setAuthRole("staff"));
modeSigninBtn.addEventListener("click", () => setStudentAuthMode("signin"));
modeRegisterBtn.addEventListener("click", () => setStudentAuthMode("register"));

document.getElementById("demo-student-btn").addEventListener("click", () => {
  setStudentAuthMode("signin");
  document.getElementById("signin-laundryid").value = "2464";
  document.getElementById("signin-password").value = "student123";
});

document.getElementById("demo-staff-btn").addEventListener("click", () => {
  document.getElementById("staff-username").value = "staff";
  document.getElementById("staff-password").value = "staff123";
});

studentSigninForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  studentAuthError.hidden = true;
  try {
    const res = await api("/api/auth/login", {
      method: "POST",
      body: {
        role: "student",
        laundryId: document.getElementById("signin-laundryid").value.trim(),
        password: document.getElementById("signin-password").value,
      },
    });
    onAuthenticated(res.user);
    showToast(`Welcome back, ${res.user.name}!`, "success");
  } catch (err) {
    studentAuthError.textContent = err.message;
    studentAuthError.hidden = false;
  }
});

studentRegisterForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  studentAuthError.hidden = true;
  try {
    const res = await api("/api/auth/register", {
      method: "POST",
      body: {
        name: document.getElementById("reg-name").value.trim(),
        room: document.getElementById("reg-room").value.trim(),
        laundryId: document.getElementById("reg-laundryid").value.trim(),
        password: document.getElementById("reg-password").value,
      },
    });
    onAuthenticated(res.user);
    showToast("Student account created!", "success");
  } catch (err) {
    studentAuthError.textContent = err.message;
    studentAuthError.hidden = false;
  }
});

document.getElementById("staff-signin-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  staffAuthError.hidden = true;
  try {
    const res = await api("/api/auth/login", {
      method: "POST",
      body: {
        role: "staff",
        username: document.getElementById("staff-username").value.trim(),
        password: document.getElementById("staff-password").value,
      },
    });
    onAuthenticated(res.user);
    showToast("Signed in to Staff Desk", "success");
  } catch (err) {
    staffAuthError.textContent = err.message;
    staffAuthError.hidden = false;
  }
});

async function logout() {
  try {
    await api("/api/auth/logout", { method: "POST" });
  } catch (_err) {
    // clear client state regardless
  }
  state.user = null;
  state.garments = [];
  state.orders = [];
  state.staffOrders = [];
  state.selectedGarmentIds.clear();
  document.querySelectorAll(".view").forEach((v) => v.classList.remove("active"));
  document.getElementById("view-login").classList.add("active");
  document.getElementById("slot-banner").hidden = true;
  document.getElementById("tabs").innerHTML = "";
  showToast("Signed out");
}

const STUDENT_TABS = [
  ["wardrobe", "Wardrobe"],
  ["neworder", "New Order"],
  ["myorders", "My Orders"],
  ["lostfound", "Lost & Found"],
];

const STAFF_TABS = [
  ["staffdesk", "Staff Desk"],
  ["lostfound", "Lost & Found"],
];

function renderTabs() {
  const tabsEl = document.getElementById("tabs");
  tabsEl.innerHTML = "";
  if (!state.user) return;

  const list = state.user.role === "student" ? STUDENT_TABS : STAFF_TABS;
  for (const [id, label] of list) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "tab" + (state.activeTab === id ? " active" : "");
    btn.dataset.tab = id;
    btn.textContent = label;
    btn.addEventListener("click", () => switchView(id));
    tabsEl.appendChild(btn);
  }

  const switchBtn = document.createElement("button");
  switchBtn.type = "button";
  switchBtn.className = "tab tab-switch";
  switchBtn.textContent =
    state.user.role === "student"
      ? `Sign out (${state.user.laundryId})`
      : `Sign out (${state.user.username})`;
  switchBtn.addEventListener("click", logout);
  tabsEl.appendChild(switchBtn);
}

function renderSlotBanner() {
  const banner = document.getElementById("slot-banner");
  if (!state.user || state.user.role !== "student") {
    banner.hidden = true;
    return;
  }

  const days = state.user.slotDays;
  const today = new Date().toLocaleDateString("en-US", { weekday: "long" });
  const weekDays = [
    ["Mon", "Monday"],
    ["Tue", "Tuesday"],
    ["Wed", "Wednesday"],
    ["Thu", "Thursday"],
    ["Fri", "Friday"],
    ["Sat", "Saturday"],
    ["Sun", "Sunday"],
  ];

  let statusMsg = "";
  if (today === "Sunday") {
    statusMsg = '<span class="slot-warning">Today is Sunday — laundry point is closed campus-wide.</span>';
  } else if (days.includes(today)) {
    statusMsg = '<span class="slot-ok">Today is your scheduled pickup/dropoff slot!</span>';
  } else {
    statusMsg = '<span class="slot-warning">Today is not your slot day.</span>';
  }

  const stripHtml = weekDays
    .map(([short, full]) => {
      const classes = ["day-chip"];
      if (full === "Sunday") classes.push("sunday");
      else if (days.includes(full)) classes.push("slot-day");
      if (full === today) classes.push("today");
      return `<span class="${classes.join(" ")}" title="${full}">${short}</span>`;
    })
    .join("");

  banner.innerHTML =
    `<div class="slot-info">` +
      `<div>Laundry ID <b class="mono">${escapeHtml(state.user.laundryId)}</b> &middot; <b>${escapeHtml(state.user.name)}</b> (${escapeHtml(state.user.room)}) &middot; Slot: <b>${escapeHtml(days)}</b></div>` +
      `<div>${statusMsg}</div>` +
    `</div>` +
    `<div class="slot-banner-right">` +
      `<div class="week-strip" aria-label="Weekly laundry schedule">${stripHtml}</div>` +
      `<button type="button" class="btn btn-ghost btn-sm" id="edit-profile-btn">Edit Room</button>` +
    `</div>`;

  banner.hidden = false;
  document.getElementById("edit-profile-btn").addEventListener("click", openProfileModal);
}

function openProfileModal() {
  const form = document.createElement("form");
  form.innerHTML =
    `<label class="field"><span>Full Name</span><input type="text" id="prof-name" value="${escapeHtml(state.user.name)}" required></label>` +
    `<label class="field"><span>Room / Hostel No.</span><input type="text" id="prof-room" value="${escapeHtml(state.user.room)}" required></label>` +
    `<button type="submit" class="btn btn-primary btn-block">Save Changes</button>`;

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const res = await api("/api/auth/profile", {
        method: "PATCH",
        body: {
          name: form.querySelector("#prof-name").value.trim(),
          room: form.querySelector("#prof-room").value.trim(),
        },
      });
      state.user = res.user;
      renderSlotBanner();
      closeModal();
      showToast("Profile updated", "success");
    } catch (err) {
      showToast(err.message, "error");
    }
  });
  openModal("Update Student Details", form);
}

function onAuthenticated(user) {
  state.user = user;
  const defaultTab = user.role === "student" ? "wardrobe" : "staffdesk";
  document.getElementById("lookup-my-id-btn").hidden = user.role !== "student";
  renderSlotBanner();
  switchView(defaultTab);
}

async function switchView(tabId) {
  state.activeTab = tabId;
  renderTabs();
  document.querySelectorAll(".view").forEach((v) => v.classList.remove("active"));
  document.getElementById("view-" + tabId).classList.add("active");

  if (tabId === "wardrobe") await loadGarments();
  if (tabId === "neworder") {
    await loadGarments();
    renderOrderPicker();
  }
  if (tabId === "myorders") await loadMyOrders();
  if (tabId === "staffdesk") await loadStaffDesk();
}

// ------------------ Wardrobe ------------------

const garmentForm = document.getElementById("garment-form");
const garmentPhotoInput = document.getElementById("input-garment-photo");
const garmentDropzone = document.getElementById("garment-dropzone");
const garmentPreview = document.getElementById("garment-photo-preview");
const garmentDropInner = document.getElementById("garment-dropzone-inner");
const garmentFileMeta = document.getElementById("garment-file-meta");

function previewSelectedFile(file) {
  if (!file) return;
  const reader = new FileReader();
  reader.onload = () => {
    garmentPreview.src = reader.result;
    garmentPreview.hidden = false;
    garmentDropInner.hidden = true;
    const sizeKb = Math.max(1, Math.round(file.size / 1024));
    garmentFileMeta.textContent = `${file.name} (${sizeKb} KB)`;
    garmentFileMeta.hidden = false;
  };
  reader.readAsDataURL(file);
}

garmentPhotoInput.addEventListener("change", () => {
  previewSelectedFile(garmentPhotoInput.files[0]);
});

garmentDropzone.addEventListener("dragover", (e) => {
  e.preventDefault();
  garmentDropzone.classList.add("dragover");
});
garmentDropzone.addEventListener("dragleave", () => {
  garmentDropzone.classList.remove("dragover");
});
garmentDropzone.addEventListener("drop", (e) => {
  e.preventDefault();
  garmentDropzone.classList.remove("dragover");
  if (e.dataTransfer.files && e.dataTransfer.files[0]) {
    garmentPhotoInput.files = e.dataTransfer.files;
    previewSelectedFile(e.dataTransfer.files[0]);
  }
});

garmentForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const submitBtn = document.getElementById("garment-submit-btn");
  const name = document.getElementById("input-garment-name").value.trim();
  const category = document.getElementById("input-garment-category").value;
  const color = document.getElementById("input-garment-color").value.trim();
  const file = garmentPhotoInput.files[0];

  if (!name || !file) {
    showToast("Add a garment name and photo first", "error");
    return;
  }

  const fd = new FormData();
  fd.append("name", name);
  fd.append("category", category);
  fd.append("color", color);
  fd.append("photo", file);

  submitBtn.disabled = true;
  submitBtn.textContent = "Uploading...";
  try {
    await api("/api/garments", { method: "POST", body: fd });
    garmentForm.reset();
    garmentPreview.hidden = true;
    garmentDropInner.hidden = false;
    garmentFileMeta.hidden = true;
    await loadGarments();
    showToast("Garment added to wardrobe", "success");
  } catch (err) {
    showToast(err.message, "error");
  } finally {
    submitBtn.disabled = false;
    submitBtn.textContent = "Add to Wardrobe";
  }
});

document.getElementById("wardrobe-search").addEventListener("input", (e) => {
  state.wardrobeSearch = e.target.value.trim().toLowerCase();
  renderWardrobe();
});

async function loadGarments() {
  try {
    const res = await api("/api/garments");
    state.garments = res.garments || [];
    renderWardrobe();
  } catch (err) {
    showToast(err.message, "error");
  }
}

function renderCategoryPills(containerId, activeCategory, onPick) {
  const wrap = document.getElementById(containerId);
  wrap.innerHTML = "";
  for (const cat of CATEGORIES) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "pill-btn" + (activeCategory === cat ? " active" : "");
    btn.textContent = cat;
    btn.addEventListener("click", () => onPick(cat));
    wrap.appendChild(btn);
  }
}

function filterGarments(category, query) {
  return state.garments.filter((g) => {
    const matchCat = category === "All" || g.category === category;
    const matchQ =
      !query ||
      g.name.toLowerCase().includes(query) ||
      (g.color && g.color.toLowerCase().includes(query));
    return matchCat && matchQ;
  });
}

function renderWardrobe() {
  renderCategoryPills("wardrobe-category-pills", state.wardrobeCategory, (cat) => {
    state.wardrobeCategory = cat;
    renderWardrobe();
  });

  document.getElementById("wardrobe-count").textContent = String(state.garments.length);
  const grid = document.getElementById("wardrobe-grid");
  const empty = document.getElementById("wardrobe-empty");
  grid.innerHTML = "";

  const list = filterGarments(state.wardrobeCategory, state.wardrobeSearch);
  if (list.length === 0) {
    empty.hidden = false;
    return;
  }
  empty.hidden = true;

  for (const g of list) {
    const card = document.createElement("div");
    card.className = "garment-card";
    card.innerHTML =
      `<div class="garment-thumb-wrap">` +
        `<img src="${escapeHtml(g.photoUrl)}" alt="${escapeHtml(g.name)}">` +
        `<button type="button" class="garment-delete-btn" title="Remove from wardrobe" aria-label="Remove ${escapeHtml(g.name)}">&times;</button>` +
      `</div>` +
      `<div class="garment-meta">` +
        `<div class="garment-name">${escapeHtml(g.name)}</div>` +
        `<div class="garment-tags">` +
          `<span class="garment-tag">${escapeHtml(g.category)}</span>` +
          (g.color ? `<span class="garment-tag">${escapeHtml(g.color)}</span>` : "") +
        `</div>` +
      `</div>`;

    card.querySelector("img").addEventListener("click", () => openImageLightbox(g.photoUrl, g.name));
    card.querySelector(".garment-delete-btn").addEventListener("click", async (e) => {
      e.stopPropagation();
      try {
        await api(`/api/garments/${encodeURIComponent(g.id)}`, { method: "DELETE" });
        state.selectedGarmentIds.delete(g.id);
        await loadGarments();
        showToast(`Removed "${g.name}" from wardrobe`);
      } catch (err) {
        showToast(err.message, "error");
      }
    });

    grid.appendChild(card);
  }
}

// ------------------ New Order ------------------

function updateSelectionSummary() {
  const n = state.selectedGarmentIds.size;
  document.getElementById("order-selection-summary").textContent =
    `${n} garment${n === 1 ? "" : "s"} selected`;
}

function renderOrderPicker() {
  renderCategoryPills("order-category-pills", state.orderCategory, (cat) => {
    state.orderCategory = cat;
    renderOrderPicker();
  });

  const grid = document.getElementById("order-garment-picker");
  const empty = document.getElementById("order-picker-empty");
  grid.innerHTML = "";

  const list = filterGarments(state.orderCategory, "");
  if (state.garments.length === 0) {
    empty.hidden = false;
    updateSelectionSummary();
    return;
  }
  empty.hidden = list.length > 0;

  for (const g of list) {
    const isSelected = state.selectedGarmentIds.has(g.id);
    const card = document.createElement("div");
    card.className = "garment-card" + (isSelected ? " selected" : "");
    card.innerHTML =
      `<div class="garment-thumb-wrap">` +
        `<img src="${escapeHtml(g.photoUrl)}" alt="${escapeHtml(g.name)}">` +
      `</div>` +
      `<div class="garment-meta">` +
        `<div class="garment-name">${escapeHtml(g.name)}</div>` +
        `<div class="garment-tags"><span class="garment-tag">${escapeHtml(g.category)}</span></div>` +
        `<div class="garment-check">${isSelected ? "SELECTED" : ""}</div>` +
      `</div>`;

    card.addEventListener("click", () => {
      const checkDiv = card.querySelector(".garment-check");
      if (state.selectedGarmentIds.has(g.id)) {
        state.selectedGarmentIds.delete(g.id);
        card.classList.remove("selected");
        checkDiv.textContent = "";
      } else {
        state.selectedGarmentIds.add(g.id);
        card.classList.add("selected");
        checkDiv.textContent = "SELECTED";
      }
      updateSelectionSummary();
    });

    grid.appendChild(card);
  }
  updateSelectionSummary();
}

document.getElementById("order-select-all-btn").addEventListener("click", () => {
  for (const g of filterGarments(state.orderCategory, "")) {
    state.selectedGarmentIds.add(g.id);
  }
  renderOrderPicker();
});

document.getElementById("order-clear-btn").addEventListener("click", () => {
  state.selectedGarmentIds.clear();
  renderOrderPicker();
});

document.getElementById("create-order-btn").addEventListener("click", async () => {
  if (state.selectedGarmentIds.size === 0) {
    showToast("Pick at least one garment first", "error");
    return;
  }

  const btn = document.getElementById("create-order-btn");
  const notesInput = document.getElementById("order-notes-input");
  btn.disabled = true;
  btn.textContent = "Submitting...";

  try {
    const res = await api("/api/orders", {
      method: "POST",
      body: {
        garmentIds: Array.from(state.selectedGarmentIds),
        notes: notesInput.value.trim(),
      },
    });
    state.selectedGarmentIds.clear();
    notesInput.value = "";
    renderOrderPicker();

    const slot = document.getElementById("order-preview-slot");
    slot.innerHTML = '<h3 style="margin-bottom:10px;">Latest Ticket Generated</h3>';
    slot.appendChild(makeTicket(res.order, { allowCancel: true, onChanged: loadMyOrders }));
    showToast(`Order ${res.order.key} submitted!`, "success");
  } catch (err) {
    showToast(err.message, "error");
  } finally {
    btn.disabled = false;
    btn.textContent = "Submit for Pickup";
  }
});

// ------------------ Ticket Component ------------------

function makeTicket(order, opts = {}) {
  const el = document.createElement("div");
  el.className = "ticket";

  const hasLost = Boolean(order.lostReport);
  const lostResolved = hasLost && order.lostReport.status === "resolved";
  const statusClass = hasLost
    ? lostResolved
      ? "status-resolved"
      : "status-lost"
    : "status-" + order.stage;
  const statusText = hasLost
    ? `Lost claim: ${order.lostReport.status}`
    : STAGE_FULL_LABELS[order.stage] || order.stage;

  const stageIdx = STAGES.indexOf(order.stage);
  const stepperHtml = STAGES.map((st, idx) => {
    const cls = ["stage-step"];
    if (idx < stageIdx) cls.push("done");
    if (idx === stageIdx) cls.push("current");
    return `<div class="${cls.join(" ")}">${STAGE_LABELS[st]}</div>`;
  }).join("");

  const items = order.garments || [];
  const thumbsHtml = items
    .map(
      (g) =>
        `<button type="button" class="ticket-garment-item" data-photo="${escapeHtml(g.photoUrl)}" data-name="${escapeHtml(g.name)}">` +
          `<img class="ticket-garment-thumb" src="${escapeHtml(g.photoUrl)}" alt="${escapeHtml(g.name)}">` +
          `<span>${escapeHtml(g.name)}</span>` +
        `</button>`
    )
    .join("");

  const cancelBtnHtml =
    opts.allowCancel && order.stage === "pending" && !hasLost
      ? `<button type="button" class="btn btn-danger btn-sm cancel-order-btn">Cancel Order</button>`
      : "";

  const notesHtml = order.notes
    ? `<div class="ticket-notes">Note: ${escapeHtml(order.notes)}</div>`
    : "";

  const lostSummaryHtml = hasLost
    ? `<div class="lost-report-box ${lostResolved ? "resolved" : ""}" style="margin-top:10px;">` +
        `<b>Lost Report (${escapeHtml(order.lostReport.status)}):</b> ${escapeHtml(order.lostReport.note)}` +
        (order.lostReport.staffNote
          ? `<div style="margin-top:4px;"><b>Staff update:</b> ${escapeHtml(order.lostReport.staffNote)}</div>`
          : "") +
      `</div>`
    : "";

  el.innerHTML =
    `<div class="ticket-stub">` +
      `<span class="token-label">LAUNDRY ID</span>` +
      `<span class="token-number">${escapeHtml(order.laundryId)}</span>` +
      `<button type="button" class="qr-stub-btn" title="Enlarge QR Code">` +
        `<img src="${escapeHtml(order.qrUrl)}" alt="QR ${escapeHtml(order.key)}">` +
      `</button>` +
      `<span class="token-order-key">${escapeHtml(order.key)}</span>` +
    `</div>` +
    `<div class="ticket-body">` +
      `<div class="ticket-top-row">` +
        `<div>` +
          `<div class="ticket-name">${escapeHtml(order.studentName)} &middot; Room ${escapeHtml(order.room)}</div>` +
          `<div class="ticket-meta">Submitted ${escapeHtml(formatDate(order.createdAt))} &middot; ${items.length} item(s) &middot; Slot: ${escapeHtml(order.slotDays)}</div>` +
        `</div>` +
        `<span class="status-pill ${statusClass}">${escapeHtml(statusText)}</span>` +
      `</div>` +
      notesHtml +
      `<div class="ticket-garment-row">${thumbsHtml}</div>` +
      `<div class="stage-stepper">${stepperHtml}</div>` +
      lostSummaryHtml +
      (cancelBtnHtml ? `<div class="ticket-footer-row"><span></span>${cancelBtnHtml}</div>` : "") +
    `</div>`;

  el.querySelector(".qr-stub-btn").addEventListener("click", () => openQrModal(order));
  el.querySelectorAll(".ticket-garment-item").forEach((btn) => {
    btn.addEventListener("click", () => openImageLightbox(btn.dataset.photo, btn.dataset.name));
  });

  const cancelBtn = el.querySelector(".cancel-order-btn");
  if (cancelBtn) {
    cancelBtn.addEventListener("click", async () => {
      try {
        await api(`/api/orders/${encodeURIComponent(order.key)}`, { method: "DELETE" });
        showToast(`Cancelled order ${order.key}`);
        if (opts.onChanged) await opts.onChanged();
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  }

  return el;
}

// ------------------ My Orders ------------------

const MY_ORDER_FILTERS = [
  ["all", "All"],
  ["active", "Active"],
  ["ready", "Ready for Pickup"],
  ["delivered", "Delivered"],
  ["lost", "Lost Claims"],
];

async function loadMyOrders() {
  try {
    const res = await api("/api/orders");
    state.orders = res.orders || [];
    renderMyOrders();
  } catch (err) {
    showToast(err.message, "error");
  }
}

function renderMyOrders() {
  const pillsWrap = document.getElementById("myorders-stage-pills");
  pillsWrap.innerHTML = "";
  for (const [val, label] of MY_ORDER_FILTERS) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "pill-btn" + (state.myOrdersFilter === val ? " active" : "");
    btn.textContent = label;
    btn.addEventListener("click", () => {
      state.myOrdersFilter = val;
      renderMyOrders();
    });
    pillsWrap.appendChild(btn);
  }

  const listEl = document.getElementById("order-list");
  const empty = document.getElementById("myorders-empty");
  listEl.innerHTML = "";

  const filtered = state.orders.filter((o) => {
    if (state.myOrdersFilter === "active") return o.stage === "pending" || o.stage === "received";
    if (state.myOrdersFilter === "ready") return o.stage === "ready";
    if (state.myOrdersFilter === "delivered") return o.stage === "delivered";
    if (state.myOrdersFilter === "lost") return Boolean(o.lostReport);
    return true;
  });

  if (filtered.length === 0) {
    empty.hidden = false;
    return;
  }
  empty.hidden = true;

  for (const order of filtered) {
    listEl.appendChild(makeTicket(order, { allowCancel: true, onChanged: loadMyOrders }));
  }
}

// ------------------ Lost & Found ------------------

const lookupInput = document.getElementById("lookup-input");
const lookupResult = document.getElementById("lookup-result");

document.getElementById("lookup-btn").addEventListener("click", doLookup);
lookupInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter") doLookup();
});
document.getElementById("lookup-my-id-btn").addEventListener("click", () => {
  if (state.user && state.user.laundryId) {
    lookupInput.value = state.user.laundryId;
    doLookup();
  }
});

async function doLookup() {
  const query = lookupInput.value.trim();
  lookupResult.innerHTML = "";
  if (!query) return;

  try {
    const res = await api(`/api/orders/lookup?laundryId=${encodeURIComponent(query)}`);
    const matches = res.orders || [];
    if (matches.length === 0) {
      lookupResult.innerHTML = `<p class="not-found">No orders found for Laundry ID "${escapeHtml(query)}".</p>`;
      return;
    }

    for (const order of matches) {
      lookupResult.appendChild(makeTicket(order));
      lookupResult.appendChild(buildLostForm(order));
    }
  } catch (err) {
    lookupResult.innerHTML = `<p class="not-found">${escapeHtml(err.message)}</p>`;
  }
}

function buildLostForm(order) {
  const wrap = document.createElement("div");
  wrap.className = "lost-form";

  if (order.lostReport) {
    const missingItems = (order.garments || [])
      .filter((g) => order.lostReport.garmentIds.includes(g.id))
      .map((g) => escapeHtml(g.name))
      .join(", ");
    const resolved = order.lostReport.status === "resolved";
    wrap.innerHTML =
      `<div class="lost-report-box ${resolved ? "resolved" : ""}">` +
        `<b>Status: ${escapeHtml(order.lostReport.status.toUpperCase())}</b> &middot; Missing: ${missingItems || "Garment"}<br>` +
        `Report: "${escapeHtml(order.lostReport.note)}"` +
        (order.lostReport.staffNote ? `<br>Staff note: "${escapeHtml(order.lostReport.staffNote)}"` : "") +
      `</div>`;
    return wrap;
  }

  const items = order.garments || [];
  wrap.innerHTML =
    `<span class="garment-pick-label">Select which garment is missing from order <span class="mono">${escapeHtml(order.key)}</span>:</span>` +
    `<div class="wardrobe-grid selectable" id="lost-picker-${escapeHtml(order.key)}"></div>` +
    `<textarea id="lost-note-${escapeHtml(order.key)}" placeholder="Describe what happened (e.g. received bag on Saturday without the blue shirt)..."></textarea>` +
    `<button type="button" class="btn btn-secondary" id="lost-submit-${escapeHtml(order.key)}">File Lost Report</button>`;

  const picker = wrap.querySelector(`#lost-picker-${CSS.escape(order.key)}`);
  const pickedIds = new Set();

  for (const g of items) {
    const card = document.createElement("div");
    card.className = "garment-card";
    card.innerHTML =
      `<div class="garment-thumb-wrap"><img src="${escapeHtml(g.photoUrl)}" alt="${escapeHtml(g.name)}"></div>` +
      `<div class="garment-meta">` +
        `<div class="garment-name">${escapeHtml(g.name)}</div>` +
        `<div class="garment-check"></div>` +
      `</div>`;

    card.addEventListener("click", () => {
      const checkDiv = card.querySelector(".garment-check");
      if (pickedIds.has(g.id)) {
        pickedIds.delete(g.id);
        card.classList.remove("selected");
        checkDiv.textContent = "";
      } else {
        pickedIds.add(g.id);
        card.classList.add("selected");
        checkDiv.textContent = "MISSING";
      }
    });
    picker.appendChild(card);
  }

  wrap.querySelector(`#lost-submit-${CSS.escape(order.key)}`).addEventListener("click", async () => {
    const note = wrap.querySelector(`#lost-note-${CSS.escape(order.key)}`).value.trim();
    if (pickedIds.size === 0 || !note) {
      showToast("Select the missing garment(s) and write what happened", "error");
      return;
    }
    try {
      await api(`/api/orders/${encodeURIComponent(order.key)}/lost-report`, {
        method: "POST",
        body: { garmentIds: Array.from(pickedIds), note },
      });
      showToast("Lost report filed", "success");
      await doLookup();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  return wrap;
}

// ------------------ Staff Desk ------------------

const staffSearchInput = document.getElementById("staff-search-input");
const staffStageFilter = document.getElementById("staff-stage-filter");
const staffLostOnly = document.getElementById("staff-lost-only");

staffSearchInput.addEventListener("input", loadStaffDesk);
staffStageFilter.addEventListener("change", loadStaffDesk);
staffLostOnly.addEventListener("change", loadStaffDesk);
document.getElementById("staff-refresh-btn").addEventListener("click", loadStaffDesk);

async function loadStaffDesk() {
  const params = new URLSearchParams();
  const q = staffSearchInput.value.trim();
  const stage = staffStageFilter.value;
  const lostOnly = staffLostOnly.checked;
  if (q) params.set("q", q);
  if (stage) params.set("stage", stage);
  if (lostOnly) params.set("lostOnly", "true");

  try {
    const res = await api(`/api/orders?${params.toString()}`);
    state.staffOrders = res.orders || [];
    state.staffStats = res.stats || null;
    renderStaffStats();
    renderStaffTable();
  } catch (err) {
    showToast(err.message, "error");
  }
}

function renderStaffStats() {
  const grid = document.getElementById("staff-stats-grid");
  grid.innerHTML = "";
  const s = state.staffStats;
  if (!s) return;

  const cards = [
    { label: "Total Orders", val: s.total, click: () => { staffStageFilter.value = ""; staffLostOnly.checked = false; loadStaffDesk(); } },
    { label: "Pending Confirm", val: s.pending, click: () => { staffStageFilter.value = "pending"; staffLostOnly.checked = false; loadStaffDesk(); } },
    { label: "In Wash (Received)", val: s.received, click: () => { staffStageFilter.value = "received"; staffLostOnly.checked = false; loadStaffDesk(); } },
    { label: "Ready for Pickup", val: s.ready, click: () => { staffStageFilter.value = "ready"; staffLostOnly.checked = false; loadStaffDesk(); } },
    { label: "Open Lost Claims", val: s.openLost, alert: s.openLost > 0, click: () => { staffStageFilter.value = ""; staffLostOnly.checked = true; loadStaffDesk(); } },
  ];

  for (const c of cards) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "stat-card" + (c.alert ? " alert" : "");
    btn.innerHTML = `<div class="stat-value">${c.val}</div><div class="stat-label">${c.label}</div>`;
    btn.addEventListener("click", c.click);
    grid.appendChild(btn);
  }
}

function renderStaffTable() {
  const body = document.getElementById("staff-table-body");
  const empty = document.getElementById("staffdesk-empty");
  body.innerHTML = "";

  if (state.staffOrders.length === 0) {
    empty.hidden = false;
    return;
  }
  empty.hidden = true;

  for (const order of state.staffOrders) {
    const row = document.createElement("tr");
    const thumbsHtml = (order.garments || [])
      .map(
        (g) =>
          `<img class="mini-thumb" src="${escapeHtml(g.photoUrl)}" title="${escapeHtml(g.name)}" data-photo="${escapeHtml(g.photoUrl)}" data-name="${escapeHtml(g.name)}">`
      )
      .join("");

    const nextStage = NEXT_STAGE[order.stage];
    const advanceBtnHtml = nextStage
      ? `<button type="button" class="btn btn-primary btn-sm advance-stage-btn" data-next="${nextStage}">Mark ${STAGE_LABELS[nextStage]} &rarr;</button>`
      : "";

    let lostHtml = '<span style="color:var(--text-muted);">-</span>';
    if (order.lostReport) {
      const badgeCls = order.lostReport.status === "resolved" ? "status-resolved" : "status-lost";
      lostHtml =
        `<div style="display:flex;flex-direction:column;gap:5px;">` +
          `<span class="status-pill ${badgeCls}" style="margin-top:0;align-self:flex-start;">${escapeHtml(order.lostReport.status)}</span>` +
          `<span style="font-size:0.8rem;">${escapeHtml(order.lostReport.note)}</span>` +
          `<button type="button" class="btn btn-ghost btn-sm resolve-lost-btn">Manage Claim</button>` +
        `</div>`;
    }

    row.innerHTML =
      `<td>` +
        `<div class="mono" style="font-weight:700;font-size:0.8rem;">${escapeHtml(order.key)}</div>` +
        `<button type="button" class="btn btn-ghost btn-sm qr-btn" style="margin-top:4px;">View QR</button>` +
      `</td>` +
      `<td class="mono" style="font-weight:700;">${escapeHtml(order.laundryId)}</td>` +
      `<td><b>${escapeHtml(order.studentName)}</b><br><span style="color:var(--text-muted);font-size:0.8rem;">${escapeHtml(order.room)}</span></td>` +
      `<td>${escapeHtml(order.slotDays)}</td>` +
      `<td>` +
        `<div class="mini-thumb-row">${thumbsHtml}</div>` +
        (order.notes ? `<div style="font-size:0.76rem;color:var(--text-muted);margin-top:4px;">${escapeHtml(order.notes)}</div>` : "") +
      `</td>` +
      `<td>` +
        `<div class="staff-stage-cell">` +
          `<select class="status-select">` +
            `<option value="pending">Pending</option>` +
            `<option value="received">Received</option>` +
            `<option value="ready">Ready</option>` +
            `<option value="delivered">Delivered</option>` +
          `</select>` +
          advanceBtnHtml +
        `</div>` +
      `</td>` +
      `<td>${lostHtml}</td>`;

    const select = row.querySelector(".status-select");
    select.value = order.stage;
    select.addEventListener("change", () => updateOrderStage(order.key, select.value));

    const advBtn = row.querySelector(".advance-stage-btn");
    if (advBtn) {
      advBtn.addEventListener("click", () => updateOrderStage(order.key, advBtn.dataset.next));
    }

    row.querySelector(".qr-btn").addEventListener("click", () => openQrModal(order));
    row.querySelectorAll(".mini-thumb").forEach((img) => {
      img.addEventListener("click", () => openImageLightbox(img.dataset.photo, img.dataset.name));
    });

    const lostBtn = row.querySelector(".resolve-lost-btn");
    if (lostBtn) {
      lostBtn.addEventListener("click", () => openLostResolutionModal(order));
    }

    body.appendChild(row);
  }
}

async function updateOrderStage(orderKey, newStage) {
  try {
    await api(`/api/orders/${encodeURIComponent(orderKey)}/stage`, {
      method: "PATCH",
      body: { stage: newStage },
    });
    showToast(`Order ${orderKey} marked ${STAGE_LABELS[newStage]}`, "success");
    await loadStaffDesk();
  } catch (err) {
    showToast(err.message, "error");
  }
}

function openLostResolutionModal(order) {
  const missingItems = (order.garments || []).filter((g) =>
    order.lostReport.garmentIds.includes(g.id)
  );
  const thumbs = missingItems
    .map(
      (g) =>
        `<div class="ticket-garment-item"><img class="ticket-garment-thumb" src="${escapeHtml(g.photoUrl)}" alt="${escapeHtml(g.name)}"><span>${escapeHtml(g.name)}</span></div>`
    )
    .join("");

  const form = document.createElement("form");
  form.innerHTML =
    `<p style="margin:0 0 10px 0;font-size:0.86rem;">Order <b class="mono">${escapeHtml(order.key)}</b> &middot; ${escapeHtml(order.studentName)} (${escapeHtml(order.laundryId)})</p>` +
    `<div class="ticket-garment-row" style="margin-bottom:12px;">${thumbs}</div>` +
    `<p style="margin:0 0 12px 0;font-size:0.85rem;background:var(--surface-muted);padding:8px 10px;border-radius:4px;"><b>Student report:</b> ${escapeHtml(order.lostReport.note)}</p>` +
    `<label class="field"><span>Claim Status</span>` +
      `<select id="lost-status-select">` +
        `<option value="open">Open</option>` +
        `<option value="investigating">Investigating</option>` +
        `<option value="resolved">Resolved</option>` +
      `</select>` +
    `</label>` +
    `<label class="field"><span>Staff Resolution Note</span>` +
      `<textarea id="lost-staff-note" rows="3" placeholder="e.g. Found in sorting bin B, returned to student.">${escapeHtml(order.lostReport.staffNote || "")}</textarea>` +
    `</label>` +
    `<button type="submit" class="btn btn-primary btn-block">Save Claim Update</button>`;

  form.querySelector("#lost-status-select").value = order.lostReport.status;
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await api(`/api/orders/${encodeURIComponent(order.key)}/lost-report`, {
        method: "PATCH",
        body: {
          status: form.querySelector("#lost-status-select").value,
          staffNote: form.querySelector("#lost-staff-note").value.trim(),
        },
      });
      closeModal();
      showToast("Lost claim updated", "success");
      await loadStaffDesk();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  openModal("Manage Lost Garment Claim", form);
}

// ------------------ Bootstrap ------------------

(async function init() {
  try {
    const res = await api("/api/auth/me");
    if (res.user) {
      onAuthenticated(res.user);
    }
  } catch (_err) {
    // stay on login view
  }
})();
