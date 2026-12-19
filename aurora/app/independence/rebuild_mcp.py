"""Run against a dedicated Blender MCP scene with no existing fleet data."""

import asyncio
import json
import os
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

root = Path(__file__).resolve().parent


async def check():
    import sys
    script = "author.py" if "--build" in sys.argv else "audit_blends.py"
    cmd = os.environ.get("BLENDER_MCP", "blender-mcp")
    async with stdio_client(StdioServerParameters(command=cmd)) as (reader, writer):
        async with ClientSession(reader, writer) as session:
            await session.initialize()
            code = f"import runpy; result=runpy.run_path({str(root / script)!r})['result']"
            response = await session.call_tool("execute_blender_code", {"code": code})
            data = json.loads(response.content[0].text)
            if response.isError or data["status"] != "ok":
                raise RuntimeError(data)
            output = root / "evidence" / (script[:-3] + "-mcp.json")
            output.parent.mkdir(exist_ok=True)
            output.write_text(json.dumps(data["result"], indent=2))
            print(output)


if __name__ == "__main__":
    asyncio.run(check())
