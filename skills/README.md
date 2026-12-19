# Shared AI Skills

Drop any custom skill folder here as `skills/<skill-name>/SKILL.md`:

```text
skills/
└── my-skill/
    ├── SKILL.md        # Required: YAML frontmatter (name, description) + instructions
    ├── scripts/        # Optional: helper scripts
    └── references/     # Optional: extra docs loaded on demand
```

Then run:

```powershell
uv run --no-project .\scripts\sync-ai.py
```

`sync-ai.py` links every skill folder here as a Windows directory junction into:
- **Antigravity (`agy` CLI & App):** `~/.gemini/config/skills/<skill-name>`
- **Claude Code (`claude` CLI & VS Code):** `~/.claude/skills/<skill-name>`
- **OpenAI Codex (`codex` CLI & VS Code):** `~/.codex/skills/<skill-name>`

Edits to files inside a linked skill apply immediately across all tools without re-running the sync script. Re-run `sync-ai.py` only when adding, renaming, or removing a skill folder (or after editing `mcp.json`).
