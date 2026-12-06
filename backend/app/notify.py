"""Alertas grátis e opcionais.

- ntfy: notificações push no telemóvel (app "ntfy", grátis, sem conta). Basta escolher um
  nome de canal difícil de adivinhar e subscrevê-lo na app.
- Termux: notificação Android quando o bot corre no próprio telemóvel.
Sem nenhum configurado, os sinais ficam só no dashboard.
"""
import shutil
import subprocess

import httpx

from app.config import get_settings
from app.core.logging import get_logger

log = get_logger("notify")


async def send_ntfy(title: str, text: str) -> bool:
    s = get_settings()
    if not s.ntfy_topic:
        return False
    try:
        async with httpx.AsyncClient(timeout=20) as c:
            r = await c.post(f"https://ntfy.sh/{s.ntfy_topic}", content=text.replace("*", "").encode("utf-8"),
                             headers={"Title": title.encode("ascii", "ignore").decode(), "Tags": "chart_with_upwards_trend",
                                      "Markdown": "no"})
        if r.status_code != 200:
            log.warning("ntfy respondeu %s: %s", r.status_code, r.text[:200])
        return r.status_code == 200
    except httpx.HTTPError as exc:
        log.error("Falha no ntfy: %s", exc)
        return False


def send_android(title: str, text: str) -> bool:
    s = get_settings()
    exe = shutil.which("termux-notification")
    if not (s.notify_termux and exe):
        return False
    try:
        subprocess.run([exe, "--title", title, "--content", text.replace("*", "")[:1000], "--priority", "high"],
                       check=True, timeout=15)
        return True
    except (subprocess.SubprocessError, OSError) as exc:
        log.error("Falha na notificação Android: %s", exc)
        return False


async def notify(text: str, title: str = "InvestBot") -> bool:
    """True se pelo menos um canal funcionou; caso contrário o sinal fica só no dashboard."""
    sent = await send_ntfy(title, text)
    sent = send_android(title, text) or sent
    if not sent:
        log.info("Sem canal de alerta (só dashboard). Sinal:\n%s", text)
    return sent
