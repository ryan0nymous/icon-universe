const express = require('express');
const cors = require('cors');
const path = require('path');
const fs = require('fs'); // Standard FS
const { execFile } = require('child_process');
const app = express();
const PORT = 8845;

// --- DATA PATHS ---
// Defaults sit next to the pipeline scripts (collections/ is filled by 01_collect.sh).
// Override with the COLLECTIONS_ROOT and V2_DATA_DIR environment variables.
const COLLECTIONS_ROOT = process.env.COLLECTIONS_ROOT || path.resolve(__dirname, '..', 'collections');
const V2_DATA_DIR = process.env.V2_DATA_DIR || path.resolve(__dirname, '..', 'v2_data');
fs.mkdirSync(V2_DATA_DIR, { recursive: true });

// --- DEBOUNCED SAVING ---
let saveTimeout = null;
let pendingProjects = new Set();
const tagsCache = {}; // { project: { slug: tag } }

function debounceSave(projectName) {
    pendingProjects.add(projectName);
    if (saveTimeout) clearTimeout(saveTimeout);
    saveTimeout = setTimeout(() => {
        for (const proj of pendingProjects) {
            const filePath = path.join(V2_DATA_DIR, `${proj}_tags.json`);
            try {
                fs.writeFileSync(filePath, JSON.stringify(tagsCache[proj], null, 2));
                // Re-stamp, or the write we just made looks like an external edit
                // and the very next read throws the cache away.
                try { tagsMtime[proj] = fs.statSync(filePath).mtimeMs; } catch (e) {}
                console.log(`[Server] Saved tags for ${proj}`);
            } catch (e) { console.error(`[Server] Failed to save ${proj}`, e); }
        }
        pendingProjects.clear();
    }, 2000); 
}

// Tracks the file mtime behind each cached project so a tag file rewritten by a
// script on disk is picked up instead of being silently overwritten from a stale
// in-memory copy on the next save. That bit once: a pipeline re-seed dropped the
// file to 170 marks, the server still held the previous 424, and the next tag
// write flushed the old set straight back over it.
const tagsMtime = {};

function getProjectTagsSync(name) {
    const projName = name || 'pool';
    const filePath = path.join(V2_DATA_DIR, `${projName}_tags.json`);

    let mtime = 0;
    try { mtime = fs.statSync(filePath).mtimeMs; } catch (e) { mtime = 0; }

    if (tagsCache[projName] && tagsMtime[projName] === mtime) {
        return tagsCache[projName];
    }

    if (mtime) {
        try {
            tagsCache[projName] = JSON.parse(fs.readFileSync(filePath, 'utf8'));
        } catch (e) { tagsCache[projName] = {}; }
    } else {
        tagsCache[projName] = {};
    }
    tagsMtime[projName] = mtime;
    return tagsCache[projName];
}

app.use(cors());
app.use(express.json({ limit: '50mb' }));
app.use('/icons', express.static(COLLECTIONS_ROOT));

// --- API ROUTES ---

let globalIconCache = [];

function buildGlobalIconCache() {
    console.log(`[Server] Building global icon cache...`);
    globalIconCache = [];
    try {
        const dirs = fs.readdirSync(COLLECTIONS_ROOT);
        for (const dir of dirs) {
            if (dir.startsWith('.') || dir === 'node_modules') continue;
            const full = path.join(COLLECTIONS_ROOT, dir);
            if (fs.statSync(full).isDirectory()) {
                const COLLECTION_SUBPATHS = { 'tabler-icons': 'icons/outline' };
                const subpath = COLLECTION_SUBPATHS[dir] || '';
                const walkRoot = subpath ? path.join(full, subpath) : full;
                const walkBase = subpath || '';

                const walk = (currentDir, relBase = '') => {
                    const items = fs.readdirSync(currentDir);
                    for (const item of items) {
                        const fullItem = path.join(currentDir, item);
                        const rel = path.join(relBase, item);
                        const stats = fs.statSync(fullItem);
                        
                        if (stats.isDirectory()) {
                            const blacklisted = ['node_modules', '.git', 'src', 'eps', 'pdf', 'png', '1.', '2.', '3.'];
                            if (blacklisted.some(b => item.includes(b))) continue;
                            walk(fullItem, rel);
                        } else if (item.toLowerCase().endsWith('.svg')) {
                            const relPathFromRoot = subpath 
                                ? `${subpath}/${rel}`.replace(/\\/g, '/')
                                : rel.replace(/\\/g, '/');
                            globalIconCache.push({
                                name: item.replace('.svg', ''),
                                relPath: rel,
                                collection: dir,
                                url: `/icons/${dir}/${relPathFromRoot}`
                            });
                        }
                    }
                };
                try { walk(walkRoot, ''); } catch(e) {}
            }
        }
        console.log(`[Server] Global cache built: ${globalIconCache.length} icons.`);
    } catch(e) {
        console.error(`[Server] Failed to build global cache`, e);
    }
}
buildGlobalIconCache();

app.get('/api/collections', async (req, res) => {
    try {
        console.log(`[Server] Scanning collections in ${COLLECTIONS_ROOT}...`);
        const dirs = fs.readdirSync(COLLECTIONS_ROOT);
        const result = [];
        for (const dir of dirs) {
            if (dir.startsWith('.') || dir === 'node_modules') continue;
            const full = path.join(COLLECTIONS_ROOT, dir);
            if (fs.statSync(full).isDirectory()) {
                let count = 0;
                const walk = (d) => {
                    const items = fs.readdirSync(d);
                    for (const item of items) {
                        const sub = path.join(d, item);
                        const stats = fs.statSync(sub);
                        if (stats.isDirectory()) {
                            // Skip system/version folders
                            if (item.startsWith('.') || item === 'node_modules' || item.includes('1.') || item.includes('2.')) continue;
                            walk(sub);
                        } else if (item.toLowerCase().endsWith('.svg')) {
                            count++;
                        }
                    }
                };
                try { walk(full); } catch(e) {}
                result.push({ name: dir, count: count });
            }
        }
        console.log(`[Server] Found ${result.length} collections.`);
        res.json(result);
    } catch (e) { 
        console.error(`[Server] Error scanning collections:`, e);
        res.status(500).json({ error: e.message }); 
    }
});

app.get('/api/icons/search', (req, res) => {
    const query = (req.query.q || '').toLowerCase();
    if (!query) return res.json([]);
    const results = globalIconCache.filter(icon => icon.name.toLowerCase().includes(query)).slice(0, 500);
    res.json(results);
});

app.get('/api/icons/:collection', (req, res) => {
    const { collection } = req.params;
    const dir = path.join(COLLECTIONS_ROOT, collection);
    // Some collections store their SVGs in a subdirectory, not the root.
    const COLLECTION_SUBPATHS = {
        'tabler-icons': 'icons/outline'
    };

    const subpath = COLLECTION_SUBPATHS[collection] || '';
    const walkRoot = subpath ? path.join(dir, subpath) : dir;
    const walkBase = subpath || '';

    try {
        const walk = (currentDir, relBase = '') => {
            const items = fs.readdirSync(currentDir);
            for (const item of items) {
                const full = path.join(currentDir, item);
                const rel = path.join(relBase, item);
                const stats = fs.statSync(full);
                
                if (stats.isDirectory()) {
                    // Ignore metadata, source, and version-specific folders
                    const blacklisted = ['node_modules', '.git', 'src', 'eps', 'pdf', 'png', '1.', '2.', '3.'];
                    if (blacklisted.some(b => item.includes(b))) continue;
                    
                    walk(full, rel);
                } else if (item.toLowerCase().endsWith('.svg')) {
                    const relPathFromRoot = subpath 
                        ? `${subpath}/${rel}`.replace(/\\/g, '/')
                        : rel.replace(/\\/g, '/');
                    files.push({
                        name: item.replace('.svg', ''),
                        relPath: rel,
                        url: `/icons/${collection}/${relPathFromRoot}`
                    });
                }
            }
        };
        const files = [];
        walk(walkRoot, '');
        res.json(files);
    } catch (e) { res.status(500).json({ error: e.message }); }
});

app.get('/api/v2/projects', (req, res) => {
    try {
        const files = fs.readdirSync(V2_DATA_DIR);
        const projects = files
            .filter(f => f.endsWith('_tags.json'))
            .map(f => f.replace('_tags.json', ''));
        res.json(projects);
    } catch (e) { res.json(['pool']); }
});

app.post('/api/v2/projects', (req, res) => {
    const { name } = req.body;
    if (!name || !name.trim() || name.trim() === 'pool') {
        return res.status(400).json({ error: 'Invalid project name' });
    }
    const projName = name.trim();
    const filePath = path.join(V2_DATA_DIR, `${projName}_tags.json`);
    try {
        if (!fs.existsSync(filePath)) {
            fs.writeFileSync(filePath, JSON.stringify({}, null, 2));
        }
        // Prime the in-memory cache so tags save immediately without restart
        if (!tagsCache[projName]) tagsCache[projName] = {};
        console.log(`[Server] Created project: ${projName}`);
        res.json({ success: true, name: projName });
    } catch (e) {
        console.error(`[Server] Failed to create project ${projName}:`, e);
        res.status(500).json({ error: e.message });
    }
});

// Per-project TAG PALETTE (opt-in). When <proj>_palette.json exists, the viewer
// switches from binary include/exclude ('?'/'X') to multi-tag "cast" tagging using
// the palette's keys. Absent for every existing project, so their behaviour is
// unchanged. Shape: { "title": str, "tags": [{key,tag,label,color}] }.
app.get('/api/v2/palette', (req, res) => {
    const proj = (req.query.project || '').replace(/[^a-z0-9_-]/gi, '');
    const filePath = path.join(V2_DATA_DIR, `${proj}_palette.json`);
    if (!proj || !fs.existsSync(filePath)) return res.json({ tags: [] });
    try {
        res.json(JSON.parse(fs.readFileSync(filePath, 'utf8')));
    } catch (e) {
        res.json({ tags: [] });
    }
});

// Which icons could actually end up in a given book, written by that title's
// pipeline (export_eligibility.py). The viewer lists FOLDERS; a book is built
// from a filtered corpus, so without this the author spends clicks judging
// icons — monochrome art, skin-tone variants, restyles — that were never
// candidates. Read fresh each time: the pipeline rewrites it between runs.
app.get('/api/v2/eligible', (req, res) => {
    const proj = (req.query.project || '').replace(/[^a-z0-9_-]/gi, '');
    const filePath = path.join(V2_DATA_DIR, `${proj}_eligible.json`);
    if (!proj || !fs.existsSync(filePath)) {
        return res.json({ target: 0, pages: 0, eligible: null, counts: {} });
    }
    try {
        res.json(JSON.parse(fs.readFileSync(filePath, 'utf8')));
    } catch (e) {
        res.status(500).json({ error: e.message });
    }
});

// The whole book in one grid, across every collection.
//
// Curating folder-by-folder cannot show you that the SAME emoji is in the book
// seven times over in seven house styles — noto, twemoji, blobmoji, openmoji,
// emojione, fxemoji, fluent — because each lives in a different folder. So the
// list is sorted by CONCEPT (the emoji's Unicode codepoints, recovered from the
// slug) and only then by collection, which puts every rendering of a thing
// side by side and makes near-duplicates obvious at a glance.
function conceptOf(slug) {
    let s = slug.toLowerCase()
        .replace(/^emoji_u/, '')
        .replace(/-(blob|tw|ej|fx|color|flat)$/, '')
        .replace(/_flat-flat$/, '')
        .replace(/_(color|flat|high_contrast)(_(default|light|medium|dark|medium_light|medium_dark))?$/, '');
    const cps = s.split(/[-_ ]/).filter(p => /^u?[0-9a-f]{4,5}$/.test(p))
                 .map(p => p.replace(/^u/, ''));
    return cps.length ? cps.join('+') : 'name:' + s;
}

app.get('/api/v2/book-icons', (req, res) => {
    const proj = (req.query.project || '').replace(/[^a-z0-9_-]/gi, '');
    const eligPath = path.join(V2_DATA_DIR, `${proj}_eligible.json`);
    if (!proj || !fs.existsSync(eligPath)) return res.json([]);
    let paths;
    try { paths = JSON.parse(fs.readFileSync(eligPath, 'utf8')).eligiblePaths || {}; }
    catch (e) { return res.status(500).json({ error: e.message }); }

    // Matched on FILE PATH, not collection/name: emojione ships identical
    // filenames under assets/svg and assets/svg_bw, so a name match would pull
    // the black-and-white twin of every colour icon into the book view.
    const tags = getProjectTagsSync(proj);
    const out = [];
    for (const ic of globalIconCache) {
        const rel = ic.url.startsWith('/icons/') ? ic.url.slice(7) : null;
        if (!rel || !paths[rel]) continue;
        const key = `${ic.collection}/${ic.name}`;
        if (tags[key] === 'X' || tags[ic.name] === 'X') continue;   // excluded since
        out.push({ ...ic, concept: conceptOf(ic.name) });
    }
    out.sort((a, b) => a.concept.localeCompare(b.concept)
                    || a.collection.localeCompare(b.collection)
                    || a.name.localeCompare(b.name));
    res.json(out);
});

app.get('/api/v2/tags', (req, res) => {
    const tags = getProjectTagsSync(req.query.project);
    res.json(tags);
});

app.post('/api/v2/tags', (req, res) => {
    const { project, slug, tag } = req.body;
    const projName = project || 'pool';
    const tags = getProjectTagsSync(projName);
    if (tag === '?') delete tags[slug];
    else tags[slug] = tag;
    debounceSave(projName);
    res.json({ success: true });
});

app.post('/api/v2/tags/bulk', (req, res) => {
    const { project, slugs, tag } = req.body;
    const projName = project || 'pool';
    const tags = getProjectTagsSync(projName);
    slugs.forEach(s => {
        if (tag === '?') delete tags[s];
        else tags[s] = tag;
    });
    debounceSave(projName);
    res.json({ success: true, count: slugs.length });
});

app.delete('/api/v2/tags', (req, res) => {
    const projName = (req.query.project || 'pool').trim();
    if (projName === 'pool') return res.status(400).json({ error: 'Cannot clear pool tags' });
    tagsCache[projName] = {};
    const filePath = path.join(V2_DATA_DIR, `${projName}_tags.json`);
    try {
        fs.writeFileSync(filePath, JSON.stringify({}, null, 2));
        console.log(`[Server] Cleared all tags for project: ${projName}`);
        res.json({ success: true });
    } catch(e) {
        res.status(500).json({ error: e.message });
    }
});



app.post('/api/icons/explore', (req, res) => {
    const { collection, relPath } = req.body;
    if (!collection || !relPath) return res.status(400).json({ error: 'Missing params' });

    // Must match the same subpath logic used when scanning icons
    const COLLECTION_SUBPATHS = { 'tabler-icons': 'icons/outline' };
    const subpath = COLLECTION_SUBPATHS[collection] || '';
    
    // relPath is relative to walkRoot (which already includes the subpath)
    // So: full path = COLLECTIONS_ROOT / collection / subpath / relPath
    const fullPath = subpath
        ? path.join(COLLECTIONS_ROOT, collection, subpath, relPath)
        : path.join(COLLECTIONS_ROOT, collection, relPath);

    // Normalize to Windows backslashes for explorer.exe
    const winPath = path.normalize(fullPath);

    console.log(`[Server] Opening Explorer: ${winPath}`);
    
    if (!winPath.startsWith(path.normalize(COLLECTIONS_ROOT))) return res.status(400).json({ error: 'Bad path' });
    execFile('explorer.exe', [`/select,${winPath}`], () => {
        // explorer.exe exits with code 1 even on success — always return ok
        res.json({ success: true, path: winPath });
    });
});

app.listen(PORT, '127.0.0.1', () => {
    console.log(`[Server] API running on http://localhost:${PORT}`);
});
