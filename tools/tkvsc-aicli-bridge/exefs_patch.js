// exefs_patch.js — safe writes for loose exefs files (pchtxt/cheats/etc.)
// Mirrors the bridge backup policy: first-write snapshot to <project>_backup/,
// never overwritten unless `refresh` is called.
//
// Usage:
//   node tools/tkvsc-aicli-bridge/exefs_patch.js write   <file> <contentFile>   backup-then-write
//   node tools/tkvsc-aicli-bridge/exefs_patch.js writeStr <file> "<content>"    same, inline string
//   node tools/tkvsc-aicli-bridge/exefs_patch.js backup  <file>                 snapshot only
//   node tools/tkvsc-aicli-bridge/exefs_patch.js refresh <file>                 re-snapshot current state
//   node tools/tkvsc-aicli-bridge/exefs_patch.js restore <file>                 restore snapshot -> file
//   node tools/tkvsc-aicli-bridge/exefs_patch.js status  <file>                 show backup state
const fs = require('fs');
const path = require('path');

function backupDirOf(file) {
    // <project>_backup/ mirroring the file's relative path under project root
    const dir = path.dirname(file);
    // project root = nearest ancestor containing config.yaml, else file's dir
    let root = dir;
    for (let d = dir; d !== path.dirname(d); d = path.dirname(d)) {
        if (fs.existsSync(path.join(d, 'config.yaml'))) { root = d; break; }
    }
    const rel = path.relative(root, dir);
    return { root, bdir: path.join(path.dirname(root), path.basename(root) + '_backup', rel), rel };
}
function backupPath(file) {
    const { bdir } = backupDirOf(file);
    return path.join(bdir, path.basename(file));
}
function snap(file, force) {
    const bp = backupPath(file);
    if (fs.existsSync(bp) && !force) return { backup: 'exists', path: bp };
    fs.mkdirSync(path.dirname(bp), { recursive: true });
    fs.copyFileSync(file, bp);
    return { backup: force ? 'refreshed' : 'created', path: bp };
}
function validatePchtxt(content) {
    // basic sanity: hex pairs per line inside @enabled blocks
    const lines = content.split(/\r?\n/);
    let inBlock = false, errors = [];
    for (const l of lines) {
        const t = l.trim();
        if (t.startsWith('@enabled')) { inBlock = true; continue; }
        if (t.startsWith('@stop')) { inBlock = false; continue; }
        if (!inBlock || !t || t.startsWith('//')) continue;
        const m = t.match(/^([0-9A-Fa-f]{8})\s+([0-9A-Fa-f]+)/);
        if (!m) errors.push('bad line: ' + t);
        else if (m[2].length % 8 !== 0) errors.push('non-word value: ' + t);
    }
    return errors;
}
const [,, cmd, file, arg] = process.argv;
try {
    switch (cmd) {
        case 'write': case 'writeStr': {
            const content = cmd === 'write' ? fs.readFileSync(arg, 'utf8') : arg;
            if (file.endsWith('.pchtxt')) {
                const errs = validatePchtxt(content);
                if (errs.length) { console.log(JSON.stringify({ error: 'pchtxt validation', errs })); process.exit(1); }
            }
            const r = fs.existsSync(file) ? snap(file, false) : { backup: 'none-new-file' };
            fs.writeFileSync(file, content);
            // verify
            const back = fs.readFileSync(file, 'utf8');
            console.log(JSON.stringify({ ok: back === content, ...r }));
            break;
        }
        case 'backup': console.log(JSON.stringify(snap(file, false))); break;
        case 'refresh': console.log(JSON.stringify(snap(file, true))); break;
        case 'restore': {
            const bp = backupPath(file);
            if (!fs.existsSync(bp)) { console.log('{"error":"no backup"}'); process.exit(1); }
            fs.copyFileSync(bp, file);
            console.log(JSON.stringify({ ok: true, restored: bp }));
            break;
        }
        case 'status': {
            const bp = backupPath(file);
            console.log(JSON.stringify({
                file, exists: fs.existsSync(file),
                backup: fs.existsSync(bp) ? bp : null,
                same: fs.existsSync(bp) && fs.readFileSync(bp).equals(fs.readFileSync(file))
            }));
            break;
        }
        default: console.log('unknown cmd'); process.exit(1);
    }
} catch (e) { console.log(JSON.stringify({ error: String(e) })); process.exit(1); }
