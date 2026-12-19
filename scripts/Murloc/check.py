"""Verify the public MCP route without printing any addresses or creating jobs."""
import asyncio
import logging
from pathlib import Path
logging.disable(logging.CRITICAL)
from fastmcp import Client

async def main():
    url = Path(__file__).with_name("connector.txt").read_text().strip()
    async with Client(url, timeout=20) as client:
        tools = await client.list_tools()
        required = {"MurlocJobStart", "MurlocJobStop", "MurlocJobList", "MurlocJobStatus",
                    "MurlocTools", "MurlocUpload", "MurlocDownload", "PowerShell", "Screenshot", "AIAsk", "AIRun", "AIStatus", "AIHistory", "AIContinue", "AIStop", "AIQuota", "AIDashboard"}
        missing = required.difference(tool.name for tool in tools)
        if missing:
            raise RuntimeError("Missing tools")
        await client.call_tool("MurlocJobList", {})
        await client.call_tool("AIQuota", {})
        print(f"Murloc Windows OK ({len(tools)} tools)")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as exc:
        print(f"Connection failed ({type(exc).__name__}). Check task, Tailscale and Funnel.")
        raise SystemExit(1) from None
