# This project was developed with assistance from AI tools.
"""Windows-compatible entry point.

Sets WindowsSelectorEventLoopPolicy BEFORE uvicorn creates its event loop,
which is required for psycopg async support on Windows.
"""

import asyncio
import sys

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

import uvicorn

if __name__ == "__main__":
    # reload=True spawns child processes that lose the event loop policy on Windows
    uvicorn.run("src.main:app", host="0.0.0.0", port=8000, reload=sys.platform != "win32")
