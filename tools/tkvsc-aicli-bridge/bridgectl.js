#!/usr/bin/env node
/**
 * bridgectl: headless lifecycle for the TKVSC Devin Bridge.
 *
 * Starts VS Code with the bridge as a development extension and the mods
 * workspace, waits for bridge-session.json and verifies the RPC endpoint
 * with tkvsc.status. No UI interaction is required: the agent only needs
 * the `code` CLI on PATH, VS Code with TKVSC installed, and a workspace
 * that has the game dump configured.
 *
 * Usage (from anywhere):
 *   node tools/tkvsc-aicli-bridge/bridgectl.js start [--workspace <path>] [--timeout <sec>]
 *   node tools/tkvsc-aicli-bridge/bridgectl.js status
 *   node tools/tkvsc-aicli-bridge/bridgectl.js wait [--timeout <sec>]
 *
 * Output is JSON on stdout. Exit codes: 0 ok, 1 error, 2 timeout.
 */
'use strict';

const { spawn, spawnSync } = require('child_process');
const fs = require('fs');
const path = require('path');

const BRIDGE_DIR = __dirname;
const SESSION_FILE = path.join(BRIDGE_DIR, 'bridge-session.json');
const DEFAULT_TIMEOUT_MS = 120000;

function out(obj, code) {
    process.stdout.write(JSON.stringify(obj, null, 2) + '\n');
    process.exit(code);
}

function parseArgs(argv) {
    const args = { _: [] };
    for (let i = 0; i < argv.length; i++) {
        const a = argv[i];
        if (a === '--workspace') args.workspace = argv[++i];
        else if (a === '--timeout') args.timeout = parseInt(argv[++i], 10) * 1000;
        else if (a === '--window-policy') args.windowPolicy = argv[++i];
        else args._.push(a);
    }
    return args;
}

function readSession() {
    try {
        return JSON.parse(fs.readFileSync(SESSION_FILE, 'utf8'));
    } catch {
        return null;
    }
}

async function rpcStatus(session) {
    const res = await fetch(session.url, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            Authorization: 'Bearer ' + session.token,
        },
        body: JSON.stringify({ id: 1, method: 'tkvsc.status', params: {} }),
    });
    const json = await res.json();
    if (json.error) throw new Error('rpc error: ' + JSON.stringify(json.error));
    return json.result;
}

async function status() {
    const session = readSession();
    if (!session) return { ok: false, reason: 'no bridge-session.json (bridge not running)' };
    try {
        const result = await rpcStatus(session);
        return { ok: true, session, status: result };
    } catch (err) {
        return { ok: false, reason: 'session file exists but RPC failed: ' + err.message, session };
    }
}

function findCodeCli() {
    // `code` may be on PATH; on Windows it is often a .cmd shim.
    const probe = spawnSync('code', ['--version'], { encoding: 'utf8', shell: true });
    if (probe.status === 0) return 'code';
    const local = path.join(process.env.LOCALAPPDATA || '', 'Programs', 'Microsoft VS Code', 'bin', 'code.cmd');
    if (fs.existsSync(local)) return local;
    return null;
}

async function start(args) {
    const timeout = args.timeout || DEFAULT_TIMEOUT_MS;
    const workspace = args.workspace
        ? path.resolve(args.workspace)
        : path.resolve(BRIDGE_DIR, '..', '..');

    if (!fs.existsSync(workspace)) {
        return out({ ok: false, reason: 'workspace not found: ' + workspace }, 1);
    }

    const code = findCodeCli();
    if (!code) {
        return out({ ok: false, reason: 'VS Code CLI (`code`) not found on PATH' }, 1);
    }

    // Remove a stale session file so we wait for a fresh bridge instance.
    try { fs.unlinkSync(SESSION_FILE); } catch {}

    // Resolve to an absolute .cmd path: a bare "code.cmd" inside quotes is
    // not reliably found by cmd.exe via PATH.
    let codePath = code;
    if (!codePath.match(/\.(cmd|bat)$/i)) {
        const where = spawnSync('where.exe', ['code.cmd'], { encoding: 'utf8' });
        const first = (where.stdout || '').split(/\r?\n/).map(s => s.trim()).find(Boolean);
        codePath = first || codePath + '.cmd';
    }
    // Build a single command string with explicit quoting: spawn() with
    // shell:true concatenates args unquoted, which breaks on repo paths
    // containing spaces.
    const command = `"${codePath}" --new-window --disable-workspace-trust "--extensionDevelopmentPath=${BRIDGE_DIR}" "${workspace}"`;
    const child = spawn(command, { detached: true, stdio: 'ignore', shell: true });
    child.unref();

    const deadline = Date.now() + timeout;
    while (Date.now() < deadline) {
        await new Promise(r => setTimeout(r, 2000));
        const s = await status();
        if (s.ok) {
            const windowPolicy = applyWindowPolicy(workspace, args.windowPolicy);
            return out({ ok: true, started: true, workspace, session: s.session, status: s.status, windowPolicy }, 0);
        }
    }
    return out({ ok: false, reason: 'timeout waiting for bridge', timeoutMs: timeout }, 2);
}

// Best-effort window policy for the VS Code window that hosts the bridge.
// Default: show without stealing focus. The workspace folder name is used
// as the title match; override with --window-policy '<json>' or 'off' to
// disable. Never blocks startup: failures are reported, not fatal.
function applyWindowPolicy(workspace, policyArg) {
    if (policyArg === 'off') return { skipped: true, reason: 'disabled by --window-policy off' };
    const policy = policyArg || '{"state":"noactivate"}';
    const title = path.basename(workspace);
    const script = path.join(BRIDGE_DIR, 'window_policy.py');
    const repoPython = path.join(BRIDGE_DIR, '..', '..', '.venv', 'Scripts', 'python.exe');
    const py = process.env.TOTK_PYTHON || (fs.existsSync(repoPython) ? repoPython : 'python');
    const res = spawnSync(py, [script, '--title-contains', title, '--policy', policy, '--wait', '10'],
        { encoding: 'utf8', timeout: 30000 });
    if (res.error) return { error: res.error.message };
    try {
        const report = JSON.parse(res.stdout);
        return { applied: report.matched > 0, report };
    } catch {
        return { error: 'unparseable window_policy output', stdout: (res.stdout || '').slice(0, 300) };
    }
}

async function waitFor(args) {
    const timeout = args.timeout ? args.timeout * 1000 : DEFAULT_TIMEOUT_MS;
    const deadline = Date.now() + timeout;
    while (Date.now() < deadline) {
        const s = await status();
        if (s.ok) return out({ ok: true, session: s.session, status: s.status }, 0);
        await new Promise(r => setTimeout(r, 2000));
    }
    return out({ ok: false, reason: 'timeout waiting for bridge' }, 2);
}

(async () => {
    const args = parseArgs(process.argv.slice(2));
    const cmd = args._[0] || 'status';
    try {
        if (cmd === 'start') await start(args);
        else if (cmd === 'status') {
            const s = await status();
            out(s, s.ok ? 0 : 1);
        } else if (cmd === 'wait') await waitFor(args);
        else out({ ok: false, reason: 'unknown command: ' + cmd }, 1);
    } catch (err) {
        out({ ok: false, reason: String(err && err.message || err) }, 1);
    }
})();
