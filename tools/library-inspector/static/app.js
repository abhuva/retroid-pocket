"use strict";

const CARD_ARTWORK_KEY = "rp6-library-inspector-card-artwork";
const CARD_ARTWORK_VALUES = new Set(["all", "boxart", "screenshot", "title"]);

function savedCardArtwork() {
  try {
    const value = localStorage.getItem(CARD_ARTWORK_KEY);
    return CARD_ARTWORK_VALUES.has(value) ? value : "all";
  } catch {
    return "all";
  }
}

const state = {
  catalog: null,
  library: null,
  collections: null,
  page: "library",
  view: { type: "all", value: "" },
  search: "",
  platform: "",
  sort: "favorite-name",
  cardArtwork: savedCardArtwork(),
  syncFilter: "missing-canonical",
  visible: 48,
  selectedId: "",
  selectedCollection: "",
  collectionSearch: "",
  collectionPlatform: "",
  draggedGameKey: "",
};
let collectionSaveRevision = 0;
let collectionSaveChain = Promise.resolve();
let suppressCardClickUntil = 0;
let toastTimer = 0;
let toastAction = null;

const els = Object.fromEntries([
  "category-nav", "device-dot", "device-name", "snapshot-time", "search",
  "platform-filter", "sort-order", "refresh", "settings", "overview",
  "settings-page", "sync-page", "compare-libraries", "sync-notice",
  "sync-summary", "sync-filters", "sync-list", "sync-empty",
  "collections-page", "collections-notice", "collection-list", "collection-editor",
  "new-collection", "remove-unresolved", "reset-collections", "publish-collections",
  "view-title", "result-count", "metrics", "notice",
  "game-grid", "load-more", "empty-state",
  "detail-panel", "detail-content", "detail-close", "game-card-template",
  "toast", "toast-message", "toast-action",
].map(id => [id, document.getElementById(id)]));
const artworkInputs = [...document.querySelectorAll('input[name="card-artwork"]')];

const escapeHtml = value => String(value ?? "").replace(/[&<>'"]/g, char => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", "'": "&#39;", '"': "&quot;",
}[char]));

function mediaUrl(path) {
  const revision = state.catalog?.mediaRevision || "snapshot";
  return path ? `/api/media?path=${encodeURIComponent(path)}&v=${encodeURIComponent(revision)}` : "";
}

function dateLabel(value) {
  if (!value) return "Never";
  if (/^\d{8}T\d{6}$/.test(value)) {
    const iso = `${value.slice(0, 4)}-${value.slice(4, 6)}-${value.slice(6, 8)}T${value.slice(9, 11)}:${value.slice(11, 13)}:${value.slice(13, 15)}`;
    return new Date(iso).toLocaleString();
  }
  const date = new Date(value);
  return Number.isNaN(date.valueOf()) ? value : date.toLocaleString();
}

function releaseLabel(value) {
  if (!value) return "—";
  return /^\d{8}T/.test(value) ? `${value.slice(0, 4)}-${value.slice(4, 6)}-${value.slice(6, 8)}` : value;
}

function playTimeLabel(seconds) {
  if (!seconds) return "0 min";
  const minutes = Math.round(seconds / 60);
  return minutes < 60 ? `${minutes} min` : `${Math.floor(minutes / 60)}h ${minutes % 60}m`;
}

function searchText(game) {
  return [game.name, game.filename, game.path, game.system, game.genre, game.developer,
    game.publisher, ...game.categories].join(" ").toLocaleLowerCase();
}

function hasPlayHistory(game) {
  return game.playCount > 0 && game.lastPlayed && game.lastPlayed !== "0";
}

function diagnosticIds(kind) {
  const diagnostics = state.catalog.diagnostics;
  if (kind === "uncategorized") return new Set(diagnostics.uncategorized);
  if (kind === "missing-metadata") return new Set(diagnostics.missingMetadata.map(item => item.id));
  if (kind === "missing-media") return new Set(diagnostics.missingMedia.map(item => item.id));
  if (kind === "missing-roms") return new Set(diagnostics.missingRoms);
  if (kind === "missing-gamelist") return new Set(diagnostics.missingGamelistEntries);
  return new Set();
}

function filteredGames() {
  let games = state.view.type === "last-played"
    ? [...state.catalog.games]
      .filter(hasPlayHistory)
      .sort((a, b) => b.lastPlayed.localeCompare(a.lastPlayed))
      .slice(0, 20)
    : [...state.catalog.games];
  if (state.view.type === "category") games = games.filter(game => game.categories.includes(state.view.value));
  if (state.view.type === "favorites") games = games.filter(game => game.favorite);
  if (state.view.type === "diagnostic") {
    const ids = diagnosticIds(state.view.value);
    games = games.filter(game => ids.has(game.id));
  }
  if (state.platform) games = games.filter(game => game.system === state.platform);
  const terms = state.search.trim().toLocaleLowerCase().split(/\s+/).filter(Boolean);
  if (terms.length) games = games.filter(game => terms.every(term => searchText(game).includes(term)));

  const nameSort = (a, b) => a.name.localeCompare(b.name, undefined, { sensitivity: "base", numeric: true });
  const sort = state.view.type === "last-played" ? "recent" : state.sort;
  if (sort === "favorite-name") games.sort((a, b) => Number(b.favorite) - Number(a.favorite) || nameSort(a, b));
  if (sort === "name") games.sort(nameSort);
  if (sort === "platform") games.sort((a, b) => a.system.localeCompare(b.system) || nameSort(a, b));
  if (sort === "recent") games.sort((a, b) => (b.lastPlayed || "").localeCompare(a.lastPlayed || "") || nameSort(a, b));
  return games;
}

function lastPlayedCount() {
  return Math.min(20, state.catalog.games.filter(hasPlayHistory).length);
}

function viewTitle() {
  if (state.view.type === "all") return "All games";
  if (state.view.type === "favorites") return "Favorites";
  if (state.view.type === "last-played") return "Last played";
  if (state.view.type === "category") return state.view.value;
  return {
    "uncategorized": "Uncategorized",
    "missing-metadata": "Missing metadata",
    "missing-media": "Missing artwork",
    "missing-roms": "Missing game files",
    "missing-gamelist": "Missing gamelist entries",
  }[state.view.value] || "Diagnostics";
}

function navButton(label, count, type, value = "") {
  const active = type === "sync" || type === "collections-manage"
    ? state.page === (type === "sync" ? "sync" : "collections")
    : state.page === "library" && state.view.type === type && state.view.value === value;
  const collectionDrop = type === "category"
    ? ` data-collection-drop="${escapeHtml(value)}" title="Drop a game here to add it to ${escapeHtml(label)}"`
    : "";
  return `<button class="nav-button${type === "category" ? " collection-drop-target" : ""}${active ? " active" : ""}" data-view-type="${type}" data-view-value="${escapeHtml(value)}"${collectionDrop}>
    <span>${escapeHtml(label)}</span><span class="nav-count">${count}</span>
  </button>`;
}

function clearDropTargets() {
  document.body.classList.remove("game-drag-active");
  els["category-nav"].querySelectorAll(".drop-ready, .drop-existing").forEach(item => {
    item.classList.remove("drop-ready", "drop-existing");
  });
}

function collectionDropTarget(button) {
  return draftCollections().find(item => item.name === button.dataset.collectionDrop) || null;
}

function wireCollectionDropTargets() {
  els["category-nav"].querySelectorAll("[data-collection-drop]").forEach(button => {
    button.addEventListener("dragover", event => {
      if (!state.draggedGameKey) return;
      event.preventDefault();
      event.dataTransfer.dropEffect = "copy";
      const collection = collectionDropTarget(button);
      const alreadyMember = collection?.games.includes(state.draggedGameKey);
      button.classList.toggle("drop-ready", !alreadyMember);
      button.classList.toggle("drop-existing", Boolean(alreadyMember));
    });
    button.addEventListener("dragleave", event => {
      if (event.relatedTarget && button.contains(event.relatedTarget)) return;
      button.classList.remove("drop-ready", "drop-existing");
    });
    button.addEventListener("drop", event => {
      if (!state.draggedGameKey) return;
      event.preventDefault();
      const key = state.draggedGameKey;
      const collectionName = button.dataset.collectionDrop;
      clearDropTargets();
      addGameToCollection(key, collectionName);
    });
  });
}

function renderNav() {
  const d = state.catalog.diagnostics;
  const categories = state.catalog.categories.map(category => navButton(category.name, category.count, "category", category.name)).join("");
  const missingCanonical = state.library?.comparison?.counts?.["missing-canonical"];
  const syncCount = Number.isInteger(missingCanonical) ? missingCanonical : "—";
  els["category-nav"].innerHTML = `
    <div class="nav-section">Library</div>
    ${navButton("All games", d.gameCount, "all")}
    <div class="nav-section">Automatic collections</div>
    ${navButton("Favorites", d.favoriteCount, "favorites")}
    ${navButton("Last played", lastPlayedCount(), "last-played")}
    <div class="nav-section">Library management</div>
    ${navButton("Manage collections", state.collections?.draft?.collections?.length ?? "—", "collections-manage")}
    ${navButton("Library sync", syncCount, "sync")}
    <div class="nav-section">Collections</div>
    ${categories}
    <div class="nav-section">Diagnostics</div>
    ${navButton("Uncategorized", d.uncategorized.length, "diagnostic", "uncategorized")}
    ${navButton("Missing metadata", d.missingMetadata.length, "diagnostic", "missing-metadata")}
    ${navButton("Missing artwork", d.missingMedia.length, "diagnostic", "missing-media")}
    ${navButton("Missing gamelist entry", d.missingGamelistEntries.length, "diagnostic", "missing-gamelist")}
    ${navButton("Missing game files", d.missingRoms.length, "diagnostic", "missing-roms")}
  `;
  els["category-nav"].querySelectorAll("[data-view-type]").forEach(button => button.addEventListener("click", () => {
    if (button.dataset.viewType === "sync") {
      state.page = "sync";
    } else if (button.dataset.viewType === "collections-manage") {
      state.page = "collections";
    } else {
      state.page = "library";
      state.view = { type: button.dataset.viewType, value: button.dataset.viewValue };
    }
    state.visible = 48;
    closeDetail();
    render();
  }));
  wireCollectionDropTargets();
}

function renderPlatforms() {
  const previous = state.platform;
  const systems = [...new Set(state.catalog.games.map(game => game.system))].sort();
  els["platform-filter"].innerHTML = `<option value="">All platforms</option>${systems.map(system =>
    `<option value="${escapeHtml(system)}">${escapeHtml(system.toUpperCase())}</option>`).join("")}`;
  els["platform-filter"].value = previous;
}

function metric(value, label, level = "") {
  return `<div class="metric ${level}"><strong>${value}</strong><span>${label}</span></div>`;
}

function renderMetrics() {
  const d = state.catalog.diagnostics;
  const healthIssues = d.uncategorized.length + d.missingMetadata.length + d.missingMedia.length + d.missingRoms.length + d.missingGamelistEntries.length + d.membershipOrphans.length + d.parseErrors.length;
  els.metrics.innerHTML = [
    metric(d.gameCount, "logical games"),
    metric(state.catalog.categories.length, "manual collections"),
    metric(d.membershipCount, "memberships"),
    metric(d.favoriteCount, "favorites"),
    metric(healthIssues, "diagnostic flags", healthIssues ? "warn" : ""),
  ].join("");
}

function renderNotice() {
  const d = state.catalog.diagnostics;
  const messages = [];
  if (state.catalog.localMirrorComplete === false) messages.push("Local artwork mirror is incomplete; refresh from device once");
  if (d.membershipOrphans.length) messages.push(`${d.membershipOrphans.length} collection membership(s) do not resolve to a gamelist entry`);
  if (d.parseErrors.length) messages.push(`${d.parseErrors.length} gamelist(s) could not be parsed`);
  els.notice.textContent = messages.join(". ");
  els.notice.classList.toggle("hidden", !messages.length);
}

function cardArtwork(game) {
  if (state.cardArtwork === "boxart") return game.media.covers || "";
  if (state.cardArtwork === "screenshot") return game.media.screenshots || "";
  if (state.cardArtwork === "title") return game.media.marquees || "";
  return game.media.miximages || game.media.screenshots || game.media.covers || game.media.marquees || "";
}

function artworkLabel() {
  return {
    all: "artwork",
    boxart: "boxart",
    screenshot: "screenshot",
    title: "title image",
  }[state.cardArtwork];
}

function gameCard(game) {
  const fragment = els["game-card-template"].content.cloneNode(true);
  const button = fragment.querySelector(".game-card");
  button.dataset.gameId = game.id;
  button.draggable = true;
  button.classList.add(`artwork-${state.cardArtwork}`);
  fragment.querySelector(".game-name").textContent = game.name;
  fragment.querySelector(".game-genre").textContent = game.genre || "Genre missing";
  fragment.querySelector(".platform-badge").textContent = game.system;
  fragment.querySelector(".favorite-star").classList.toggle("visible", game.favorite);
  const image = fragment.querySelector(".game-art");
  const art = cardArtwork(game);
  fragment.querySelector(".art-placeholder").textContent = `NO ${artworkLabel().toUpperCase()}`;
  if (art) {
    image.src = mediaUrl(art);
    image.alt = `${game.name} ${artworkLabel()}`;
    image.addEventListener("error", () => {
      image.hidden = true;
      image.removeAttribute("src");
    });
  }
  const shown = game.categories.slice(0, 2);
  fragment.querySelector(".category-tags").innerHTML = shown.map(value => `<span class="tag">${escapeHtml(value)}</span>`).join("") +
    (game.categories.length > 2 ? `<span class="tag more">+${game.categories.length - 2}</span>` : "");
  button.addEventListener("dragstart", event => {
    state.draggedGameKey = game.collectionKey;
    suppressCardClickUntil = Number.POSITIVE_INFINITY;
    button.classList.add("dragging");
    document.body.classList.add("game-drag-active");
    event.dataTransfer.effectAllowed = "copy";
    event.dataTransfer.setData("text/plain", game.collectionKey);
  });
  button.addEventListener("dragend", () => {
    button.classList.remove("dragging");
    state.draggedGameKey = "";
    suppressCardClickUntil = performance.now() + 200;
    clearDropTargets();
  });
  button.addEventListener("click", () => {
    if (performance.now() < suppressCardClickUntil) return;
    openDetail(game.id);
  });
  return fragment;
}

function renderGrid() {
  const games = filteredGames();
  const automaticRecent = state.view.type === "last-played";
  els["sort-order"].disabled = automaticRecent;
  els["sort-order"].value = automaticRecent ? "recent" : state.sort;
  els["sort-order"].title = automaticRecent ? "Last played is always ordered newest first" : "";
  els["view-title"].textContent = viewTitle();
  els["result-count"].textContent = `${games.length} result${games.length === 1 ? "" : "s"}`;
  els["game-grid"].replaceChildren(...games.slice(0, state.visible).map(gameCard));
  els["empty-state"].classList.toggle("hidden", games.length !== 0);
  els["load-more"].classList.toggle("hidden", games.length <= state.visible);
  if (games.length > state.visible) els["load-more"].textContent = `Load ${Math.min(48, games.length - state.visible)} more`;
}

function issueFor(game, collection, field) {
  const entry = collection.find(item => item.id === game.id);
  return entry?.fields?.includes(field) ?? false;
}

function openDetail(id) {
  const game = state.catalog.games.find(item => item.id === id);
  if (!game) return;
  state.selectedId = id;
  const d = state.catalog.diagnostics;
  const hero = game.media.screenshots || game.media.miximages || game.media.covers || "";
  const metadataMissing = d.missingMetadata.find(item => item.id === game.id)?.fields || [];
  const mediaMissing = d.missingMedia.find(item => item.id === game.id)?.fields || [];
  const collectionContext = state.view.type === "category"
    ? draftCollections().find(item => item.name === state.view.value)
    : null;
  const status = [
    game.categories.length ? `<span class="health-good">${game.categories.length} collection${game.categories.length === 1 ? "" : "s"}</span>` : `<span class="health-bad">Uncategorized</span>`,
    metadataMissing.length ? `<span class="health-warn">Missing ${escapeHtml(metadataMissing.join(", "))}</span>` : `<span class="health-good">Metadata complete</span>`,
    mediaMissing.length ? `<span class="health-warn">Missing ${escapeHtml(mediaMissing.join(", "))}</span>` : `<span class="health-good">Core artwork present</span>`,
    game.romPresent ? `<span class="health-good">Game file present</span>` : `<span class="health-bad">Game file missing</span>`,
    game.gamelistPresent ? `<span class="health-good">Gamelist entry present</span>` : `<span class="health-bad">Gamelist entry missing</span>`,
  ];
  els["detail-content"].innerHTML = `
    ${hero ? `<img class="detail-hero" src="${mediaUrl(hero)}" alt="${escapeHtml(game.name)} screenshot">` : `<div class="detail-hero"></div>`}
    <div class="detail-body">
      <div class="detail-system">${escapeHtml(game.system)} ${game.favorite ? " · ★ FAVORITE" : ""}</div>
      <h2 class="detail-title">${escapeHtml(game.name)}</h2>
      <div class="detail-subtitle">${escapeHtml(game.genre || "No genre metadata")}</div>
      <div class="detail-tags">${game.categories.map(category => `<span class="tag">${escapeHtml(category)}</span>`).join("") || `<span class="tag health-bad">No collection</span>`}</div>
      ${collectionContext ? `<section class="detail-collection-action">
        <span>Currently viewing <strong>${escapeHtml(collectionContext.name)}</strong></span>
        <button id="remove-from-current-collection" class="danger-button" type="button">Remove from this collection</button>
      </section>` : ""}
      <section class="detail-section">
        <h3>Health</h3>
        <dl class="data-list">${status.map((value, index) => `<dt>${["Categories", "Metadata", "Artwork", "Source", "Gamelist"][index]}</dt><dd>${value}</dd>`).join("")}</dl>
      </section>
      <section class="detail-section">
        <h3>Metadata</h3>
        <dl class="data-list">
          <dt>Developer</dt><dd>${escapeHtml(game.developer || "—")}</dd>
          <dt>Publisher</dt><dd>${escapeHtml(game.publisher || "—")}</dd>
          <dt>Release</dt><dd>${escapeHtml(releaseLabel(game.releaseDate))}</dd>
          <dt>Players</dt><dd>${escapeHtml(game.players || "—")}</dd>
          <dt>Rating</dt><dd>${escapeHtml(game.rating || "—")}</dd>
          <dt>Play count</dt><dd>${game.playCount}</dd>
          <dt>Play time</dt><dd>${playTimeLabel(game.playTime)}</dd>
          <dt>Last played</dt><dd>${escapeHtml(dateLabel(game.lastPlayed))}</dd>
        </dl>
      </section>
      <section class="detail-section">
        <h3>Description</h3>
        <div class="detail-description">${escapeHtml(game.description || "No description available.")}</div>
      </section>
      <section class="detail-section">
        <h3>Source</h3>
        <dl class="data-list">
          <dt>Path</dt><dd><code>${escapeHtml(game.path)}</code></dd>
          <dt>Filename</dt><dd><code>${escapeHtml(game.filename)}</code></dd>
          <dt>Media</dt><dd>${Object.keys(game.media).map(escapeHtml).join(", ") || "—"}</dd>
        </dl>
      </section>
    </div>`;
  document.body.classList.add("detail-open");
  els["detail-panel"].setAttribute("aria-hidden", "false");
  document.getElementById("remove-from-current-collection")?.addEventListener("click", () => {
    removeGameFromCollection(game.collectionKey, collectionContext.name);
  });
}

function closeDetail() {
  state.selectedId = "";
  document.body.classList.remove("detail-open");
  els["detail-panel"].setAttribute("aria-hidden", "true");
}

function fileSizeLabel(bytes) {
  if (!Number.isFinite(bytes)) return "—";
  if (bytes >= 1024 ** 3) return `${(bytes / (1024 ** 3)).toFixed(2)} GiB`;
  if (bytes >= 1024 ** 2) return `${(bytes / (1024 ** 2)).toFixed(1)} MiB`;
  return `${Math.max(1, Math.round(bytes / 1024))} KiB`;
}

function syncStatusLabel(status) {
  return {
    "deployed": "Deployed",
    "not-deployed": "Not deployed",
    "missing-canonical": "Missing from canonical",
    "content-differs": "Content differs",
  }[status] || status;
}

function renderSyncEntry(entry) {
  const canonicalPath = entry.canonical?.path
    ? `<span>Canonical: ${escapeHtml(entry.canonical.path)}</span>` : "";
  const armadaPath = entry.armada?.path
    ? `<span>Armada: ${escapeHtml(entry.armada.path)}</span>` : "";
  const actions = entry.management.actions || [];
  let actionHtml = `<span class="manual-badge">MANUAL WORKFLOW</span><small>${escapeHtml(entry.management.note)}</small>`;
  if (actions.length && state.library?.changesEnabled) {
    const action = actions[0];
    const label = { deploy: "Deploy to Armada", download: "Download to inbox", remove: "Remove from Armada" }[action];
    actionHtml = `<button type="button" class="${action === "remove" ? "remove" : ""}" data-library-action="${action}" data-entry-id="${entry.id}">${label}</button><small>${escapeHtml(entry.management.note)}</small>`;
  } else if (actions.length) {
    actionHtml = `<span class="manual-badge">READ-ONLY MODE</span><small>Restart with -EnableLibraryChanges to enable verified transfers.</small>`;
  }
  return `<article class="sync-entry">
    <div class="sync-entry-title">
      <strong>${escapeHtml(entry.name)}</strong>
      <div class="sync-entry-meta">
        <span>${escapeHtml(entry.system.toUpperCase())}</span>
        <span>${fileSizeLabel(entry.size)}</span>
        <span class="sync-status ${entry.status}">${syncStatusLabel(entry.status)}</span>
      </div>
    </div>
    <div class="sync-entry-paths">${canonicalPath}${armadaPath}</div>
    <div class="sync-entry-actions">${actionHtml}</div>
  </article>`;
}

function renderSync() {
  const comparison = state.library?.comparison;
  els["compare-libraries"].textContent = comparison ? "Compare again" : "Compare libraries";
  if (!comparison) {
    els["sync-summary"].replaceChildren();
    els["sync-filters"].classList.add("hidden");
    els["sync-list"].replaceChildren();
    els["sync-empty"].classList.add("hidden");
    els["sync-notice"].textContent = `No comparison is cached. Compare D:\\ROMS with the current Armada deployment.`;
    els["sync-notice"].classList.remove("hidden");
    return;
  }

  const counts = comparison.counts;
  els["sync-summary"].innerHTML = [
    metric(counts["missing-canonical"], "missing from canonical", counts["missing-canonical"] ? "bad" : ""),
    metric(counts["not-deployed"], "not deployed"),
    metric(counts["content-differs"], "content differs", counts["content-differs"] ? "warn" : ""),
    metric(counts.deployed, "verified deployed"),
  ].join("");
  els["sync-filters"].classList.remove("hidden");
  els["sync-filters"].querySelectorAll("[data-sync-filter]").forEach(button => {
    button.classList.toggle("active", button.dataset.syncFilter === state.syncFilter);
  });
  const entries = comparison.entries.filter(entry => state.syncFilter === "all" || entry.status === state.syncFilter);
  els["sync-list"].innerHTML = entries.map(renderSyncEntry).join("");
  els["sync-empty"].classList.toggle("hidden", entries.length !== 0);
  if (!els["sync-notice"].dataset.transient) {
    const timestamp = dateLabel(comparison.generatedAt);
    const mode = state.library.changesEnabled
      ? "Verified stable-platform transfers are enabled."
      : "Comparison is read-only; restart with -EnableLibraryChanges for verified stable-platform transfers.";
    els["sync-notice"].textContent = `Compared ${timestamp}. ${mode}`;
    els["sync-notice"].classList.remove("hidden");
  }
  els["sync-list"].querySelectorAll("[data-library-action]").forEach(button => {
    button.addEventListener("click", () => runLibraryAction(button));
  });
}

function draftCollections() {
  return state.collections?.draft?.collections || [];
}

function gameForCollectionKey(key) {
  return state.catalog.games.find(game => game.collectionKey === key) || null;
}

function showToast(message, actionLabel = "", action = null, duration = 10000) {
  window.clearTimeout(toastTimer);
  toastAction = action;
  els["toast-message"].textContent = message;
  els["toast-action"].textContent = actionLabel;
  els["toast-action"].classList.toggle("hidden", !actionLabel || !action);
  els.toast.classList.remove("hidden");
  toastTimer = window.setTimeout(() => {
    els.toast.classList.add("hidden");
    toastAction = null;
  }, duration);
}

async function addGameToCollection(key, collectionName) {
  const collection = draftCollections().find(item => item.name === collectionName);
  const game = gameForCollectionKey(key);
  if (!collection || !game) {
    showToast("Could not find that game or collection.");
    return;
  }
  if (collection.games.includes(key)) {
    showToast(`Already in ${collectionName}.`);
    return;
  }
  collection.games.push(key);
  const saved = await saveCollectionManifest(`Added ${game.name} to ${collectionName} locally.`);
  if (!saved) {
    showToast("Could not add the game. The local draft was restored.");
    return;
  }
  showToast(`Added ${game.name} to ${collectionName}.`, "Undo", async () => {
    const current = draftCollections().find(item => item.name === collectionName);
    if (!current?.games.includes(key)) return;
    current.games = current.games.filter(item => item !== key);
    const undone = await saveCollectionManifest("Collection addition undone locally.");
    showToast(undone ? "Addition undone." : "Could not undo the addition.");
  });
}

async function removeGameFromCollection(key, collectionName) {
  const collection = draftCollections().find(item => item.name === collectionName);
  const game = gameForCollectionKey(key);
  if (!collection?.games.includes(key) || !game) return;
  collection.games = collection.games.filter(item => item !== key);
  closeDetail();
  const saved = await saveCollectionManifest(`Removed ${game.name} from ${collectionName} locally.`);
  if (!saved) {
    showToast("Could not remove the game. The local draft was restored.");
    return;
  }
  showToast(`Removed ${game.name} from ${collectionName}.`, "Undo", async () => {
    const current = draftCollections().find(item => item.name === collectionName);
    if (!current || current.games.includes(key)) return;
    current.games.push(key);
    const undone = await saveCollectionManifest("Collection removal undone locally.");
    showToast(undone ? "Removal undone." : "Could not undo the removal.");
  });
}

function activeCollection() {
  const collections = draftCollections();
  let selected = collections.find(item => item.name === state.selectedCollection);
  if (!selected && collections.length) {
    selected = collections[0];
    state.selectedCollection = selected.name;
  }
  return selected || null;
}

function collectionChangeSummary() {
  if (!state.collections) return "Loading the local collection draft…";
  if (state.collections.unresolvedKeys.length) {
    return `${state.collections.unresolvedKeys.length} membership(s) no longer resolve to the current device snapshot. Remove them before publishing.`;
  }
  if (state.collections.inSync) return "The local draft matches Armada. Nothing needs publishing.";
  const changes = state.collections.changes;
  const parts = [];
  if (changes.addedCollections.length) parts.push(`${changes.addedCollections.length} new`);
  if (changes.removedCollections.length) parts.push(`${changes.removedCollections.length} removed`);
  if (changes.changedCollections.length) parts.push(`${changes.changedCollections.length} membership change${changes.changedCollections.length === 1 ? "" : "s"}`);
  if (changes.orderChanged) parts.push("order changed");
  return `Unpublished local draft: ${parts.join(", ") || "collection definitions differ"}.`;
}

function renderCollectionList() {
  const collections = draftCollections();
  els["collection-list"].innerHTML = collections.map((item, index) => `
    <div class="collection-list-row${item.name === state.selectedCollection ? " active" : ""}">
      <button type="button" class="collection-select" data-collection-name="${escapeHtml(item.name)}">
        <span>${escapeHtml(item.name)}</span><span>${item.games.length}</span>
      </button>
      <div class="collection-order-buttons">
        <button type="button" data-collection-move="up" data-collection-index="${index}" aria-label="Move ${escapeHtml(item.name)} up" ${index === 0 ? "disabled" : ""}>↑</button>
        <button type="button" data-collection-move="down" data-collection-index="${index}" aria-label="Move ${escapeHtml(item.name)} down" ${index === collections.length - 1 ? "disabled" : ""}>↓</button>
      </div>
    </div>`).join("") || `<div class="collection-list-empty">No collections yet.</div>`;

  els["collection-list"].querySelectorAll("[data-collection-name]").forEach(button => {
    button.addEventListener("click", () => {
      state.selectedCollection = button.dataset.collectionName;
      renderCollections();
    });
  });
  els["collection-list"].querySelectorAll("[data-collection-move]").forEach(button => {
    button.addEventListener("click", async () => {
      const index = Number(button.dataset.collectionIndex);
      const destination = button.dataset.collectionMove === "up" ? index - 1 : index + 1;
      if (destination < 0 || destination >= collections.length) return;
      [collections[index], collections[destination]] = [collections[destination], collections[index]];
      await saveCollectionManifest("Collection order saved locally.");
    });
  });
}

function collectionEditorGames(collection) {
  const terms = state.collectionSearch.trim().toLocaleLowerCase().split(/\s+/).filter(Boolean);
  return state.catalog.games
    .filter(game => !state.collectionPlatform || game.system === state.collectionPlatform)
    .filter(game => !terms.length || terms.every(term => searchText(game).includes(term)))
    .sort((a, b) => a.name.localeCompare(b.name, undefined, { sensitivity: "base", numeric: true }));
}

function renderCollectionEditor() {
  const collection = activeCollection();
  if (!collection) {
    els["collection-editor"].innerHTML = `<div class="collection-editor-empty">Create a collection to begin assigning games.</div>`;
    return;
  }
  const systems = [...new Set(state.catalog.games.map(game => game.system))].sort();
  const games = collectionEditorGames(collection);
  const members = new Set(collection.games);
  els["collection-editor"].innerHTML = `
    <div class="collection-editor-heading">
      <div>
        <div class="panel-label">EDIT COLLECTION</div>
        <div class="collection-name-row">
          <input id="collection-name-input" type="text" maxlength="64" value="${escapeHtml(collection.name)}" aria-label="Collection name">
          <button id="rename-collection" class="secondary-button" type="button">Rename</button>
          <button id="delete-collection" class="danger-button" type="button">Delete</button>
        </div>
      </div>
      <strong>${collection.games.length} game${collection.games.length === 1 ? "" : "s"}</strong>
    </div>
    <div class="collection-game-filters">
      <input id="collection-search" type="search" value="${escapeHtml(state.collectionSearch)}" placeholder="Filter games…" autocomplete="off">
      <select id="collection-platform-filter" aria-label="Collection platform filter">
        <option value="">All platforms</option>
        ${systems.map(system => `<option value="${escapeHtml(system)}"${state.collectionPlatform === system ? " selected" : ""}>${escapeHtml(system.toUpperCase())}</option>`).join("")}
      </select>
    </div>
    <div class="collection-games">
      ${games.map(game => `<label class="collection-game-row">
        <input type="checkbox" data-collection-game="${game.collectionKey}" ${members.has(game.collectionKey) ? "checked" : ""}>
        <span class="collection-game-copy"><strong>${escapeHtml(game.name)}</strong><small>${escapeHtml(game.system.toUpperCase())} · ${escapeHtml(game.genre || "No genre metadata")}</small></span>
        <span class="collection-membership-count">${game.categories.length}</span>
      </label>`).join("") || `<div class="collection-editor-empty">No games match this filter.</div>`}
    </div>`;

  document.getElementById("collection-search").addEventListener("input", event => {
    state.collectionSearch = event.target.value;
    renderCollectionEditor();
    const input = document.getElementById("collection-search");
    input.focus();
    input.setSelectionRange(input.value.length, input.value.length);
  });
  document.getElementById("collection-platform-filter").addEventListener("change", event => {
    state.collectionPlatform = event.target.value;
    renderCollectionEditor();
  });
  document.getElementById("rename-collection").addEventListener("click", async () => {
    const name = document.getElementById("collection-name-input").value.trim();
    if (!name || name === collection.name) return;
    collection.name = name;
    state.selectedCollection = name;
    await saveCollectionManifest("Collection renamed locally.");
  });
  document.getElementById("delete-collection").addEventListener("click", async () => {
    if (!window.confirm(`Delete the local collection "${collection.name}"? No device change occurs until publishing.`)) return;
    const index = draftCollections().indexOf(collection);
    draftCollections().splice(index, 1);
    state.selectedCollection = draftCollections()[Math.min(index, draftCollections().length - 1)]?.name || "";
    await saveCollectionManifest("Collection deleted from the local draft.");
  });
  els["collection-editor"].querySelectorAll("[data-collection-game]").forEach(input => {
    input.addEventListener("change", async () => {
      const key = input.dataset.collectionGame;
      const membership = new Set(collection.games);
      if (input.checked) membership.add(key); else membership.delete(key);
      collection.games = [...membership];
      await saveCollectionManifest(input.checked ? "Game added locally." : "Game removed locally.");
    });
  });
}

function renderCollections(message = "") {
  if (!state.collections) return;
  activeCollection();
  renderCollectionList();
  renderCollectionEditor();
  els["collections-notice"].textContent = message || collectionChangeSummary();
  els["collections-notice"].classList.remove("hidden");
  els["publish-collections"].disabled = state.collections.inSync || state.collections.unresolvedKeys.length > 0;
  els["publish-collections"].textContent = state.collections.inSync ? "Published" : "Publish to Armada";
  els["remove-unresolved"].classList.toggle("hidden", state.collections.unresolvedKeys.length === 0);
  els["reset-collections"].classList.toggle("hidden", state.collections.inSync);
}

async function loadCollections() {
  const response = await fetch("/api/collections", { cache: "no-store" });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Could not load the collection draft");
  state.collections = data;
  activeCollection();
  render();
}

function saveCollectionManifest(message = "") {
  const revision = ++collectionSaveRevision;
  const manifest = JSON.parse(JSON.stringify(state.collections.draft));
  const token = state.collections.sessionToken;
  els["collections-notice"].textContent = "Saving the local draft…";
  els["collections-notice"].classList.remove("hidden");
  collectionSaveChain = collectionSaveChain.catch(() => {}).then(async () => {
    try {
      const response = await fetch("/api/collections/save", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-RP6-Token": token },
        body: JSON.stringify({ manifest }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "Could not save the local draft");
      if (revision === collectionSaveRevision) {
        state.collections = data.collections;
        installCatalog(data.catalog);
        renderCollections(message);
      }
      return true;
    } catch (error) {
      if (revision === collectionSaveRevision) {
        await loadCollections();
        els["collections-notice"].textContent = `Local save failed: ${error.message}`;
        els["collections-notice"].classList.remove("hidden");
      }
      return false;
    }
  });
  return collectionSaveChain;
}

async function publishCollections() {
  const confirmed = window.confirm(
    "Publish this local collection draft to Armada? ES-DE must be closed. The current device settings and collections will be backed up first."
  );
  if (!confirmed) return;
  await collectionSaveChain;
  els["publish-collections"].disabled = true;
  els["publish-collections"].textContent = "Publishing…";
  els["collections-notice"].textContent = "Verifying Armada, backing up the current collections, and publishing the local draft…";
  try {
    const response = await fetch("/api/collections/publish", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-RP6-Token": state.collections.sessionToken },
      body: JSON.stringify({ confirmed: true }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Collection publish failed");
    state.collections = data.collections;
    installCatalog(data.catalog);
    renderCollections(data.message);
  } catch (error) {
    els["collections-notice"].textContent = `Publish failed: ${error.message}`;
    els["collections-notice"].classList.remove("hidden");
    els["publish-collections"].disabled = false;
    els["publish-collections"].textContent = "Publish to Armada";
  }
}

function render() {
  renderNav();
  const settingsOpen = state.page === "settings";
  const syncOpen = state.page === "sync";
  const collectionsOpen = state.page === "collections";
  document.body.classList.toggle("settings-open", settingsOpen);
  document.body.classList.toggle("sync-open", syncOpen);
  document.body.classList.toggle("collections-open", collectionsOpen);
  els.settings.classList.toggle("active", settingsOpen);
  els.settings.setAttribute("aria-pressed", String(settingsOpen));
  els.overview.classList.toggle("hidden", settingsOpen || syncOpen || collectionsOpen);
  els["settings-page"].classList.toggle("hidden", !settingsOpen);
  els["sync-page"].classList.toggle("hidden", !syncOpen);
  els["collections-page"].classList.toggle("hidden", !collectionsOpen);
  artworkInputs.forEach(input => { input.checked = input.value === state.cardArtwork; });
  if (settingsOpen || syncOpen || collectionsOpen) {
    els.notice.classList.add("hidden");
    els["game-grid"].classList.add("hidden");
    els["load-more"].classList.add("hidden");
    els["empty-state"].classList.add("hidden");
    if (syncOpen) renderSync();
    if (collectionsOpen) renderCollections();
    return;
  }
  els["game-grid"].classList.remove("hidden");
  renderNotice();
  renderGrid();
}

function installCatalog(catalog) {
  state.catalog = catalog;
  els["device-name"].textContent = `${catalog.device.model} · ${catalog.device.host}`;
  els["snapshot-time"].textContent = `snapshot ${dateLabel(catalog.generatedAt)}`;
  els["device-dot"].classList.add("online");
  renderPlatforms();
  renderMetrics();
  render();
}

async function loadCatalog() {
  const response = await fetch("/api/catalog", { cache: "no-store" });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Could not load the catalog");
  installCatalog(data);
}

async function loadLibrary() {
  const response = await fetch("/api/library", { cache: "no-store" });
  if (response.status === 404) {
    throw new Error("The inspector server is outdated; stop it with Ctrl+C and restart it");
  }
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Could not load the library comparison");
  state.library = data;
  render();
}

async function refreshLibraryComparison(message = "") {
  els["compare-libraries"].disabled = true;
  els["compare-libraries"].textContent = "Comparing…";
  els["sync-notice"].dataset.transient = "true";
  els["sync-notice"].textContent = "Refreshing Armada, hashing changed files, and comparing both libraries…";
  els["sync-notice"].classList.remove("hidden");
  try {
    const response = await fetch("/api/library/refresh", { method: "POST" });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Library comparison failed");
    state.library.comparison = data.comparison;
    state.library.hasComparison = true;
    await loadCatalog();
    els["sync-notice"].textContent = message || "Library comparison completed and cached.";
    els["sync-notice"].classList.remove("hidden");
    render();
  } catch (error) {
    els["sync-notice"].textContent = `Comparison failed: ${error.message}`;
    els["sync-notice"].classList.remove("hidden");
  } finally {
    els["compare-libraries"].disabled = false;
    els["compare-libraries"].textContent = state.library?.comparison ? "Compare again" : "Compare libraries";
  }
}

async function runLibraryAction(button) {
  const action = button.dataset.libraryAction;
  const entryId = button.dataset.entryId;
  const confirmed = action !== "remove" || window.confirm(
    "Remove this verified game from Armada? The exact canonical copy in D:\\ROMS will remain. ES-DE must be closed."
  );
  if (!confirmed) return;
  els["sync-list"].querySelectorAll("button").forEach(item => { item.disabled = true; });
  els["sync-notice"].dataset.transient = "true";
  els["sync-notice"].textContent = `${action === "deploy" ? "Deploying" : action === "download" ? "Downloading" : "Removing"} and verifying…`;
  els["sync-notice"].classList.remove("hidden");
  try {
    const response = await fetch("/api/library/action", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-RP6-Token": state.library.sessionToken,
      },
      body: JSON.stringify({ action, entryId, confirmed }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Library action failed");
    await refreshLibraryComparison(data.message);
  } catch (error) {
    els["sync-notice"].textContent = `Action failed: ${error.message}`;
    els["sync-notice"].classList.remove("hidden");
    renderSync();
  }
}

async function refreshCatalog() {
  els.refresh.disabled = true;
  els.refresh.classList.add("loading");
  els.refresh.lastChild.textContent = " Refreshing…";
  try {
    const response = await fetch("/api/refresh", { method: "POST" });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Refresh failed");
    if (!data.catalog || !data.sync) {
      throw new Error("The inspector server is outdated; restart the local tool and refresh again");
    }
    installCatalog(data.catalog);
    const downloadedMiB = (data.sync.downloadedBytes / (1024 * 1024)).toFixed(1);
    els.notice.textContent = `Local mirror synchronized: ${data.sync.files} media files, ${data.sync.downloadedFiles} downloaded (${downloadedMiB} MiB).`;
    els.notice.classList.remove("hidden");
  } catch (error) {
    els.notice.textContent = `Refresh failed: ${error.message}. The current snapshot remains open.`;
    els.notice.classList.remove("hidden");
  } finally {
    els.refresh.disabled = false;
    els.refresh.classList.remove("loading");
    els.refresh.lastChild.textContent = " Refresh from device";
  }
}

els.search.addEventListener("input", event => { state.search = event.target.value; state.visible = 48; renderGrid(); });
els["platform-filter"].addEventListener("change", event => { state.platform = event.target.value; state.visible = 48; renderGrid(); });
els["sort-order"].addEventListener("change", event => { state.sort = event.target.value; renderGrid(); });
els.refresh.addEventListener("click", refreshCatalog);
els["compare-libraries"].addEventListener("click", () => {
  delete els["sync-notice"].dataset.transient;
  refreshLibraryComparison();
});
els["sync-filters"].addEventListener("click", event => {
  const button = event.target.closest("[data-sync-filter]");
  if (!button) return;
  state.syncFilter = button.dataset.syncFilter;
  delete els["sync-notice"].dataset.transient;
  renderSync();
});
els["new-collection"].addEventListener("click", async () => {
  const raw = window.prompt("New collection name:");
  if (raw === null) return;
  const name = raw.trim();
  if (!name) return;
  if (draftCollections().some(item => item.name.toLocaleLowerCase() === name.toLocaleLowerCase())) {
    els["collections-notice"].textContent = "A collection with that name already exists.";
    els["collections-notice"].classList.remove("hidden");
    return;
  }
  state.collections.draft.collections.push({ name, games: [] });
  state.selectedCollection = name;
  await saveCollectionManifest("Collection created locally.");
});
els["remove-unresolved"].addEventListener("click", async () => {
  const unresolved = new Set(state.collections.unresolvedKeys);
  if (!unresolved.size) return;
  if (!window.confirm(`Remove ${unresolved.size} membership(s) that no longer resolve to the current snapshot?`)) return;
  draftCollections().forEach(collection => {
    collection.games = collection.games.filter(key => !unresolved.has(key));
  });
  await saveCollectionManifest("Missing memberships removed from the local draft.");
});
els["reset-collections"].addEventListener("click", async () => {
  if (!window.confirm("Discard every unpublished collection edit and restore the latest refreshed Armada state?")) return;
  state.collections.draft = JSON.parse(JSON.stringify(state.collections.device));
  state.selectedCollection = state.collections.draft.collections[0]?.name || "";
  await saveCollectionManifest("Local draft reset to the latest Armada snapshot.");
});
els["publish-collections"].addEventListener("click", publishCollections);
els.settings.addEventListener("click", () => {
  state.page = state.page === "settings" ? "library" : "settings";
  closeDetail();
  render();
});
artworkInputs.forEach(input => input.addEventListener("change", event => {
  if (!CARD_ARTWORK_VALUES.has(event.target.value)) return;
  state.cardArtwork = event.target.value;
  try { localStorage.setItem(CARD_ARTWORK_KEY, state.cardArtwork); } catch {}
}));
els["load-more"].addEventListener("click", () => { state.visible += 48; renderGrid(); });
els["detail-close"].addEventListener("click", closeDetail);
els["toast-action"].addEventListener("click", () => {
  if (!toastAction) return;
  const action = toastAction;
  toastAction = null;
  window.clearTimeout(toastTimer);
  els["toast-action"].classList.add("hidden");
  action();
});
els["category-nav"].addEventListener("dragover", event => {
  if (!state.draggedGameKey) return;
  const bounds = els["category-nav"].getBoundingClientRect();
  const edge = 54;
  if (event.clientY < bounds.top + edge) els["category-nav"].scrollBy({ top: -16 });
  if (event.clientY > bounds.bottom - edge) els["category-nav"].scrollBy({ top: 16 });
});
document.addEventListener("keydown", event => {
  if (event.key === "/" && state.page === "library" && document.activeElement !== els.search) { event.preventDefault(); els.search.focus(); }
  if (event.key === "Escape") {
    if (state.selectedId) closeDetail();
    else if (["settings", "sync", "collections"].includes(state.page)) { state.page = "library"; render(); }
    else { els.search.value = ""; state.search = ""; renderGrid(); }
  }
});

loadCatalog().then(loadLibrary).then(loadCollections).catch(error => {
  els.notice.textContent = error.message;
  els.notice.classList.remove("hidden");
});
