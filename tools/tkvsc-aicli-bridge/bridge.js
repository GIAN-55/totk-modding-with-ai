// TKVSC Devin Bridge - local JSON-RPC server exposing TKVSC operations
// to the mcp-stdio.js proxy (and therefore to Devin CLI).
//
// All file access goes through TKVSC's own pipeline:
//   - workspace.fs on sarc:/totk-disk:/totk-dump: URIs -> TKVSC
//     FileSystemProvider -> host `list`/`read`/`write`/`read-disk`/`write-disk`
//     (binary <-> structured text conversion is done by the TKVSC host).
//   - api.readRawBytes / api.writeRawBytes -> host `export-temp`/`write-raw`
//     for raw binary access only when the structured pipeline does not apply.
//   - api.getBridge().runBridgeJsonAsync -> host commands that have no FS
//     equivalent (rename-entry, delete-entry).

const http = require('http');
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const vscode = require('vscode');
const { parseKeyPath } = require('./keypath');

const SESSION_FILE = 'bridge-session.json';
const BINARY_MARKER = '<Binary Data:';
const ERROR_MARKER = 'Error reading file:';
const ARCHIVE_EXT_RE = /\.(pack|sarc|genvb|blarc|bfarc|bkres|bntx)(\.zs)?$/i;

function err(message) {
    const e = new Error(message);
    return e;
}

function toUri(filePath, scheme) {
    if (!filePath || typeof filePath !== 'string') {
        throw err('A "path" string argument is required.');
    }
    let uri = vscode.Uri.file(filePath);
    if (scheme) {
        uri = uri.with({ scheme });
    } else {
        // Default: the sarc provider handles both archive-virtual paths
        // and loose disk files (it detects archive extensions internally).
        uri = uri.with({ scheme: 'sarc' });
    }
    return uri;
}

function decodeText(bytes) {
    return new TextDecoder().decode(bytes);
}

function looksTextual(text) {
    return !text.startsWith(BINARY_MARKER) && !text.startsWith(ERROR_MARKER);
}

class Bridge {
    constructor(api, output, extensionDir) {
        this.api = api;
        this.output = output;
        this.extensionDir = extensionDir;
        this.server = null;
        this.sessionPath = path.join(extensionDir, SESSION_FILE);
        try {
            this.YAML = require('yaml');
        } catch (e) {
            this.YAML = null;
            output.appendLine(
                'WARN: "yaml" module not found. get/set semantic tools ' +
                'will be unavailable until `npm ci` runs in the extension dir.'
            );
        }
    }

    log(msg) {
        this.output.appendLine(`[bridge] ${msg}`);
    }

    async call(method, params = {}) {
        const fn = this.methods[method];
        if (!fn) throw err(`Unknown method: ${method}`);
        return fn.call(this, params);
    }

    getHost() {
        const bridge = this.api.getBridge();
        const host = bridge.getHost();
        if (!host) throw err('TKVSC host is not available.');
        return { host, env: bridge.getBridgeEnv ? bridge.getBridgeEnv() : undefined };
    }

    async runHost(args, stdin) {
        const { host, env } = this.getHost();
        const bridge = this.api.getBridge();
        // runBridgeJsonAsync(host, label?, args, stdin, env)
        return bridge.runBridgeJsonAsync(host, 'devin-bridge', args, stdin, env);
    }

    async readStructured(filePath, scheme) {
        const uri = toUri(filePath, scheme);
        const bytes = await vscode.workspace.fs.readFile(uri);
        const text = decodeText(bytes);
        return { uri, bytes, text, textual: looksTextual(text) };
    }

    // Snapshots the on-disk file that backs `filePath` into
    // `<projectRoot>_backup/` before any write goes through. For
    // archive-virtual paths (…/X.pack.zs/inner/file.bgyml) the snapshot is
    // the whole host archive — that is the unit that gets repacked.
    // Never overwrites an existing snapshot unless `overwrite` is set
    // (explicit restore-point refresh).
    async backupBeforeWrite(filePath, overwrite = false) {
        const norm = filePath.replace(/\\/g, '/');
        const normLower = norm.toLowerCase();
        const roots = this.projectRootPaths();
        const root = roots
            .map((r) => r.replace(/\\/g, '/').replace(/\/+$/, ''))
            .filter((r) => {
                const rl = r.toLowerCase();
                return normLower === rl || normLower.startsWith(rl + '/');
            })
            .sort((a, b) => b.length - a.length)[0];
        if (!root) {
            return { skipped: true, reason: 'path is not inside a TKVSC project root' };
        }
        // The real file on disk: the path itself, or the containing archive.
        const segs = norm.split('/');
        let diskPath = filePath;
        for (let i = 0; i < segs.length - 1; i++) {
            if (ARCHIVE_EXT_RE.test(segs[i])) {
                diskPath = segs.slice(0, i + 1).join('/');
                break;
            }
        }
        if (!fs.existsSync(diskPath)) {
            return { skipped: true, reason: 'nothing on disk to back up (new file)' };
        }
        const rel = path.relative(root, diskPath);
        const backupRoot = root + '_backup';
        const dest = path.join(backupRoot, rel);
        if (fs.existsSync(dest) && !overwrite) {
            return { skipped: false, alreadyExisted: true, backupPath: dest };
        }
        fs.mkdirSync(path.dirname(dest), { recursive: true });
        fs.copyFileSync(diskPath, dest);
        this.log(`Backup: ${diskPath} -> ${dest}`);
        return { skipped: false, alreadyExisted: false, backupPath: dest };
    }

    formatInfo(filePath) {
        const name = filePath.replace(/\\/g, '/').split('/').pop() ?? '';
        const lower = name.toLowerCase();
        // Strip compression suffixes so e.g. ".byml.zs" reports "byml".
        const base = lower.replace(/\.(zs|zstd|zlib|yaz0|szs)$/, '');
        const m = base.match(/\.([a-z0-9]+)$/);
        const ext = m ? m[1] : '';
        const HANDLERS = {
            byml: 'byml', byaml: 'byml', bgyml: 'byml',
            msbt: 'msbt', belnk: 'xlnk', bslnk: 'xlnk', bfres: 'bfres',
        };
        return {
            fileName: name,
            extension: ext,
            compressed: base !== lower,
            handler: HANDLERS[ext] ?? (ext.startsWith('ba') || ext.startsWith('bg') || ext.startsWith('bp') || ext === 'aamp' ? 'aamp?' : undefined),
        };
    }

    async readYamlDoc(filePath, scheme) {
        if (!this.YAML) throw err('YAML module not loaded. Run `npm ci` in the extension dir.');
        const { text, textual } = await this.readStructured(filePath, scheme);
        if (!textual) {
            throw err(
                `File is not exposed as text by TKVSC (binary or unparseable): ${filePath}. ` +
                `Use tkvsc_read_raw for binary access.`
            );
        }
        return this.YAML.parseDocument(text);
    }

    projectRootPaths() {
        return (this.api.getProjectRoots() ?? []).map((u) =>
            typeof u === 'string' ? u : (u?.fsPath ?? String(u))
        );
    }

    // ---------------- methods exposed over JSON-RPC ----------------

    get methods() {
        return {
            // --- introspection ---
            'tkvsc.status': async () => ({
                apiVersion: this.api.apiVersion,
                extensionId: this.api.extensionId,
                activeGame: this.api.getActiveGameProfile()?.id ?? null,
                projectRoots: this.projectRootPaths(),
                yaml: !!this.YAML,
            }),

            'tkvsc.listProjects': async () => this.projectRootPaths(),

            // Register every mod payload folder found under the repo's
            // projects/ tree as a TKVSC project root. TKVSC has no add-by-path
            // API; the importTKMMProjects command is the only headless path
            // and it collects importProjects() from all adapters (ours feeds
            // the repo scan, the builtin feeds TKMM recent.json; addRoot
            // dedupes, so re-running is idempotent).
            'tkvsc.importProjects': async () => {
                await vscode.commands.executeCommand(
                    'totk-editor.importTKMMProjects'
                );
                return this.projectRootPaths();
            },

            // Remove a project ROOT from TKVSC's registry. Does not touch
            // files on disk. Accepts any casing of a registered root path.
            'tkvsc.removeProject': async ({ path: p }) => {
                if (!p) throw err('"path" is required.');
                const wanted = path.resolve(p).replace(/\\/g, '/').replace(/\/+$/, '');
                const wantedLower = wanted.toLowerCase();
                const root = this.projectRootPaths().find(
                    (r) => r.replace(/\\/g, '/').replace(/\/+$/, '').toLowerCase() === wantedLower
                );
                if (!root) {
                    throw err(`Not a TKVSC project root: ${p}`);
                }
                await vscode.commands.executeCommand('totk-editor.removeArchiveRoot', {
                    resourceUri: vscode.Uri.file(root),
                });
                return { removed: root, projectRoots: this.projectRootPaths() };
            },

            'tkvsc.formatInfo': async ({ path: p }) => this.formatInfo(p),

            // --- navigation ---
            'tkvsc.list': async ({ path: p, scheme }) => {
                const uri = toUri(p, scheme);
                const entries = await vscode.workspace.fs.readDirectory(uri);
                return entries.map(([name, type]) => ({
                    name,
                    type:
                        type === vscode.FileType.Directory
                            ? 'directory'
                            : type === vscode.FileType.File
                              ? 'file'
                              : type === vscode.FileType.SymbolicLink
                                ? 'symlink'
                                : 'unknown',
                    path: path.posix.join(p.replace(/\\/g, '/').replace(/\/+$/, ''), name),
                }));
            },

            'tkvsc.stat': async ({ path: p, scheme }) => {
                const s = await vscode.workspace.fs.stat(toUri(p, scheme));
                return {
                    type: s.type,
                    size: s.size,
                    mtime: s.mtime,
                    ctime: s.ctime,
                };
            },

            // --- structured read/write (TKVSC converts binary<->text) ---
            'tkvsc.read': async ({ path: p, scheme, maxBytes }) => {
                const { text, textual } = await this.readStructured(p, scheme);
                const truncated =
                    maxBytes && text.length > maxBytes
                        ? { truncated: true, totalLength: text.length, text: text.slice(0, maxBytes) }
                        : { truncated: false, totalLength: text.length, text };
                return { path: p, textual, ...truncated };
            },

            'tkvsc.readRaw': async ({ path: p, scheme }) => {
                const uri = toUri(p, scheme);
                const bytes = await this.api.readRawBytes(uri);
                return {
                    path: p,
                    bytes: bytes.length,
                    base64: Buffer.from(bytes).toString('base64'),
                };
            },

            'tkvsc.write': async ({ path: p, content, scheme }) => {
                if (typeof content !== 'string') {
                    throw err('"content" (string) is required.');
                }
                const backup = await this.backupBeforeWrite(p);
                const uri = toUri(p, scheme);
                await vscode.workspace.fs.writeFile(uri, new TextEncoder().encode(content));
                return { path: p, written: content.length, backup };
            },

            'tkvsc.writeRaw': async ({ path: p, base64, scheme }) => {
                if (typeof base64 !== 'string') {
                    throw err('"base64" (string) is required.');
                }
                const backup = await this.backupBeforeWrite(p);
                const uri = toUri(p, scheme);
                const bytes = Buffer.from(base64, 'base64');
                await this.api.writeRawBytes(uri, bytes);
                return { path: p, written: bytes.length, backup };
            },

            // --- semantic operations on structured (YAML) documents ---
            'tkvsc.get': async ({ path: p, keyPath, scheme }) => {
                const doc = await this.readYamlDoc(p, scheme);
                const parts = parseKeyPath(keyPath);
                const node = parts.length ? doc.getIn(parts, true) : doc.contents;
                if (node === undefined) {
                    return { path: p, keyPath: parts, found: false };
                }
                return {
                    path: p,
                    keyPath: parts,
                    found: true,
                    value: this.YAML.isNode(node) ? node.toJSON() : node,
                };
            },

            'tkvsc.set': async ({ path: p, keyPath, value, scheme, createPath = true }) => {
                const doc = await this.readYamlDoc(p, scheme);
                const parts = parseKeyPath(keyPath);
                if (!parts.length) throw err('A non-empty "keyPath" is required for tkvsc.set.');
                if (!createPath && doc.getIn(parts, true) === undefined) {
                    throw err(`Path does not exist: ${JSON.stringify(parts)}`);
                }
                const nodeValue = this.YAML.isNode?.(value)
                    ? value
                    : doc.createNode(value);
                doc.setIn(parts, nodeValue);
                const backup = await this.backupBeforeWrite(p);
                const uri = toUri(p, scheme);
                await vscode.workspace.fs.writeFile(
                    uri,
                    new TextEncoder().encode(doc.toString())
                );
                return { path: p, keyPath: parts, written: true, backup };
            },

            'tkvsc.delete': async ({ path: p, keyPath, scheme }) => {
                // keyPath given -> remove node inside a YAML document.
                // no keyPath -> delete the file / archive entry itself.
                if (keyPath === undefined || keyPath === null) {
                    const backup = await this.backupBeforeWrite(p);
                    const uri = toUri(p, scheme);
                    await vscode.workspace.fs.delete(uri, { useTrash: false });
                    return { path: p, deleted: true, backup };
                }
                const doc = await this.readYamlDoc(p, scheme);
                const parts = parseKeyPath(keyPath);
                const removed = doc.deleteIn(parts);
                const backup = await this.backupBeforeWrite(p);
                const uri = toUri(p, scheme);
                await vscode.workspace.fs.writeFile(
                    uri,
                    new TextEncoder().encode(doc.toString())
                );
                return { path: p, keyPath: parts, removed, backup };
            },

            // --- backup management ---
            'tkvsc.refreshBackup': async ({ path: p }) => {
                const r = await this.backupBeforeWrite(p, true);
                return { path: p, ...r };
            },

            'tkvsc.backupInfo': async ({ path: p }) => {
                const norm = p.replace(/\\/g, '/');
                const normLower = norm.toLowerCase();
                const root = this.projectRootPaths()
                    .map((r) => r.replace(/\\/g, '/').replace(/\/+$/, ''))
                    .filter((r) => {
                        const rl = r.toLowerCase();
                        return normLower === rl || normLower.startsWith(rl + '/');
                    })
                    .sort((a, b) => b.length - a.length)[0];
                if (!root) return { path: p, inProject: false };
                const segs = norm.split('/');
                let diskPath = p;
                for (let i = 0; i < segs.length - 1; i++) {
                    if (ARCHIVE_EXT_RE.test(segs[i])) {
                        diskPath = segs.slice(0, i + 1).join('/');
                        break;
                    }
                }
                const rel = path.relative(root, diskPath);
                const dest = path.join(root + '_backup', rel);
                return {
                    path: p,
                    inProject: true,
                    projectRoot: root,
                    backupRoot: root + '_backup',
                    backedUpFile: diskPath,
                    backupPath: dest,
                    backupExists: fs.existsSync(dest),
                };
            },

            // --- archive entry operations (host pipeline) ---
            'tkvsc.rename': async ({ path: p, newName, scheme }) => {
                if (!newName) throw err('"newName" is required.');
                const backup = await this.backupBeforeWrite(p);
                const uri = toUri(p, scheme);
                const parent = path.dirname(uri.fsPath);
                const target = vscode.Uri.file(path.join(parent, newName)).with({
                    scheme: uri.scheme,
                });
                await vscode.workspace.fs.rename(uri, target, { overwrite: false });
                return { from: p, to: target.fsPath };
            },
        };
    }

    // ---------------- HTTP plumbing ----------------

    async start() {
        const token = crypto.randomBytes(24).toString('hex');
        this.token = token;

        this.server = http.createServer(async (req, res) => {
            try {
                if (req.method !== 'POST' || req.url !== '/rpc') {
                    res.writeHead(404).end();
                    return;
                }
                const auth = req.headers['authorization'];
                if (auth !== `Bearer ${token}`) {
                    res.writeHead(401).end(JSON.stringify({ error: 'unauthorized' }));
                    return;
                }
                const body = await new Promise((resolve, reject) => {
                    const chunks = [];
                    req.on('data', (c) => chunks.push(c));
                    req.on('end', () => resolve(Buffer.concat(chunks).toString('utf8')));
                    req.on('error', reject);
                });
                const msg = JSON.parse(body);
                const { id, method, params } = msg;
                try {
                    const result = await this.call(method, params ?? {});
                    res.writeHead(200, { 'content-type': 'application/json' });
                    res.end(JSON.stringify({ id, result }));
                } catch (e) {
                    this.log(`${method} -> ERROR: ${e.message}`);
                    res.writeHead(200, { 'content-type': 'application/json' });
                    res.end(JSON.stringify({ id, error: { message: e.message } }));
                }
            } catch (e) {
                res.writeHead(400).end(JSON.stringify({ error: { message: String(e.message ?? e) } }));
            }
        });

        await new Promise((resolve, reject) => {
            this.server.once('error', reject);
            this.server.listen(0, '127.0.0.1', resolve);
        });

        const port = this.server.address().port;
        const session = {
            pid: process.pid,
            port,
            token,
            url: `http://127.0.0.1:${port}/rpc`,
            startedAt: new Date().toISOString(),
        };
        fs.writeFileSync(this.sessionPath, JSON.stringify(session, null, 2));
        this.log(`Bridge server listening on ${session.url}`);
        this.log(`Session file: ${this.sessionPath}`);
        return session;
    }

    dispose() {
        try {
            if (fs.existsSync(this.sessionPath)) fs.unlinkSync(this.sessionPath);
        } catch {}
        this.server?.close();
    }
}

module.exports = { Bridge };
