"""Run in the Hermes venv; one image comparison per source view."""
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path.home() / '.hermes/hermes-agent'))
from tools.vision_tools import vision_analyze_tool


async def main(jobs):
    slots = asyncio.Semaphore(5)

    async def review(job):
        async with slots:
            try:
                result = json.loads(await asyncio.wait_for(
                    vision_analyze_tool(job['pair'], job['prompt']), 95))
                print(json.dumps({'id': job['id'], 'result': result}), flush=True)
            except Exception as exc:
                print(json.dumps({'id': job['id'], 'error': str(exc)}), flush=True)

    await asyncio.gather(*(review(job) for job in jobs))


if __name__ == '__main__':
    asyncio.run(main(json.load(sys.stdin)))
