#!/usr/bin/env node
// MCP stdio <-> TKVSC Devin Bridge proxy.
//
// Devin CLI runs this script as an MCP server (stdio transport, newline-
// delimited JSON-RPC). It forwards tools/call requests to the bridge HTTP
// server hosted inside the VS Code extension (see bridge-session.json).
// VS Code + TKVSC must be running for tool calls to succeed.

const fs = require('fs');
const path = require('path');
const http = require('http');

const SESSION_FILE = path.join(__dirname, 'bridge-session.json');
const PROTOCOL_VERSION = '2024-11-05';

function readSession() {
    const raw = fs.readFileSync(SESSION_FILE, 'utf8');
    const s = JSON.parse(raw);
    if (!s.url || !s.token) throw new Error('Malformed bridge-session.json');
    return s;
}

function postRpc(session, method, params) {
    return new Promise((resolve, reject) => {
        const body = JSON.stringify({ id: 1, method, params });
        const req = http.request(
            session.url,
            {
                method: 'POST',
                headers: {
                    'content-type': 'application/json',
                    authorization: `Bearer ${session.token}`,
                    'content-length': Buffer.byteLength(body),
                },
                timeout: 120000,
            },
            (res) => {
                const chunks = [];
                res.on('data', (c) => chunks.push(c));
                res.on('end', () => {
                    try {
                        const msg = JSON.parse(Buffer.concat(chunks).toString('utf8'));
                        if (msg.error) reject(new Error(msg.error.message));
                        else resolve(msg.result);
                    } catch (e) {
                        reject(new Error(`Bad bridge response: ${e.message}`));
                    }
                });
            }
        );
        req.on('timeout', () => req.destroy(new Error('Bridge request timed out')));
        req.on('error', reject);
        req.end(body);
    });
}

async function bridgeCall(method, params) {
    const session = readSession();
    return postRpc(session, method, params);
}

const STRING_PATH = {
    type: 'string',
    description:
        'Absolute file path. For files inside archives, the archive ' +
        '(…/Pack/Bootup.pack/…) and nested archives appear as path segments, ' +
        'e.g. C:/romfs/Pack/Bootup.pack/GameData/gamedata.ssarc/byml/foo.byml',
};

const SCHEME = {
    type: 'string',
    enum: ['sarc', 'totk-disk', 'totk-dump'],
    description:
        'TKVSC filesystem scheme. "sarc" (default) = writable archive/project ' +
        'files, "totk-disk" = loose project files, "totk-dump" = read-only game dump.',
};

const KEY_PATH = {
    description:
        'Path into the structured document. Dot/slash separated, numeric ' +
        'segments or [n] index sequences, e.g. "Root.Params.AttackPower" ' +
        'or "Actors[0].Name". May also be given as an array.',
    anyOf: [{ type: 'string' }, { type: 'array', items: {} }],
};

const TOOLS = [
    {
        name: 'tkvsc_status',
        description:
            'Connection status: TKVSC API version, active game profile, project roots.',
        inputSchema: { type: 'object', properties: {} },
    },
    {
        name: 'tkvsc_list_projects',
        description: 'List all TKVSC project root directories.',
        inputSchema: { type: 'object', properties: {} },
    },
    {
        name: 'tkvsc_import_projects',
        description:
            'Register mod project folders as TKVSC project roots. Scans the ' +
            'repo projects/ tree for payload dirs (containing romfs/, exefs/ ' +
            'or a .tkproj) and imports them through TKVSC\'s own pipeline. ' +
            'Idempotent: already-registered roots are skipped. Does not ' +
            'modify any files.',
        inputSchema: { type: 'object', properties: {} },
    },
    {
        name: 'tkvsc_remove_project',
        description:
            'Remove a directory from TKVSC\'s project registry (the "Your ' +
            'Projects" list). Does NOT delete any files on disk. Path must ' +
            'be a currently registered project root.',
        inputSchema: {
            type: 'object',
            properties: {
                path: { type: 'string', description: 'Absolute project root path to unregister.' },
            },
            required: ['path'],
        },
    },
    {
        name: 'tkvsc_list',
        description:
            'List a directory. Works on real directories, archive files (.pack/.sarc/' +
            '.genvb/.blarc/.bfarc/.bkres/.bntx, incl. .zs) and virtual directories ' +
            'inside them, via TKVSC\'s archive listing pipeline.',
        inputSchema: {
            type: 'object',
            properties: { path: STRING_PATH, scheme: SCHEME },
            required: ['path'],
        },
    },
    {
        name: 'tkvsc_stat',
        description: 'Stat a file or directory (type, size, timestamps).',
        inputSchema: {
            type: 'object',
            properties: { path: STRING_PATH, scheme: SCHEME },
            required: ['path'],
        },
    },
    {
        name: 'tkvsc_format_info',
        description:
            'Return the file name and extension used by TKVSC format detection ' +
            '(byml/msbt/xlnk/aamp/bfres are editable structured formats).',
        inputSchema: {
            type: 'object',
            properties: { path: STRING_PATH },
            required: ['path'],
        },
    },
    {
        name: 'tkvsc_read',
        description:
            'Read a file through TKVSC\'s structured pipeline. For editable formats ' +
            '(byml, aamp, msbt, xlnk, bfres, …) the host decodes binary to text ' +
            '(YAML/structured). For unhandled binary types the text starts with ' +
            '"<Binary Data:" — use tkvsc_read_raw instead.',
        inputSchema: {
            type: 'object',
            properties: {
                path: STRING_PATH,
                scheme: SCHEME,
                maxBytes: { type: 'number', description: 'Truncate returned text.' },
            },
            required: ['path'],
        },
    },
    {
        name: 'tkvsc_read_raw',
        description:
            'Read raw bytes (base64) via api.readRawBytes / host export-temp. ' +
            'Use only for formats TKVSC cannot decode to text.',
        inputSchema: {
            type: 'object',
            properties: { path: STRING_PATH, scheme: SCHEME },
            required: ['path'],
        },
    },
    {
        name: 'tkvsc_write',
        description:
            'Write text content through TKVSC\'s structured pipeline: the host ' +
            're-encodes the text to binary and repacks the archive entry ' +
            '(host `write`/`write-disk`, with canonical sync). Automatically ' +
            'backs up the file to <project>_backup/ before writing.',
        inputSchema: {
            type: 'object',
            properties: {
                path: STRING_PATH,
                content: { type: 'string', description: 'Full new text content.' },
                scheme: SCHEME,
            },
            required: ['path', 'content'],
        },
    },
    {
        name: 'tkvsc_write_raw',
        description:
            'Write raw bytes (base64) via api.writeRawBytes / host write-raw. ' +
            'Automatically backs up the file to <project>_backup/ first. ',
        inputSchema: {
            type: 'object',
            properties: {
                path: STRING_PATH,
                base64: { type: 'string' },
                scheme: SCHEME,
            },
            required: ['path', 'base64'],
        },
    },
    {
        name: 'tkvsc_get',
        description:
            'Semantic read: decode the file to YAML via TKVSC, then return the ' +
            'value at keyPath. Omit keyPath to get the whole document.',
        inputSchema: {
            type: 'object',
            properties: { path: STRING_PATH, keyPath: KEY_PATH, scheme: SCHEME },
            required: ['path'],
        },
    },
    {
        name: 'tkvsc_set',
        description:
            'Semantic write: decode the file to YAML, set value at keyPath, ' +
            'then save through TKVSC\'s encode+repack pipeline. Automatically ' +
            'backs up the file to <project>_backup/ before writing.',
        inputSchema: {
            type: 'object',
            properties: {
                path: STRING_PATH,
                keyPath: KEY_PATH,
                value: { description: 'New value (JSON; converted to YAML).' },
                scheme: SCHEME,
            },
            required: ['path', 'keyPath', 'value'],
        },
    },
    {
        name: 'tkvsc_delete',
        description:
            'Delete a file/archive entry (no keyPath) via TKVSC, or remove a ' +
            'node inside a structured document (with keyPath). Automatically ' +
            'backs up the file to <project>_backup/ first.',
        inputSchema: {
            type: 'object',
            properties: { path: STRING_PATH, keyPath: KEY_PATH, scheme: SCHEME },
            required: ['path'],
        },
    },
    {
        name: 'tkvsc_refresh_backup',
        description:
            'Overwrite the backup snapshot for a file with its CURRENT on-disk ' +
            'state. Use to mark a "known good" version as the new restore point. ' +
            'For files inside archives, snapshots the whole archive.',
        inputSchema: {
            type: 'object',
            properties: { path: STRING_PATH },
            required: ['path'],
        },
    },
    {
        name: 'tkvsc_backup_info',
        description:
            'Report whether a path is inside a TKVSC project, which on-disk file ' +
            'backs it (the archive for virtual paths), and whether a backup ' +
            'snapshot already exists in <project>_backup/.',
        inputSchema: {
            type: 'object',
            properties: { path: STRING_PATH },
            required: ['path'],
        },
    },
    {
        name: 'tkvsc_rename',
        description:
            'Rename a file or archive entry through TKVSC\'s pipeline. ' +
            'Automatically backs up the file to <project>_backup/ first.',
        inputSchema: {
            type: 'object',
            properties: {
                path: STRING_PATH,
                newName: { type: 'string', description: 'New base name (not a path).' },
                scheme: SCHEME,
            },
            required: ['path', 'newName'],
        },
    },
];

function resultText(value) {
    return {
        content: [{ type: 'text', text: typeof value === 'string' ? value : JSON.stringify(value, null, 2) }],
    };
}

function resultError(e) {
    return {
        isError: true,
        content: [{ type: 'text', text: `Error: ${e.message}` }],
    };
}

async function handleRequest(msg) {
    const { id, method, params } = msg;
    switch (method) {
        case 'initialize':
            return {
                id,
                result: {
                    protocolVersion: params?.protocolVersion ?? PROTOCOL_VERSION,
                    capabilities: { tools: {} },
                    serverInfo: { name: 'tkvsc-devin-bridge', version: '0.1.0' },
                },
            };
        case 'ping':
            return { id, result: {} };
        case 'tools/list':
            return { id, result: { tools: TOOLS } };
        case 'tools/call': {
            const { name, arguments: args } = params ?? {};
            const tool = TOOLS.find((t) => t.name === name);
            if (!tool) {
                return { id, result: resultError(new Error(`Unknown tool: ${name}`)) };
            }
            // tkvsc_list_projects -> tkvsc.listProjects (camelCase after prefix)
            const rpcMethod =
                'tkvsc.' +
                name
                    .slice('tkvsc_'.length)
                    .replace(/_([a-z])/g, (_, c) => c.toUpperCase());
            try {
                const out = await bridgeCall(rpcMethod, args ?? {});
                return { id, result: resultText(out) };
            } catch (e) {
                if (e.code === 'ENOENT' || /ENOENT.*bridge-session/.test(e.message)) {
                    return {
                        id,
                        result: resultError(
                            new Error(
                                'TKVSC bridge is not running. Open VS Code with the ' +
                                'tkvsc-devin-bridge extension active and TKVSC installed.'
                            )
                        ),
                    };
                }
                return { id, result: resultError(e) };
            }
        }
        default:
            return {
                id,
                error: { code: -32601, message: `Method not found: ${method}` },
            };
    }
}

function send(msg) {
    process.stdout.write(JSON.stringify({ ...msg, jsonrpc: '2.0' }) + '\n');
}

let buffer = '';
process.stdin.setEncoding('utf8');
process.stdin.on('data', (chunk) => {
    buffer += chunk;
    let idx;
    while ((idx = buffer.indexOf('\n')) >= 0) {
        const line = buffer.slice(0, idx).trim();
        buffer = buffer.slice(idx + 1);
        if (!line) continue;
        let msg;
        try {
            msg = JSON.parse(line);
        } catch {
            continue;
        }
        if (msg.id === undefined) continue; // notification
        handleRequest(msg)
            .then(send)
            .catch((e) => send({ id: msg.id, error: { code: -32603, message: e.message } }));
    }
});
process.stdin.resume();
