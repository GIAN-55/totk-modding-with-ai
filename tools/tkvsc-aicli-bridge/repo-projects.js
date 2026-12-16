// Repo project adapter for TKVSC.
//
// TKVSC has no API to add a project root by path: the only headless add
// path is the `totk-editor.importTKMMProjects` command, which asks every
// registered project adapter for `importProjects()` and calls addRoot()
// on each returned path. This adapter feeds it the mod payload folders
// under the repository's projects/ tree, so agents can register mod
// projects without UI interaction.
//
// The adapter deliberately reports isProjectRoot() === false: once a
// root is added, the builtin adapter keeps owning project behavior
// (options, mod roots, markers). We only participate in discovery.

const fs = require('fs');
const path = require('path');

const MOD_MARKERS = ['romfs', 'exefs', 'cheats', 'subsdk'];

function hasModMarkers(dir) {
    try {
        return fs.readdirSync(dir, { withFileTypes: true }).some((e) =>
            e.isDirectory() && MOD_MARKERS.includes(e.name)
        ) || fs.readdirSync(dir).some((f) => f.endsWith('.tkproj'));
    } catch {
        return false;
    }
}

// A TKVSC project root is the MOD folder (the one containing romfs/ or a
// .tkproj), not the notes folder around it. projects/<name>/ may either
// be the mod itself or hold exactly one payload dir <name>/<name>/.
function scanProjectDirs(projectsDir) {
    const found = [];
    let entries;
    try {
        entries = fs.readdirSync(projectsDir, { withFileTypes: true });
    } catch {
        return found;
    }
    for (const e of entries) {
        if (!e.isDirectory() || e.name.startsWith('_') || e.name.startsWith('.')) {
            continue;
        }
        const projectDir = path.join(projectsDir, e.name);
        if (hasModMarkers(projectDir)) {
            found.push(projectDir);
            continue;
        }
        // Look one level deeper for payload dirs (projects/<n>/<n>/romfs).
        let subs;
        try {
            subs = fs.readdirSync(projectDir, { withFileTypes: true });
        } catch {
            continue;
        }
        for (const s of subs) {
            if (!s.isDirectory() || s.name.startsWith('_') || s.name.startsWith('.')) {
                continue;
            }
            const candidate = path.join(projectDir, s.name);
            if (hasModMarkers(candidate)) {
                found.push(candidate);
            }
        }
    }
    return [...new Set(found)].sort();
}

function createRepoProjectsAdapter(extensionDir) {
    // extensionDir = <repo>/tools/tkvsc-aicli-bridge -> repo root is ../..
    const projectsDir = path.resolve(extensionDir, '..', '..', 'projects');
    return {
        id: 'totk-modding-ai.repo-projects',
        displayName: 'TOTK-MODDING-AI repo projects',
        contextValues: {},
        isProjectRoot: () => false,
        resolveProjectRootFromTreeItem: () => undefined,
        getImportSourceLabel: () => `repo projects/ (${projectsDir})`,
        async importProjects() {
            if (!fs.existsSync(projectsDir)) return [];
            return scanProjectDirs(projectsDir);
        },
    };
}

module.exports = { createRepoProjectsAdapter, scanProjectDirs };
