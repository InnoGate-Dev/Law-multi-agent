import asyncio
import httpx
import json

async def run():
    async with httpx.AsyncClient() as client:
        # We need a token or we can just hit test-session/stream?
        # In main.py there is an endpoint for testing?
        pass

if __name__ == "__main__":
    asyncio.run(run())
