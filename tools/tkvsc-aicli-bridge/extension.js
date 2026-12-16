const vscode = require('vscode');
const { Bridge } = require('./bridge');
const { createRepoProjectsAdapter } = require('./repo-projects');

async function activate(context) {
    const output = vscode.window.createOutputChannel('TKVSC Devin Bridge');
    output.show();

    const extension = vscode.extensions.getExtension(
        'BladesawStudios.totk-vscode'
    );

    if (!extension) {
        output.appendLine('ERROR: TKVSC extension not found.');
        return;
    }

    const api = await extension.activate();

    if (!api || api.apiVersion !== 1) {
        output.appendLine('ERROR: TKVSC API v1 unavailable.');
        return;
    }

    const bridge = new Bridge(api, output, context.extensionUri.fsPath);
    context.subscriptions.push({ dispose: () => bridge.dispose() });

    // Feed repo mod projects into TKVSC's project registry so agents can
    // register them headlessly via tkvsc.importProjects (the only add path
    // TKVSC exposes without UI is the importTKMMProjects command, which
    // collects importProjects() from every registered adapter).
    if (typeof api.registerProjectAdapter === 'function') {
        try {
            api.registerProjectAdapter(
                createRepoProjectsAdapter(context.extensionUri.fsPath)
            );
            output.appendLine('Repo projects adapter registered.');
        } catch (e) {
            output.appendLine(`WARN: could not register repo projects adapter: ${e.message}`);
        }
    } else {
        output.appendLine('WARN: TKVSC api.registerProjectAdapter unavailable.');
    }

    api.onDidReady(async () => {
        output.appendLine('TKVSC API v1 connected.');
        output.appendLine(`Active game: ${api.getActiveGameProfile().id}`);

        const projects = api.getProjectRoots();

        output.appendLine(`Projects found: ${projects.length}`);

        for (const project of projects) {
            output.appendLine(`PROJECT: ${project}`);
        }

        try {
            const session = await bridge.start();
            output.appendLine(`MCP bridge ready: ${session.url}`);
        } catch (e) {
            output.appendLine(`ERROR starting bridge server: ${e.message}`);
        }
    });

    context.subscriptions.push(
        vscode.commands.registerCommand(
            'tkvscDevinBridge.inspect',
            () => {
                output.appendLine('--- API INSPECTION ---');
                output.appendLine(`API version: ${api.apiVersion}`);
                output.appendLine(
                    `Projects: ${JSON.stringify(api.getProjectRoots(), null, 2)}`
                );
            }
        )
    );

    context.subscriptions.push(
        vscode.commands.registerCommand(
            'tkvscDevinBridge.readSelectedFile',
            async (item) => {
                try {
                    const uri = item?.resourceUri;

                    if (!uri) {
                        output.appendLine('ERROR: No file URI received.');
                        return;
                    }

                    output.appendLine('--- FILE READ TEST ---');
                    output.appendLine(`URI: ${uri.toString()}`);
                    output.appendLine(`Scheme: ${uri.scheme}`);
                    output.appendLine(`Path: ${uri.fsPath}`);

                    const bytes = await api.readRawBytes(uri);

                    output.appendLine(`SUCCESS: ${bytes.length} bytes read.`);
                    output.appendLine(
                        `First 32 bytes: ${Buffer.from(bytes.slice(0, 32)).toString('hex')}`
                    );
                } catch (error) {
                    output.appendLine(`READ ERROR: ${error.message}`);
                }
            }
        )
    );

    // Runs each bridge operation against the live TKVSC API and reports.
    context.subscriptions.push(
        vscode.commands.registerCommand(
            'tkvscDevinBridge.selfTest',
            async () => {
                const run = async (name, fn) => {
                    try {
                        const r = await fn();
                        output.appendLine(`PASS ${name}: ${JSON.stringify(r)?.slice(0, 300)}`);
                        return true;
                    } catch (e) {
                        output.appendLine(`FAIL ${name}: ${e.message}`);
                        return false;
                    }
                };
                output.appendLine('=== BRIDGE SELF-TEST ===');
                const status = await bridge.call('tkvsc.status');
                output.appendLine(`status: ${JSON.stringify(status)}`);
                const roots = status.projectRoots;
                if (!roots.length) {
                    output.appendLine('No project roots; skipping file ops.');
                    return;
                }
                const root = roots[0];
                await run('listProjects', () => bridge.call('tkvsc.listProjects'));
                const listing = await run('list(root)', () =>
                    bridge.call('tkvsc.list', { path: root })
                );
                if (!listing) return;
                const entries = await bridge.call('tkvsc.list', { path: root });
                output.appendLine(`root entries: ${entries.length}`);
                // Try to drill into the first readable file/dir for read tests.
                for (const e of entries) {
                    if (e.type === 'directory' || e.type === 'file') {
                        const probe = await run(`list/stat(${e.path})`, async () =>
                            e.type === 'directory'
                                ? bridge.call('tkvsc.list', { path: e.path })
                                : bridge.call('tkvsc.stat', { path: e.path })
                        );
                        if (probe && e.type === 'file') {
                            await run(`read(${e.path})`, async () =>
                                bridge.call('tkvsc.read', { path: e.path, maxBytes: 2000 })
                            );
                        }
                        break;
                    }
                }
                output.appendLine('=== SELF-TEST DONE ===');
            }
        )
    );
}

function deactivate() {}

module.exports = { activate, deactivate };
