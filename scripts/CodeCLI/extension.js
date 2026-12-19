'use strict';
const vscode = require('vscode');
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');

const tools = [
  { id: 'codex', name: 'Codex', args: [] },
  { id: 'claude', name: 'Claude Code', args: [] },
  { id: 'agy', name: 'Antigravity', args: ['--no-server'] }
];

function activate(context) {
  const { window, workspace, commands } = vscode;
  if (process.platform !== 'win32' || vscode.env.remoteName || !workspace.isTrusted) return;
  const sessions = new Map();
  const home = os.homedir();
  const button = window.createStatusBarItem('projectCli', vscode.StatusBarAlignment.Left, 30);
  button.name = 'AI terminals';
  button.text = '$(terminal) AI';
  button.command = 'projectCli.pick';
  button.tooltip = tools.map((t, i) => 'Ctrl+Shift+' + (i + 7) + '  ' + t.name).join('\n');
  context.subscriptions.push(button, window.onDidCloseTerminal(closed => {
    for (const [key, terminal] of sessions) {
      if (terminal === closed) sessions.delete(key);
    }
  }));
  button.show();

  async function folder() {
    const roots = workspace.workspaceFolders || [];
    if (!roots.length) return home;
    const uri = window.activeTextEditor?.document.uri;
    const root = (uri && workspace.getWorkspaceFolder(uri)) ||
      (roots.length === 1 ? roots[0] : await window.showWorkspaceFolderPick({ placeHolder: 'Choose a project for this terminal' }));
    if (!root) return;
    if (root.uri.scheme === 'file') return root.uri.fsPath;
    window.showWarningMessage('Open a local project to launch an AI terminal.');
  }

  function key(tool, cwd) {
    return tool.id + ':' + cwd.toLowerCase();
  }

  function focus(tool, cwd) {
    if (!workspace.isTrusted) return;
    const id = key(tool, cwd);
    let terminal = sessions.get(id);
    if (!terminal || terminal.exitStatus !== undefined) {
      // Only launch executables in the user's bin directory, never in the workspace.
      const shellPath = path.join(home, '.local', 'bin', tool.id + '-native.exe');
      if (!fs.existsSync(shellPath)) {
        window.showErrorMessage('Missing CLI launcher at ' + shellPath);
        return;
      }
      const name = (workspace.workspaceFolders?.length > 1)
        ? tool.name + ' · ' + path.basename(cwd) : tool.name;
      terminal = window.createTerminal({
        name, cwd, shellPath, shellArgs: tool.args, isTransient: true,
        location: vscode.TerminalLocation.Panel, iconPath: new vscode.ThemeIcon('terminal')
      });
      sessions.set(id, terminal);
    }
    terminal.show(false);
  }

  for (const tool of tools) {
    context.subscriptions.push(commands.registerCommand('projectCli.' + tool.id, async () => {
      const cwd = await folder();
      if (cwd) focus(tool, cwd);
    }));
  }
  context.subscriptions.push(commands.registerCommand('projectCli.pick', async () => {
    const cwd = await folder();
    if (!cwd) return;
    const items = tools.map((tool, i) => ({
      label: tool.name, tool, description: 'Ctrl+Shift+' + (i + 7),
      detail: sessions.has(key(tool, cwd)) ? 'Switch to open terminal' : 'Start in ' + cwd
    }));
    const item = await window.showQuickPick(items, { placeHolder: 'AI terminals · ' + cwd });
    if (item) focus(item.tool, cwd);
  }));
}

module.exports = { activate };
