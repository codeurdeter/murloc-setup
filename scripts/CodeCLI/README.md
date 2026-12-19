# Project CLI for Windows

Click **AI** in the VS Code status bar, or use the top number row on the French keyboard. The same number selects a provider in Windows and VS Code.

| Provider | Desktop via AppHotkeys | In a trusted local VS Code window |
| --- | --- | --- |
| OpenAI | Win+7 opens ChatGPT | Ctrl+Shift+7 opens Codex |
| Anthropic | Win+8 opens Claude | Ctrl+Shift+8 opens Claude Code |
| Google | Win+9 opens Gemini | Ctrl+Shift+9 opens Antigravity |

The extension starts a CLI on first use and switches back to that terminal on subsequent presses. Closing the terminal ends the session. Closing the window does not automatically start the CLI on the next launch. No prompt, file content, or permission override is supplied. Each tool uses its own settings and login.

The working directory is the open folder. In a multi-root workspace the active file selects the root, with a folder picker if needed. An empty window uses the Windows home directory. Remote and untrusted workspaces are excluded.

## Install

1. Set up the standalone CLI launchers from [Murloc Voice](../MurlocVoice) in `~/.local/bin`. The extension uses `codex-native.exe`, `claude-native.exe`, and `agy-native.exe --no-server`. The voice app can stay closed.
2. Run `pwsh -File .\scripts\CodeCLI\install.ps1` from the repository. The script packages the local source and installs it using the VS Code CLI.
3. Merge the following into your VS Code user settings so the shortcuts also work when a terminal has focus. Preserve any other entries in the array.

```json
{
  "terminal.integrated.commandsToSkipShell": [
    "projectCli.codex",
    "projectCli.claude",
    "projectCli.agy"
  ]
}
```

Reload VS Code if already open. To remove the extension, run `code --uninstall-extension codeurdeter.project-cli` and remove these three entries from the array.
