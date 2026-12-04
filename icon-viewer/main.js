import './style.css'

const collectionListEl = document.getElementById('collection-list');
const iconGridEl = document.getElementById('icon-grid');
const searchInput = document.getElementById('search-input');
const searchAllCheckbox = document.getElementById('search-all-checkbox');
const sizeSlider = document.getElementById('size-slider');
const statsLabel = document.getElementById('stats');
const deleteVisibleBtn = document.getElementById('delete-visible-btn');
// NOTE: the "Select Skin Tones" and "Select Fills" bulk helpers were removed
// 2026-08-12. They were built for an earlier book's pool job and had nothing to
// do with curating a book's cast; leaving them in only invited mis-clicks.
const themeToggle = document.getElementById('theme-toggle');
const themeIcon = document.getElementById('theme-icon');
const curateToggleBtn = document.getElementById('curate-toggle-btn');
const curateBar = document.getElementById('curate-bar');

let currentCollection = null;
let allIcons = [];
let filteredIcons = [];
let selectedPaths = new Set();

// ── Curation mode state ────────────────────────────────────────────────────
let curationMode = false;
let currentProject = 'pool';
let poolTags = {};          // { 'icon-name': 'K'|'W'|'L'|'G'|'X'|'E'|'?' }
let curationFilter = 'all';
// Book eligibility, written by the title's pipeline. `eligible` is a set of
// "collection/slug" keys; null means this project has no eligibility file and
// the whole feature stays hidden.
let bookEligible = null;
let bookTarget = 0;
let bookPages = 0;
let hoveredIconName = null;
let lastSelectedCardIndex = -1; // For shift-click support
const curateSelectedSlugs = new Set();
// One decision only: an icon is either excluded from the book, or it isn't.
// (Was ['?','B','E'] for an earlier book's three-way sort — retired 2026-08-12.)
const TAG_CYCLE = ['?', 'X'];

// --- Per-project TAG PALETTE (opt-in) -------------------------------------
// When the active project has a <proj>_palette.json, the viewer tags with named
// cast tags (keys -> tags) instead of the binary '?'/'X'. Null for projects with
// no palette, so their include/exclude curation is entirely unchanged.
let activePalette = null;          // [{key, tag, label, color}]
let paletteByKey = {};
let paletteByTag = {};

async function loadPalette() {
    try {
        const r = await fetch(`http://localhost:8845/api/v2/palette?project=${encodeURIComponent(currentProject)}`);
        const d = await r.json();
        const tags = Array.isArray(d.tags) ? d.tags : [];
        activePalette = tags.length ? tags : null;
    } catch (e) { activePalette = null; }
    paletteByKey = {}; paletteByTag = {};
    if (activePalette) for (const t of activePalette) {
        paletteByKey[String(t.key).toLowerCase()] = t;
        paletteByTag[t.tag] = t;
    }
    renderPaletteLegend();
}

function renderPaletteLegend() {
    let host = document.getElementById('palette-legend');
    if (!activePalette) { if (host) host.remove(); return; }
    const bar = document.getElementById('curate-bar');
    if (!host) {
        host = document.createElement('div');
        host.id = 'palette-legend';
        host.style.cssText = 'display:flex;flex-wrap:wrap;gap:6px;align-items:center;width:100%;margin-top:8px;';
        (bar || document.body).appendChild(host);
    }
    host.innerHTML = '<span style="font-size:11px;font-weight:700;color:var(--text-secondary);margin-right:2px;">Tag keys (hover an icon or select, then press):</span>' +
        activePalette.map(t =>
            `<span title="${t.label}" style="display:inline-flex;align-items:center;gap:5px;font-size:11px;font-weight:600;background:var(--bg-secondary);border:1px solid var(--border-color);border-radius:5px;padding:2px 7px;">` +
            `<kbd style="background:${t.color};color:#fff;border-radius:3px;padding:0 5px;font-family:inherit;font-weight:700;">${String(t.key).toUpperCase()}</kbd>${t.label}</span>`
        ).join('');
}

// Returns a collection-qualified slug so same-named icons from different
// collections are stored and tagged independently: e.g. "game-icons/bookshelf"
function iconKey(icon) {
    const coll = icon.collection || currentCollection || '';
    return coll ? `${coll}/${icon.name}` : icon.name;
}

// Looks up an icon's tag: tries the qualified key first, then the bare name
// so that tags saved before the key-format change still display correctly.
function getIconTag(icon) {
    const key = iconKey(icon);
    if (poolTags[key] !== undefined) return poolTags[key];
    return poolTags[icon.name] || '?';
}

// Drag Selection State
let isDragging = false;
let startX, startY;
let marquee = null;

// Context Menu State
const contextMenu = document.getElementById('context-menu');
const menuShowExplorer = document.getElementById('menu-show-explorer');
const menuCopyFile = document.getElementById('menu-copy-file');
const menuCopyImage = document.getElementById('menu-copy-image');
let contextMenuTargetIcon = null;
let contextMenuTargetCard = null;

// Hide context menu on click outside
document.addEventListener('click', () => {
    if (contextMenu && contextMenu.style.display === 'block') {
        contextMenu.style.display = 'none';
    }
});

// Theme Management
function initTheme() {
    const savedTheme = localStorage.getItem('theme') || 'light';
    if (savedTheme === 'dark') {
        document.body.classList.add('dark-theme');
        updateThemeIcon(true);
    }
}

function toggleTheme() {
    const isDark = document.body.classList.toggle('dark-theme');
    localStorage.setItem('theme', isDark ? 'dark' : 'light');
    updateThemeIcon(isDark);
}

function updateThemeIcon(isDark) {
    if (isDark) {
        themeIcon.innerHTML = '<circle cx="12" cy="12" r="5"/><line x1="12" y1="1" x2="12" y2="3"/><line x1="12" y1="21" x2="12" y2="23"/><line x1="4.22" y1="4.22" x2="5.64" y2="5.64"/><line x1="18.36" y1="18.36" x2="19.78" y2="19.78"/><line x1="1" y1="12" x2="3" y2="12"/><line x1="21" y1="12" x2="23" y2="12"/><line x1="4.22" y1="19.78" x2="5.64" y2="18.36"/><line x1="18.36" y1="5.64" x2="19.78" y2="4.22"/>';
        themeToggle.title = 'Switch to Light Mode';
    } else {
        themeIcon.innerHTML = '<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"></path>';
        themeToggle.title = 'Switch to Dark Mode';
    }
}

// Initialize
// The API spends ~10s indexing 100k+ icons before it starts listening. The page
// is usually up first, and a single failed fetch used to leave the sidebar and the
// project dropdown permanently empty with no clue why — the app never retried, so
// the only cure was a manual reload at the right moment. Wait for it instead.
async function waitForApi(tries = 40, delayMs = 1000) {
    for (let i = 0; i < tries; i++) {
        try {
            const r = await fetch('http://localhost:8845/api/collections');
            if (r.ok) return await r.json();
        } catch (e) { /* not listening yet */ }
        if (i === 0) {
            collectionListEl.innerHTML =
                '<li class="collection-item" style="opacity:.6;pointer-events:none">Starting server…</li>';
        }
        await new Promise(r => setTimeout(r, delayMs));
    }
    collectionListEl.innerHTML =
        '<li class="collection-item" style="opacity:.6;pointer-events:none">Server unreachable — is npm run dev running?</li>';
    return null;
}

async function init() {
    initTheme();
    themeToggle.addEventListener('click', toggleTheme);

    // Load existing tags (after loadProjects so currentProject is set)
    try { poolTags = {}; } catch(e) {}

    try {
        const collections = await waitForApi();
        if (!collections) return;
        await loadProjects();

        // Fetch tags now that currentProject is set
        try {
            const tagsRes = await fetch(`http://localhost:8845/api/v2/tags?project=${currentProject}`);
            poolTags = await tagsRes.json();
        } catch (e) { poolTags = {}; }
        await loadEligibility();
        await loadPalette();

        renderCollectionList(collections);
        
        // Setup size slider
        sizeSlider.addEventListener('input', (e) => {
            const size = e.target.value;
            document.documentElement.style.setProperty('--icon-size', `${size}px`);
        });
        
        // Setup search
        let searchDebounce = null;
        searchInput.addEventListener('input', () => {
            if (searchAllCheckbox.checked) {
                if (searchDebounce) clearTimeout(searchDebounce);
                searchDebounce = setTimeout(async () => {
                    const q = searchInput.value.trim();
                    if (q.length < 2) {
                        filteredIcons = [];
                        renderIcons([]);
                        statsLabel.textContent = `Type to search globally...`;
                        return;
                    }
                    try {
                        statsLabel.textContent = `Searching globally...`;
                        const res = await fetch(`http://localhost:8845/api/icons/search?q=${encodeURIComponent(q)}`);
                        filteredIcons = await res.json();
                        renderIcons(filteredIcons);
                        statsLabel.textContent = `${filteredIcons.length} results globally`;
                    } catch (err) {
                        console.error('Global search failed:', err);
                    }
                }, 300);
            } else {
                filterIcons();
                // Auto-select all results on new search
                if (searchInput.value.length > 0) {
                    selectedPaths = new Set(filteredIcons.map(i => i.relPath));
                    updateSelectionUI();
                }
            }
        });

        searchAllCheckbox.addEventListener('change', () => {
            if (searchAllCheckbox.checked) {
                searchInput.placeholder = "Search icons across ALL collections...";
                searchInput.disabled = false;
                searchInput.value = '';
                filteredIcons = [];
                renderIcons([]);
                statsLabel.textContent = `Global search active`;
            } else {
                searchInput.placeholder = "Search icons in this collection...";
                if (currentCollection) {
                    searchInput.value = '';
                    filterIcons();
                } else {
                    searchInput.disabled = true;
                }
            }
        });

        // Setup Mass Delete
        deleteVisibleBtn.addEventListener('click', handleMassDelete);

        // (Select Skin Tones / Select Fills handlers removed 2026-08-12 — see note at top.)

        // Setup Drag Selection
        setupDragSelection();
        
        // Setup Context Menu Actions
        menuShowExplorer.addEventListener('click', async () => {
            console.log('[Explorer] Clicked. Target:', contextMenuTargetIcon, 'Card:', contextMenuTargetCard);
            if (!contextMenuTargetIcon || !contextMenuTargetCard) {
                console.warn('[Explorer] Bailing — target not set.');
                return;
            }
            const icon = contextMenuTargetIcon;
            const targetCollection = icon.collection || currentCollection;
            console.log('[Explorer] Sending relPath:', icon.relPath, 'collection:', targetCollection);
            try {
                const r = await fetch('http://localhost:8845/api/icons/explore', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        collection: targetCollection,
                        relPath: icon.relPath
                    })
                });
                const data = await r.json();
                console.log('[Explorer] Response:', data);
            } catch (err) {
                console.error('Failed to open explorer:', err);
            }
        });

        menuCopyFile.addEventListener('click', async () => {
            if (!contextMenuTargetIcon || !contextMenuTargetCard) return;
            const icon = contextMenuTargetIcon;
            const card = contextMenuTargetCard;
            const targetCollection = icon.collection || currentCollection;
            try {
                const response = await fetch('/api/icons/copy', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        collection: targetCollection,
                        relPath: icon.relPath
                    })
                });
                
                if (response.ok) {
                    const nameEl = card.querySelector('.icon-name');
                    const originalName = nameEl.textContent;
                    nameEl.textContent = 'File Copied!';
                    nameEl.style.color = '#10b981';
                    setTimeout(() => {
                        nameEl.textContent = originalName;
                        nameEl.style.color = '';
                    }, 1500);
                }
            } catch (err) {
                console.error('Failed to copy file:', err);
            }
        });

        menuCopyImage.addEventListener('click', async () => {
            if (!contextMenuTargetIcon || !contextMenuTargetCard) return;
            const icon = contextMenuTargetIcon;
            const card = contextMenuTargetCard;
            
            try {
                // Fetch the raw SVG text
                const img = card.querySelector('img');
                const response = await fetch(img.src);
                const svgText = await response.text();
                
                // Copy plain text SVG so tools like Canva/Figma parse it as vector
                await navigator.clipboard.writeText(svgText);
                
                const nameEl = card.querySelector('.icon-name');
                const originalName = nameEl.textContent;
                nameEl.textContent = 'SVG Copied!';
                nameEl.style.color = '#10b981';
                setTimeout(() => {
                    nameEl.textContent = originalName;
                    nameEl.style.color = '';
                }, 1500);
            } catch (err) {
                console.error('Failed to copy SVG:', err);
                alert('Failed to copy SVG data to clipboard.');
            }
        });
        
    } catch (err) {
        console.error('Failed to load collections:', err);
        statsLabel.textContent = 'Error connecting to server';
    }
}

function renderCollectionList(collections) {
    const totalIcons = collections.reduce((sum, c) => sum + (c.count || 0), 0);
    
    const sidebarHeader = document.querySelector('.sidebar-header');
    let totalEl = document.getElementById('total-tally');
    if (!totalEl) {
        totalEl = document.createElement('div');
        totalEl.id = 'total-tally';
        totalEl.className = 'total-tally';
        sidebarHeader.appendChild(totalEl);
    }
    totalEl.textContent = `${totalIcons.toLocaleString()} Total Icons`;

    collectionListEl.innerHTML = collections.map(coll => {
        const name = typeof coll === 'string' ? coll : coll.name;
        const count = (coll && typeof coll === 'object' && coll.count) ? coll.count.toLocaleString() : '0';
        return `
            <li class="collection-item" data-coll="${name}">
                <span class="coll-name">${name}</span>
                <span class="coll-tally">${count}</span>
            </li>
        `;
    }).join('');
    
    collectionListEl.querySelectorAll('.collection-item').forEach(item => {
        item.addEventListener('click', () => loadCollection(item.dataset.coll));
    });

    ensureWholeBookItem();
}

// Injected rather than living in index.html, because renderCollectionList
// replaces the list's innerHTML wholesale and would wipe a static entry.
// Idempotent, so it can be called again whenever the project changes.
function ensureWholeBookItem() {
    document.getElementById('whole-book-item')?.remove();
    if (!bookEligible) return;
    const li = document.createElement('li');
    li.className = 'collection-item';
    li.id = 'whole-book-item';
    li.style.cssText = 'font-weight:700;border-bottom:1px solid var(--border-color);margin-bottom:6px';
    li.innerHTML = `<span class="coll-name">📖 The whole book</span>
                    <span class="coll-tally" id="whole-book-count"></span>`;
    li.addEventListener('click', loadWholeBook);
    collectionListEl.prepend(li);
    const c = document.getElementById('whole-book-count');
    if (c) c.textContent = liveEligibleCount().toLocaleString();
}

// Every icon that would appear in the book, from all collections at once, sorted
// so the same emoji in different house styles sits together. Folder-by-folder
// curation cannot show that, and it is the only way to judge near-duplicates.
async function loadWholeBook() {
    currentCollection = null;
    document.querySelectorAll('.collection-item').forEach(i => i.classList.remove('active'));
    document.getElementById('whole-book-item')?.classList.add('active');
    iconGridEl.innerHTML = `<div class="empty-state"><div class="empty-icon">📖</div><h3>Loading the whole book…</h3></div>`;
    statsLabel.textContent = 'Loading…';
    try {
        const res = await fetch(`http://localhost:8845/api/v2/book-icons?project=${encodeURIComponent(currentProject)}`);
        allIcons = await res.json();
    } catch (e) {
        iconGridEl.innerHTML = `<div class="empty-state"><h3>Could not load the book</h3></div>`;
        return;
    }
    filteredIcons = allIcons;
    searchInput.disabled = false;
    searchInput.value = '';
    if (!curationMode) {
        await toggleCurationMode();
    } else {
        updateCurateCounts();
        renderIconsWithTags(allIcons);
    }
    statsLabel.textContent = `${allIcons.length.toLocaleString()} icons in the book`;
}

async function loadCollection(name) {
    collectionListEl.querySelectorAll('.collection-item').forEach(el => {
        el.classList.toggle('active', el.dataset.coll === name);
    });
    
    currentCollection = name;
    iconGridEl.innerHTML = '';
    statsLabel.textContent = `Loading ${name}...`;
    searchInput.disabled = true;
    searchInput.value = '';
    selectedPaths.clear();
    deleteVisibleBtn.style.display = 'none';
    
    for (let i = 0; i < 20; i++) {
        const skeleton = document.createElement('div');
        skeleton.className = 'icon-card skeleton';
        skeleton.style.height = `${sizeSlider.value * 1.5}px`;
        iconGridEl.appendChild(skeleton);
    }

    try {
        const response = await fetch(`http://localhost:8845/api/icons/${name}`);
        allIcons = await response.json();
        filteredIcons = allIcons;
        
        statsLabel.textContent = `${allIcons.length} icons in ${name}`;
        searchInput.disabled = false;
        renderIcons(allIcons);
        if (curationMode) {
            updateCurateCounts();
        }
    } catch (err) {
        console.error('Failed to load icons:', err);
        statsLabel.textContent = 'Failed to load icons';
    }
}

function renderIconsNormal(icons) {
    if (icons.length === 0) {
        iconGridEl.innerHTML = `
            <div class="empty-state">
              <div class="empty-icon">🔍</div>
              <h3>No icons found</h3>
              <p>Try a different search term or collection.</p>
            </div>
        `;
        return;
    }

    iconGridEl.innerHTML = '';
    icons.forEach(icon => {
        const card = document.createElement('div');
        const isSelected = selectedPaths.has(icon.relPath);
        card.className = `icon-card ${isSelected ? 'selected' : ''}`;
        card.title = icon.name;
        card.dataset.name = iconKey(icon); // collection-qualified slug for precise tag matching
        card.dataset.path = icon.relPath;
        card.dataset.slug = icon.name;
        
        card.innerHTML = `
            <div class="selection-overlay"></div>
            <div class="icon-preview">
                <img src="${icon.url}" alt="${icon.name}" loading="lazy" />
            </div>
            <div class="icon-name">${icon.name}</div>
            ${icon.collection ? `<div class="collection-badge" title="${icon.collection}">${icon.collection}</div>` : ''}
        `;
        
        card.addEventListener('mouseenter', () => { hoveredIconName = icon.name; hoveredIcon = icon; });
        card.addEventListener('mouseleave', () => { hoveredIconName = null; hoveredIcon = null; });
        
        card.addEventListener('click', (e) => {
            if (e.shiftKey || e.ctrlKey) {
                toggleSelection(icon.relPath, card);
            } else {
                // If normal click, maybe we just want to toggle?
                // The user asked for "delete selections manually", so clicking should toggle.
                toggleSelection(icon.relPath, card);
            }
        });

        // Right-click to open custom context menu
        card.addEventListener('contextmenu', (e) => {
            e.preventDefault();
            contextMenuTargetIcon = icon;
            contextMenuTargetCard = card;
            
            contextMenu.style.display = 'block';
            
            // Basic boundary checks
            let x = e.pageX;
            let y = e.pageY;
            if (x + 200 > window.innerWidth) x = window.innerWidth - 200;
            if (y + 100 > window.innerHeight) y = window.innerHeight - 100;
            
            contextMenu.style.left = `${x}px`;
            contextMenu.style.top = `${y}px`;
        });
        
        iconGridEl.appendChild(card);
    });
}

// Track hovered icon object (not just name)
let hoveredIcon = null;



function toggleSelection(path, cardEl) {
    if (selectedPaths.has(path)) {
        selectedPaths.delete(path);
        cardEl.classList.remove('selected');
    } else {
        selectedPaths.add(path);
        cardEl.classList.add('selected');
    }
    updateDeleteButton();
}

function updateSelectionUI() {
    const cards = iconGridEl.querySelectorAll('.icon-card');
    cards.forEach(card => {
        const path = card.dataset.path;
        if (selectedPaths.has(path)) {
            card.classList.add('selected');
        } else {
            card.classList.remove('selected');
        }
    });
    updateDeleteButton();
}

function updateDeleteButton() {
    const count = selectedPaths.size;
    
    if (count > 0) {
        deleteVisibleBtn.style.display = 'block';
        deleteVisibleBtn.textContent = `Delete ${count} Selected`;
        deleteVisibleBtn.disabled = false;
    } else {
        deleteVisibleBtn.style.display = 'none';
        deleteVisibleBtn.disabled = false;
    }
}

function filterIcons() {
    const query = searchInput.value.toLowerCase();
    filteredIcons = allIcons.filter(icon => 
        icon.name.toLowerCase().includes(query) || 
        icon.relPath.toLowerCase().includes(query)
    );
    
    renderIcons(filteredIcons);
    statsLabel.textContent = `${filteredIcons.length} matching icons`;
}

function setupDragSelection() {
    const container = document.querySelector('.gallery-container');

    container.addEventListener('mousedown', (e) => {
        // Only start if clicking the background or with Shift
        if (e.target === container || e.target === iconGridEl || e.shiftKey) {
            isDragging = true;
            startX = e.clientX;
            startY = e.clientY;
            
            // Curation and deletion keep separate selections. Dragging used to
            // fill the DELETE set only, so cards lit up but X had nothing to act
            // on — and curation cards carry no dataset.path, so it was collecting
            // `undefined` anyway.
            if (!e.shiftKey && !e.ctrlKey) {
                if (curationMode) {
                    curateSelectedSlugs.clear();
                    iconGridEl.querySelectorAll('.curation-card.selected')
                        .forEach(c => c.classList.remove('selected'));
                    updateCurationBar();
                } else {
                    selectedPaths.clear();
                    updateSelectionUI();
                }
            }

            marquee = document.createElement('div');
            marquee.className = 'selection-marquee';
            document.body.appendChild(marquee);
            
            e.preventDefault();
        }
    });

    window.addEventListener('mousemove', (e) => {
        if (!isDragging || !marquee) return;

        const currentX = e.clientX;
        const currentY = e.clientY;

        const left = Math.min(startX, currentX);
        const top = Math.min(startY, currentY);
        const width = Math.abs(startX - currentX);
        const height = Math.abs(startY - currentY);

        marquee.style.left = `${left}px`;
        marquee.style.top = `${top}px`;
        marquee.style.width = `${width}px`;
        marquee.style.height = `${height}px`;

        // Check intersections
        const marqueeRect = marquee.getBoundingClientRect();
        const cards = iconGridEl.querySelectorAll('.icon-card');
        
        cards.forEach(card => {
            const cardRect = card.getBoundingClientRect();
            const intersects = !(marqueeRect.right < cardRect.left || 
                                marqueeRect.left > cardRect.right || 
                                marqueeRect.bottom < cardRect.top || 
                                marqueeRect.top > cardRect.bottom);
            
            if (!intersects) return;
            card.classList.add('selected');
            if (curationMode) {
                curateSelectedSlugs.add(card.dataset.name);   // collection/slug key
            } else {
                selectedPaths.add(card.dataset.path);
            }
        });

        if (curationMode) updateCurationBar();
        else updateDeleteButton();
    });

    window.addEventListener('mouseup', () => {
        if (isDragging) {
            isDragging = false;
            if (marquee) {
                marquee.remove();
                marquee = null;
            }
        }
    });
}

async function handleMassDelete() {
    const count = selectedPaths.size;
    if (count === 0) return;

    if (!confirm(`Are you sure you want to PERMANENTLY DELETE these ${count} selected icons?`)) {
        return;
    }

    if (!confirm(`FINAL WARNING: This will delete the SVG files and the PNG cache. Proceed?`)) {
        return;
    }

    try {
        deleteVisibleBtn.disabled = true;
        
        const allPaths = Array.from(selectedPaths);
        const BATCH_SIZE = 500;
        let deletedTotal = 0;

        for (let i = 0; i < allPaths.length; i += BATCH_SIZE) {
            const batch = allPaths.slice(i, i + BATCH_SIZE);
            deleteVisibleBtn.textContent = `Deleting ${i + 1}-${Math.min(i + BATCH_SIZE, allPaths.length)}...`;

            const payload = {
                icons: batch.map(path => ({
                    collection: currentCollection,
                    relPath: path
                }))
            };

            const response = await fetch('http://localhost:8845/api/icons/delete', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });

            const result = await response.json();
            deletedTotal += result.deleted;
        }

        alert(`Successfully deleted ${deletedTotal} icons.`);
        
        selectedPaths.clear();
        await loadCollection(currentCollection);
        
    } catch (err) {
        console.error('Delete failed:', err);
        alert('An error occurred during deletion. Some icons might not have been deleted.');
    } finally {
        deleteVisibleBtn.disabled = false;
        deleteVisibleBtn.textContent = 'Delete Selected';
    }
}

// ── Curation Functions ─────────────────────────────────────────────────────

async function loadProjects() {
    try {
        const res = await fetch('http://localhost:8845/api/v2/projects');
        const projects = await res.json();
        const select = document.getElementById('project-select');
        if (select) {
            // Always ensure 'pool' appears first — it has no tags file so the server scan misses it
            const all = ['pool', ...projects.filter(p => p !== 'pool')];
            select.innerHTML = all.map(p => `<option value="${p}">${p}</option>`).join('');
            // Only set value if the target project actually exists in the list
            if (all.includes(currentProject)) select.value = currentProject;
            updateCurationButtonVisibility();
            // Wipe old listeners by replacing the element with a clone
            const fresh = select.cloneNode(true);
            select.parentNode.replaceChild(fresh, select);
            fresh.value = all.includes(currentProject) ? currentProject : all[0];
            fresh.addEventListener('change', async (e) => {
                currentProject = e.target.value;
                updateCurationButtonVisibility();
                // Eligibility is per-project, so it has to be refetched here. The
                // app starts on 'pool', which has no eligibility file, so without
                // this the book view would never appear after switching.
                await loadEligibility();
                await loadPalette();
                ensureWholeBookItem();
                if (curationMode) {
                    if (currentProject === 'pool') {
                        toggleCurationMode();
                    } else {
                        await loadTags();
                        updateCurateCounts();
                        renderIconsWithTags(searchInput.value.length > 0 ? filteredIcons : allIcons);
                    }
                }
            });
        }
    } catch(e) { console.error('Failed to load projects', e); }
}

async function handleNewProject() {
    const name = prompt('Enter new project name:');
    if (!name || !name.trim() || name.trim() === 'pool') return;
    const projName = name.trim();

    try {
        const res = await fetch('http://localhost:8845/api/v2/projects', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ name: projName })
        });
        if (!res.ok) {
            const err = await res.json().catch(() => ({}));
            alert(`Failed to create project: ${err.error || res.statusText}`);
            return;
        }
    } catch(e) {
        alert(`Could not reach server. Is it running?\n${e.message}`);
        return;
    }

    // Switch to the new project
    currentProject = projName;
    poolTags = {};
    await loadProjects(); // rebuilds the select with the new project included
    updateCurationButtonVisibility();

    // Auto-open curation mode so the user can start tagging immediately
    if (!curationMode) {
        await toggleCurationMode();
    } else {
        await loadTags();
        updateCurateCounts();
        if (filteredIcons.length > 0 || allIcons.length > 0) {
            renderIconsWithTags(searchInput.value.length > 0 ? filteredIcons : allIcons);
        }
    }
}

function updateCurationButtonVisibility() {
    const btn = document.getElementById('curate-toggle-btn');
    if (btn) {
        btn.style.display = currentProject === 'pool' ? 'none' : 'inline-block';
    }
}

async function loadTags() {
    try {
        const res = await fetch(`http://localhost:8845/api/v2/tags?project=${encodeURIComponent(currentProject)}`);
        poolTags = await res.json();
    } catch(e) { poolTags = {}; }
}

async function saveTag(slug, tag) {
    // Immediate local state update
    if (tag === '?') delete poolTags[slug]; else poolTags[slug] = tag;
    updateCurateCounts();
    // Immediate visual update — exact key match only (collection-qualified slug prevents cross-collection bleed)
    [...iconGridEl.querySelectorAll('.icon-card')]
        .filter(c => c.dataset.name === slug)
        .forEach(c => applyTagToCard(c, tag));
    // Async persist
    try {
        await fetch('http://localhost:8845/api/v2/tags', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ project: currentProject, slug, tag })
        });
    } catch(e) { console.error('[Tags] Failed to save', e); }
}

async function saveTagBulk(slugs, tag) {
    // Immediate local state + count update
    slugs.forEach(slug => { if (tag === '?') delete poolTags[slug]; else poolTags[slug] = tag; });
    updateCurateCounts();
    // Async persist — project goes in the request body (server reads req.body, not req.query)
    try {
        await fetch('http://localhost:8845/api/v2/tags/bulk', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ project: currentProject, slugs, tag })
        });
    } catch(e) { console.error('[Tags] Failed to save bulk', e); }
}

function cycleTag(slug) {
    const cur = poolTags[slug] || '?';
    const idx = TAG_CYCLE.indexOf(cur);
    const next = TAG_CYCLE[(idx + 1) % TAG_CYCLE.length];
    saveTag(slug, next);
}

function applyTagToCard(card, tag) {
    card.dataset.tag = tag;
    let badge = card.querySelector('.tag-badge');

    if (tag === '?') {
        if (badge) badge.remove();
        return;
    }

    if (!badge) {
        badge = document.createElement('div');
        badge.className = 'tag-badge';
        badge.addEventListener('click', (e) => {
            e.stopPropagation();
            cycleTag(card.dataset.name);
        });
        card.appendChild(badge);
    }
    const pal = paletteByTag[tag];
    if (pal) {
        // Palette (cast) tag: coloured badge showing the key; full label on hover.
        badge.className = 'tag-badge tag-badge-palette';
        badge.style.background = pal.color;
        badge.style.color = '#fff';
        badge.textContent = String(pal.key).toUpperCase();
        badge.title = pal.label;
    } else {
        badge.className = `tag-badge tag-badge-${tag}`;
        badge.style.background = '';
        badge.style.color = '';
        badge.textContent = tag;
        badge.title = '';
    }
}

// Apply a tag to the current curation target (all selected, else the hovered icon),
// with toggle-off if it already carries that tag. Shared by the 'X' key and the
// per-project palette keys, so cast tagging behaves exactly like exclude tagging.
function applyTagCuration(tag) {
    const probe = curateSelectedSlugs.size > 0
        ? Array.from(curateSelectedSlugs)[0]
        : hoveredIconName;
    const next = (probe && poolTags[probe] === tag) ? '?' : tag;

    if (curateSelectedSlugs.size > 0) {
        const names = Array.from(curateSelectedSlugs);
        iconGridEl.querySelectorAll('.icon-card.selected').forEach(card => {
            applyTagToCard(card, next);
            card.classList.remove('selected');
        });
        curateSelectedSlugs.clear();
        updateCurationBar();
        saveTagBulk(names, next);
        return true;
    }
    if (hoveredIconName) {
        const slug = hoveredIconName;
        [...iconGridEl.querySelectorAll('.icon-card')]
            .filter(c => c.dataset.name === slug || c.dataset.slug === slug)
            .forEach(c => applyTagToCard(c, next));
        saveTagBulk([slug], next);
        return true;
    }
    return false;
}

function isEligible(icon) {
    if (!bookEligible) return true;
    if (!bookEligible.has(iconKey(icon))) return false;
    return getIconTag(icon) !== 'X';       // excluded since the file was written
}

// The pipeline's eligible set is a snapshot; every X pressed since then removes
// one from it. Recount against the live tags so the budget moves as you work,
// instead of only after re-running export_eligibility.py.
function liveEligibleCount() {
    if (!bookEligible) return 0;
    let n = 0;
    for (const key of bookEligible) {
        const bare = key.slice(key.indexOf('/') + 1);
        if (poolTags[key] !== 'X' && poolTags[bare] !== 'X') n++;
    }
    return n;
}

async function loadEligibility() {
    try {
        const r = await fetch(`http://localhost:8845/api/v2/eligible?project=${encodeURIComponent(currentProject)}`);
        const d = await r.json();
        bookEligible = d.eligible ? new Set(Object.keys(d.eligible)) : null;
        bookTarget = d.target || 0;
        bookPages = d.pages || 0;
    } catch (e) {
        bookEligible = null; bookTarget = 0; bookPages = 0;
    }
    renderBudget();
}

// The headline the author actually needs: how many icons are still in the running
// book-wide, against how many cells the book has to fill. Per-collection counts
// cannot answer "have I excluded too many?" — only this can.
function renderBudget() {
    const el = document.getElementById('book-budget');
    const pill = document.getElementById('count-ELIGIBLE');
    if (!el) return;
    if (!bookEligible) {
        el.textContent = '';
        if (pill) pill.style.display = 'none';
        return;
    }
    if (pill) pill.style.display = '';
    const have = liveEligibleCount();
    const spare = have - bookTarget;
    const state = spare >= 0
        ? `${spare.toLocaleString()} spare`
        : `SHORT by ${(-spare).toLocaleString()} — restore some exclusions`;
    el.textContent = `Book budget: ${have.toLocaleString()} eligible / ${bookTarget.toLocaleString()} needed for ${bookPages} pages · ${state}`;
    el.style.color = spare >= 0 ? '' : '#ef4444';
}

// Selects every card currently rendered — which after a search means exactly the
// search results, since renderIconsWithTags only draws the filtered set.
function selectAllShown() {
    const cards = iconGridEl.querySelectorAll('.curation-card');
    cards.forEach(card => {
        curateSelectedSlugs.add(card.dataset.name);
        card.classList.add('selected');
    });
    updateCurationBar();
    return cards.length;
}

function updateCurateCounts() {
    // Counts are for the CURRENT COLLECTION only — allIcons is whatever is loaded.
    // The book-wide excluded total is whatever ends up in the project's tag file,
    // which is what the replacement script reads.
    const counts = { X: 0, '?': 0 };
    allIcons.forEach(icon => {
        const tag = getIconTag(icon);
        if (counts[tag] !== undefined) counts[tag]++;
        else counts['?']++;
    });

    const xEl = document.getElementById('count-X');
    if (xEl) xEl.textContent = `Excluded: ${counts.X}`;

    const qEl = document.getElementById('count-Q');
    if (qEl) qEl.textContent = `Kept: ${counts['?']}`;

    const eEl = document.getElementById('count-ELIGIBLE');
    if (eEl && bookEligible) {
        eEl.textContent = `In the book: ${allIcons.filter(isEligible).length}`;
    }

    document.getElementById('count-ALL').textContent = `All (${allIcons.length})`;
    renderBudget();
}

function renderIconsWithTags(icons) {
    iconGridEl.innerHTML = '';
    const filtered =
        curationFilter === 'all' ? icons
        : curationFilter === 'eligible' ? icons.filter(isEligible)
        : icons.filter(i => getIconTag(i) === curationFilter);

    if (filtered.length === 0) {
        iconGridEl.innerHTML = `<div class="empty-state"><div class="empty-icon">🏷️</div><h3>No icons with this tag</h3></div>`;
        return;
    }

    filtered.forEach((icon, index) => {
        const key = iconKey(icon);  // unique per-collection slug
        const tag = getIconTag(icon);  // qualified key with bare-name fallback
        const card = document.createElement('div');
        const isSelected = curateSelectedSlugs.has(key);
        // Dim anything that could never reach the book, so a glance separates
        // "I decided against this" from "this was never on the table".
        const ineligible = bookEligible && tag !== 'X' && !isEligible(icon);
        card.className = `icon-card curation-card ${isSelected ? 'selected' : ''}`;
        if (ineligible) card.style.opacity = '0.28';
        card.dataset.name = key;
        card.dataset.index = index;
        
        card.innerHTML = `
            <div class="icon-preview">
                <img src="${icon.url}" alt="${icon.name}" loading="lazy" />
            </div>
            <div class="icon-name">${icon.name}</div>
        `;
        applyTagToCard(card, tag);

        card.addEventListener('mouseenter', () => { hoveredIconName = key; hoveredIcon = icon; });
        card.addEventListener('mouseleave', () => { hoveredIconName = null; hoveredIcon = null; });
        
        card.addEventListener('click', (e) => {
            if (e.shiftKey && lastSelectedCardIndex !== -1) {
                const start = Math.min(lastSelectedCardIndex, index);
                const end = Math.max(lastSelectedCardIndex, index);
                const cards = iconGridEl.querySelectorAll('.curation-card');
                for (let i = start; i <= end; i++) {
                    const c = cards[i];
                    curateSelectedSlugs.add(c.dataset.name);
                    c.classList.add('selected');
                }
            } else if (e.ctrlKey || e.altKey) {
                if (curateSelectedSlugs.has(key)) {
                    curateSelectedSlugs.delete(key);
                    card.classList.remove('selected');
                } else {
                    curateSelectedSlugs.add(key);
                    card.classList.add('selected');
                }
                lastSelectedCardIndex = index;
            } else {
                cycleTag(key);
                lastSelectedCardIndex = index;
            }
            updateCurationBar();
        });

        iconGridEl.appendChild(card);
    });
    
    statsLabel.textContent = `${filtered.length} icons${curationFilter !== 'all' ? ` tagged [${curationFilter}]` : ''}`;
}

function updateCurationBar() {
    const count = curateSelectedSlugs.size;
    const selectionInfo = document.getElementById('curation-selection-info');
    if (selectionInfo) {
        selectionInfo.textContent = count > 0 ? `${count} icons selected` : '';
    }
}

function setCurationFilter(f) {
    curationFilter = f;
    document.querySelectorAll('.tag-pill').forEach(p => {
        p.classList.toggle('active', p.dataset.filter === f);
    });
    if (curationMode) renderIconsWithTags(searchInput.value.length > 0 ? filteredIcons : allIcons);
}

async function toggleCurationMode() {
    curationMode = !curationMode;
    document.body.classList.toggle('curate-active', curationMode);
    curateToggleBtn.classList.toggle('active', curationMode);
    curateToggleBtn.textContent = curationMode ? '✅ Curating...' : '🏷 Curate Pool';
    curateBar.style.display = curationMode ? 'flex' : 'none';
    deleteVisibleBtn.style.display = 'none';

    if (curationMode) {
        await loadTags();
        await loadEligibility();
        updateCurateCounts();
        renderIconsWithTags(searchInput.value.length > 0 ? filteredIcons : allIcons);
    } else {
        curationFilter = 'all';
        if (currentCollection) renderIconsNormal(searchInput.value.length > 0 ? filteredIcons : allIcons);
    }
}

    // Mass Tagging Keyboard Shortcuts
    document.addEventListener('keydown', async (e) => {
        if (!curationMode) return;
        
        // If the search bar has focus, let the user type. 
        // But if they press ENTER or ESC, blur the search bar to re-enable curation shortcuts.
        if (e.target.id === 'search-input') {
            // Ctrl+A is let through and redirected at the grid. Typing a search
            // term leaves focus in the box, so the reflex "search, Ctrl+A, X" used
            // to select the SEARCH TEXT and then type an x — the tag never landed.
            // Blur first so the X immediately afterwards reaches the grid too.
            if (e.ctrlKey && e.key.toLowerCase() === 'a') {
                e.preventDefault();
                e.target.blur();
                selectAllShown();
                return;
            }
            if (e.key === 'Enter' || e.key === 'Escape') {
                e.target.blur();
            }
            return;
        }

        // Ctrl+A: Select all visible in curation view
        if (e.ctrlKey && e.key.toLowerCase() === 'a') {
            e.preventDefault();
            selectAllShown();
            return;
        }

        // Escape: Clear selection
        if (e.key === 'Escape') {
            curateSelectedSlugs.clear();
            iconGridEl.querySelectorAll('.curation-card.selected').forEach(c => c.classList.remove('selected'));
            updateCurationBar();
            return;
        }

        const key = e.key.toLowerCase();

        // Per-project palette keys (cast tagging). Only fires when this project has a
        // palette; otherwise these keys do nothing and X-curation is untouched.
        if (activePalette && paletteByKey[key]) {
            e.preventDefault();
            applyTagCuration(paletteByKey[key].tag);
            return;
        }

        if (key === 'x') {
            // Toggle. Pressing X on something already excluded restores it, so a
            // mis-click is undone the same way it was made — no separate clear key.
            e.preventDefault();
            applyTagCuration('X');
        }
    });

// Wire up curation UI after DOM is ready
curateToggleBtn.addEventListener('click', toggleCurationMode);
document.getElementById('select-shown-btn').addEventListener('click', () => {
    // Blur the search box on the way through, so the X that follows reaches the grid.
    searchInput.blur();
    selectAllShown();
});
document.querySelectorAll('.tag-pill').forEach(pill => {
    pill.addEventListener('click', () => setCurationFilter(pill.dataset.filter));
});
document.getElementById('new-project-btn').addEventListener('click', handleNewProject);

document.getElementById('clear-tags-btn').addEventListener('click', async () => {
    if (!confirm(`Clear ALL tags for project "${currentProject}"? This cannot be undone.`)) return;
    poolTags = {};
    updateCurateCounts();
    renderIconsWithTags(searchInput.value.length > 0 ? filteredIcons : allIcons);
    try {
        await fetch(`http://localhost:8845/api/v2/tags?project=${encodeURIComponent(currentProject)}`, { method: 'DELETE' });
    } catch(e) { console.error('[Tags] Clear failed', e); }
});


// Central dispatch — curation mode routes to renderIconsWithTags
function renderIcons(icons) {
    if (curationMode) { renderIconsWithTags(icons); return; }
    renderIconsNormal(icons);
}

// --- CONTEXT MENU LOGIC ---
let rightClickTargetIcon = null;

window.addEventListener('contextmenu', (e) => {
    const card = e.target.closest('.icon-card');
    if (card) {
        e.preventDefault();
        // It might be from a global search (in filteredIcons) or a local view (allIcons)
        const path = card.dataset.path;
        contextMenuTargetIcon = filteredIcons.find(i => i.relPath === path) || allIcons.find(i => i.relPath === path);
        contextMenuTargetCard = card;
        
        contextMenu.style.display = 'block';
        contextMenu.style.left = `${e.clientX}px`;
        contextMenu.style.top = `${e.clientY}px`;
    } else {
        contextMenu.style.display = 'none';
    }
});



init();


