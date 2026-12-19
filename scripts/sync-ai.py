"""Sync shared AI rules (AGENTS.md), skills, and MCP configs across AI CLIs & apps.

Usage:
    uv run --no-project scripts/sync-ai.py [--vscode]
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import sys
import tomllib

if os.name == "nt":
    import _winapi


REPO_DIR = Path(__file__).resolve().parent.parent
REPO_AGENTS = REPO_DIR / "AGENTS.md"
REPO_MCP = REPO_DIR / "mcp.json"
REPO_SKILLS = REPO_DIR / "skills"

HOME = Path.home()
APPDATA = Path(os.environ.get("APPDATA", HOME / "AppData/Roaming"))

ENV_PATTERN = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")
BARE_TOML_KEY = re.compile(r"^[A-Za-z0-9_-]+$")
TOML_HEADER_RE = re.compile(r"^\s*\[([^\[\]]+)\]\s*(?:#.*)?$")


def expand_value(value: str, *, is_path: bool = False) -> str:
    def replace_env(match: re.Match[str]) -> str:
        var = match.group(1)
        if var not in os.environ:
            print(f"  ! environment variable ${{{var}}} is not set; leaving placeholder", file=sys.stderr)
            return match.group(0)
        return os.environ[var]

    out = ENV_PATTERN.sub(replace_env, value)
    if out.startswith(("~/", "~\\")):
        out = str(HOME / out[2:])
    elif is_path and out == "~":
        out = str(HOME)
    return out


def load_canonical_mcp() -> dict[str, dict]:
    raw = json.loads(REPO_MCP.read_text(encoding="utf-8"))
    servers = raw.get("mcpServers", {})
    expanded: dict[str, dict] = {}
    for name, cfg in servers.items():
        entry: dict = {}
        if "command" in cfg:
            entry["command"] = expand_value(str(cfg["command"]), is_path=True)
        if "args" in cfg:
            entry["args"] = [expand_value(str(a)) for a in cfg["args"]]
        if "url" in cfg:
            entry["url"] = expand_value(str(cfg["url"]))
        if "env" in cfg and cfg["env"]:
            entry["env"] = {str(k): expand_value(str(v)) for k, v in cfg["env"].items()}
        for extra_key in ("headers", "disabled", "timeout"):
            if extra_key in cfg:
                entry[extra_key] = cfg[extra_key]
        expanded[name] = entry
    return expanded


def write_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.partial")
    tmp.write_text(text, encoding="utf-8", newline="\n")
    tmp.replace(path)


def sync_agents_md() -> None:
    home_agents = HOME / "AGENTS.md"
    if not home_agents.exists():
        home_agents.write_bytes(REPO_AGENTS.read_bytes())
        print(f"  + copied {REPO_AGENTS} -> {home_agents}")
    elif REPO_AGENTS.exists():
        home_bytes = home_agents.read_bytes()
        repo_bytes = REPO_AGENTS.read_bytes()
        if home_bytes != repo_bytes:
            # Rule 2: agents edit ~/AGENTS.md directly in-place, while git pull updates REPO_AGENTS.
            # Keep whichever was modified more recently, writing in-place to preserve hardlinks.
            if home_agents.stat().st_mtime_ns >= REPO_AGENTS.stat().st_mtime_ns:
                REPO_AGENTS.write_bytes(home_bytes)
                print(f"  ~ synced newer {home_agents} -> {REPO_AGENTS}")
            else:
                home_agents.write_bytes(repo_bytes)
                print(f"  ~ synced newer {REPO_AGENTS} -> {home_agents}")

    # Codex: hardlink ~/.codex/AGENTS.md -> ~/AGENTS.md
    codex_agents = HOME / ".codex/AGENTS.md"
    codex_agents.parent.mkdir(parents=True, exist_ok=True)
    need_link = True
    if codex_agents.exists():
        if os.stat(codex_agents).st_ino == os.stat(home_agents).st_ino:
            need_link = False
        else:
            codex_agents.unlink()
    if need_link:
        os.link(home_agents, codex_agents)
        print(f"  + hardlinked {codex_agents} -> {home_agents}")

    # Antigravity: ~/.gemini/config/GEMINI.md
    gemini_md = HOME / ".gemini/config/GEMINI.md"
    gemini_expected = f"@[Machine Setup & Global Agent Instructions]({home_agents.as_posix()})\n"
    if not gemini_md.exists() or gemini_md.read_text(encoding="utf-8") != gemini_expected:
        write_atomic(gemini_md, gemini_expected)
        print(f"  ~ updated {gemini_md}")

    # Claude Code: ~/.claude/CLAUDE.md
    claude_md = HOME / ".claude/CLAUDE.md"
    claude_expected = f"@{home_agents}\n"
    if not claude_md.exists() or claude_md.read_text(encoding="utf-8").strip() != claude_expected.strip():
        write_atomic(claude_md, claude_expected)
        print(f"  ~ updated {claude_md}")


def is_link_or_junction(path: Path) -> bool:
    if path.is_symlink():
        return True
    if hasattr(path, "is_junction") and path.is_junction():
        return True
    return False


def read_link_target(path: Path) -> Path | None:
    try:
        raw = os.readlink(path)
    except OSError:
        return None
    if raw.startswith("\\\\?\\"):
        raw = raw[4:]
    return Path(raw).resolve()


def remove_link(path: Path) -> None:
    if os.name == "nt" and hasattr(path, "is_junction") and path.is_junction():
        os.rmdir(path)
    else:
        path.unlink()


def create_dir_link(src: Path, dst: Path) -> None:
    if os.name == "nt":
        _winapi.CreateJunction(str(src.resolve()), str(dst))
    else:
        os.symlink(src.resolve(), dst, target_is_directory=True)


def sync_skills() -> None:
    REPO_SKILLS.mkdir(parents=True, exist_ok=True)
    repo_skills_resolved = REPO_SKILLS.resolve()
    skills = sorted(
        d for d in REPO_SKILLS.iterdir()
        if d.is_dir() and not d.name.startswith(".") and (d / "SKILL.md").is_file()
    )
    active_names = {d.name for d in skills}

    targets = [
        ("Antigravity", HOME / ".gemini/config/skills"),
        ("Claude Code", HOME / ".claude/skills"),
        ("Codex", HOME / ".codex/skills"),
    ]

    for label, target_dir in targets:
        target_dir.mkdir(parents=True, exist_ok=True)

        # Clean up stale junctions pointing into REPO_SKILLS that no longer exist
        for existing in list(target_dir.iterdir()):
            if not is_link_or_junction(existing):
                continue
            link_target = read_link_target(existing)
            if link_target is not None and repo_skills_resolved in link_target.parents:
                if existing.name not in active_names or not link_target.exists():
                    remove_link(existing)
                    print(f"  - [{label}] removed stale skill link {existing.name}")

        # Link active skills
        for skill_dir in skills:
            dst = target_dir / skill_dir.name
            expected = skill_dir.resolve()
            if is_link_or_junction(dst):
                if read_link_target(dst) == expected:
                    continue
                remove_link(dst)
            elif dst.exists():
                print(
                    f"  ! [{label}] {dst} already exists as a regular folder; "
                    f"move it into {REPO_SKILLS} if you want it shared",
                    file=sys.stderr,
                )
                continue
            create_dir_link(expected, dst)
            print(f"  + [{label}] linked skill {skill_dir.name} -> {dst}")

    print(f"  ✓ skills in sync ({len(skills)} shared skill(s) in {REPO_SKILLS})")


def update_json_mcp(path: Path, servers: dict[str, dict], *, key: str = "mcpServers", claude_code: bool = False) -> bool:
    data: dict = {}
    if path.is_file():
        data = json.loads(path.read_text(encoding="utf-8"))

    formatted: dict[str, dict] = {}
    for name, cfg in servers.items():
        if claude_code:
            if "url" in cfg:
                entry = {"type": "http", "url": cfg["url"]}
                if "headers" in cfg:
                    entry["headers"] = cfg["headers"]
            else:
                entry = {
                    "type": "stdio",
                    "command": cfg["command"],
                    "args": cfg.get("args", []),
                    "env": cfg.get("env", {}),
                }
            formatted[name] = entry
        else:
            formatted[name] = dict(cfg)

    if data.get(key) == formatted:
        return False
    data[key] = formatted
    write_atomic(path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    return True


def toml_key(key: str) -> str:
    return key if BARE_TOML_KEY.match(key) else json.dumps(key)


def toml_str(value: str) -> str:
    if "\\" in value and "'" not in value and all(ord(c) >= 0x20 for c in value):
        return f"'{value}'"
    return json.dumps(value, ensure_ascii=False)


def render_codex_mcp_toml(servers: dict[str, dict]) -> str:
    blocks: list[str] = []
    for name, cfg in servers.items():
        lines = [f"[mcp_servers.{toml_key(name)}]"]
        if "command" in cfg:
            lines.append(f"command = {toml_str(cfg['command'])}")
        if "args" in cfg:
            rendered_args = ", ".join(toml_str(a) for a in cfg["args"])
            lines.append(f"args = [{rendered_args}]")
        if "url" in cfg:
            lines.append(f"url = {toml_str(cfg['url'])}")
        if cfg.get("disabled"):
            lines.append("enabled = false")
        if cfg.get("env"):
            lines.append("")
            lines.append(f"[mcp_servers.{toml_key(name)}.env]")
            for k, v in cfg["env"].items():
                lines.append(f"{toml_key(k)} = {toml_str(v)}")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def is_mcp_toml_section(header: str) -> bool:
    stripped = header.strip()
    return stripped == "mcp_servers" or stripped.startswith("mcp_servers.")


def update_codex_toml(path: Path, servers: dict[str, dict]) -> bool:
    existing = path.read_text(encoding="utf-8") if path.is_file() else ""
    kept_sections: list[str] = []
    current_lines: list[str] = []
    skip_current = False

    for line in existing.splitlines():
        match = TOML_HEADER_RE.match(line)
        if match:
            if current_lines and not skip_current:
                chunk = "\n".join(current_lines).strip()
                if chunk:
                    kept_sections.append(chunk)
            current_lines = [line]
            skip_current = is_mcp_toml_section(match.group(1))
        else:
            current_lines.append(line)

    if current_lines and not skip_current:
        chunk = "\n".join(current_lines).strip()
        if chunk:
            kept_sections.append(chunk)

    mcp_block = render_codex_mcp_toml(servers).strip()
    parts = ([mcp_block] if mcp_block else []) + kept_sections
    new_text = ("\n\n".join(parts) + "\n") if parts else ""

    # Validate generated TOML with stdlib tomllib before touching disk
    tomllib.loads(new_text)

    if existing == new_text:
        return False
    write_atomic(path, new_text)
    return True


def sync_mcp(*, include_vscode: bool = False) -> None:
    servers = load_canonical_mcp()

    # 1. Antigravity (CLI & App)
    agy_mcp = HOME / ".gemini/config/mcp_config.json"
    if update_json_mcp(agy_mcp, servers):
        print(f"  ~ [Antigravity] updated {agy_mcp}")

    # 2. Claude Code (CLI & VS Code extension)
    claude_code_cfg = HOME / ".claude.json"
    if update_json_mcp(claude_code_cfg, servers, claude_code=True):
        print(f"  ~ [Claude Code] updated {claude_code_cfg}")

    # 3. OpenAI Codex (CLI & VS Code extension)
    codex_cfg = HOME / ".codex/config.toml"
    if update_codex_toml(codex_cfg, servers):
        print(f"  ~ [Codex] updated {codex_cfg}")

    # 4. Claude Desktop app (if installed)
    claude_desktop_dir = APPDATA / "Claude"
    if claude_desktop_dir.is_dir():
        claude_desktop_cfg = claude_desktop_dir / "claude_desktop_config.json"
        if update_json_mcp(claude_desktop_cfg, servers):
            print(f"  ~ [Claude Desktop] updated {claude_desktop_cfg}")

    # 5. Cursor (if installed)
    cursor_dir = HOME / ".cursor"
    if cursor_dir.is_dir():
        cursor_cfg = cursor_dir / "mcp.json"
        if update_json_mcp(cursor_cfg, servers):
            print(f"  ~ [Cursor] updated {cursor_cfg}")

    # 6. VS Code native MCP (only if explicitly requested or already present)
    vscode_mcp = APPDATA / "Code/User/mcp.json"
    if include_vscode or vscode_mcp.is_file():
        if update_json_mcp(vscode_mcp, servers, key="servers"):
            print(f"  ~ [VS Code] updated {vscode_mcp}")

    print(f"  ✓ MCP servers in sync ({len(servers)} server(s) from {REPO_MCP.name})")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vscode", action="store_true", help="Also write %%APPDATA%%/Code/User/mcp.json")
    args = parser.parse_args()

    print("Syncing AI rules, skills, and MCP configs...")
    sync_agents_md()
    sync_skills()
    sync_mcp(include_vscode=args.vscode)
    print("Done.")


if __name__ == "__main__":
    main()
