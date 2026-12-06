"""Uma execução completa: recolher → analisar → alertar → resumo diário → exportar dashboard.

Usado pelo GitHub Actions (a cada 30 min) e pelo modo Termux.
    python -m app.run_once            # ciclo normal (o resumo sai sozinho à hora certa)
    python -m app.run_once --digest   # força o envio do resumo agora
"""
import asyncio
import sys

from app.collector import collect_once
from app.core.logging import setup_logging
from app.db import init_db
from app.export import export_dashboard
from app.pipeline import maybe_send_digest, prune, run_analysis, send_daily_digest


async def main(force_digest: bool = False) -> None:
    init_db()
    await collect_once()
    await run_analysis()
    if force_digest:
        print(await send_daily_digest())
    else:
        await maybe_send_digest()
    prune()
    export_dashboard()


if __name__ == "__main__":
    setup_logging()
    asyncio.run(main("--digest" in sys.argv))
