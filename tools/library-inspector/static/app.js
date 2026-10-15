"use strict";

const state = {
  catalog: null,
  view: { type: "all", value: "" },
  search: "",
  platform: "",
  sort: "favorite-name",
  visible: 48,
  selectedId: "",
  artLoaded: new Set(),
};

const els = Object.fromEntries([
  "category-nav", "device-dot", "device-name", "snapshot-time", "search",
  "platform-filter", "sort-order", "refresh", "view-title", "result-count",
  "metrics", "notice", "game-grid", "load-more", "empty-state",
  "detail-panel", "detail-content", "detail-close", "game-card-template",
].map(id => [id, document.getElementById(id)]));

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
  let games = [...state.catalog.games];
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
  if (state.sort === "favorite-name") games.sort((a, b) => Number(b.favorite) - Number(a.favorite) || nameSort(a, b));
  if (state.sort === "name") games.sort(nameSort);
  if (state.sort === "platform") games.sort((a, b) => a.system.localeCompare(b.system) || nameSort(a, b));
  if (state.sort === "recent") games.sort((a, b) => (b.lastPlayed || "").localeCompare(a.lastPlayed || "") || nameSort(a, b));
  return games;
}

function viewTitle() {
  if (state.view.type === "all") return "All games";
  if (state.view.type === "favorites") return "Favorites";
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
  const active = state.view.type === type && state.view.value === value;
  return `<button class="nav-button${active ? " active" : ""}" data-view-type="${type}" data-view-value="${escapeHtml(value)}">
    <span>${escapeHtml(label)}</span><span class="nav-count">${count}</span>
  </button>`;
}

function renderNav() {
  const d = state.catalog.diagnostics;
  const categories = state.catalog.categories.map(category => navButton(category.name, category.count, "category", category.name)).join("");
  els["category-nav"].innerHTML = `
    <div class="nav-section">Library</div>
    ${navButton("All games", d.gameCount, "all")}
    ${navButton("Favorites", d.favoriteCount, "favorites")}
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
    state.view = { type: button.dataset.viewType, value: button.dataset.viewValue };
    state.visible = 48;
    closeDetail();
    render();
  }));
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
    metric(state.catalog.categories.length, "collections"),
    metric(d.membershipCount, "memberships"),
    metric(d.favoriteCount, "favorites"),
    metric(healthIssues, "diagnostic flags", healthIssues ? "warn" : ""),
  ].join("");
}

function renderNotice() {
  const d = state.catalog.diagnostics;
  const messages = [];
  if (d.membershipOrphans.length) messages.push(`${d.membershipOrphans.length} collection membership(s) do not resolve to a gamelist entry`);
  if (d.parseErrors.length) messages.push(`${d.parseErrors.length} gamelist(s) could not be parsed`);
  els.notice.textContent = messages.join(". ");
  els.notice.classList.toggle("hidden", !messages.length);
}

function gameCard(game) {
  const fragment = els["game-card-template"].content.cloneNode(true);
  const button = fragment.querySelector(".game-card");
  button.dataset.gameId = game.id;
  fragment.querySelector(".game-name").textContent = game.name;
  fragment.querySelector(".game-genre").textContent = game.genre || "Genre missing";
  fragment.querySelector(".platform-badge").textContent = game.system;
  fragment.querySelector(".favorite-star").classList.toggle("visible", game.favorite);
  const image = fragment.querySelector(".game-art");
  const art = game.media.miximages || game.media.screenshots || game.media.covers || "";
  if (art) {
    image.dataset.artPath = art;
    image.alt = `${game.name} artwork`;
    image.addEventListener("error", () => {
      image.hidden = true;
      image.removeAttribute("src");
    });
  }
  const shown = game.categories.slice(0, 2);
  fragment.querySelector(".category-tags").innerHTML = shown.map(value => `<span class="tag">${escapeHtml(value)}</span>`).join("") +
    (game.categories.length > 2 ? `<span class="tag more">+${game.categories.length - 2}</span>` : "");
  button.addEventListener("click", () => openDetail(game.id));
  return fragment;
}

function renderGrid() {
  const games = filteredGames();
  els["view-title"].textContent = viewTitle();
  els["result-count"].textContent = `${games.length} result${games.length === 1 ? "" : "s"}`;
  els["game-grid"].replaceChildren(...games.slice(0, state.visible).map(gameCard));
  hydrateArtwork();
  els["empty-state"].classList.toggle("hidden", games.length !== 0);
  els["load-more"].classList.toggle("hidden", games.length <= state.visible);
  if (games.length > state.visible) els["load-more"].textContent = `Load ${Math.min(48, games.length - state.visible)} more`;
}

async function hydrateArtwork() {
  const images = [...els["game-grid"].querySelectorAll("img[data-art-path]")];
  const paths = [...new Set(images.map(image => image.dataset.artPath))];
  const missing = paths.filter(path => !state.artLoaded.has(path));
  try {
    if (missing.length) {
      const response = await fetch("/api/media-batch", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ paths: missing }),
      });
      if (!response.ok) {
        const data = await response.json();
        throw new Error(data.error || "Artwork batch failed");
      }
      missing.forEach(path => state.artLoaded.add(path));
    }
    images.forEach(image => {
      if (image.isConnected && state.artLoaded.has(image.dataset.artPath)) image.src = mediaUrl(image.dataset.artPath);
    });
  } catch (error) {
    els.notice.textContent = `Artwork could not be cached: ${error.message}`;
    els.notice.classList.remove("hidden");
  }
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
}

function closeDetail() {
  state.selectedId = "";
  document.body.classList.remove("detail-open");
  els["detail-panel"].setAttribute("aria-hidden", "true");
}

function render() {
  renderNav();
  renderGrid();
}

function installCatalog(catalog) {
  if (state.catalog?.mediaRevision !== catalog.mediaRevision) state.artLoaded.clear();
  state.catalog = catalog;
  els["device-name"].textContent = `${catalog.device.model} · ${catalog.device.host}`;
  els["snapshot-time"].textContent = `snapshot ${dateLabel(catalog.generatedAt)}`;
  els["device-dot"].classList.add("online");
  renderPlatforms();
  renderMetrics();
  renderNotice();
  render();
}

async function loadCatalog() {
  const response = await fetch("/api/catalog", { cache: "no-store" });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Could not load the catalog");
  installCatalog(data);
}

async function refreshCatalog() {
  els.refresh.disabled = true;
  els.refresh.classList.add("loading");
  els.refresh.lastChild.textContent = " Refreshing…";
  try {
    const response = await fetch("/api/refresh", { method: "POST" });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Refresh failed");
    installCatalog(data);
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
els["load-more"].addEventListener("click", () => { state.visible += 48; renderGrid(); });
els["detail-close"].addEventListener("click", closeDetail);
document.addEventListener("keydown", event => {
  if (event.key === "/" && document.activeElement !== els.search) { event.preventDefault(); els.search.focus(); }
  if (event.key === "Escape") { if (state.selectedId) closeDetail(); else { els.search.value = ""; state.search = ""; renderGrid(); } }
});

loadCatalog().catch(error => {
  els.notice.textContent = error.message;
  els.notice.classList.remove("hidden");
});
