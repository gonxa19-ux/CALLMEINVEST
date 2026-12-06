"""Alertas grátis: WhatsApp via CallMeBot (uso pessoal) + notificação Android (Termux)."""
import shutil
import subprocess

import httpx

from app.config import get_settings
from app.core.logging import get_logger

log = get_logger("notify")
CALLMEBOT = "https://api.callmebot.com/whatsapp.php"


async def send_whatsapp(text: str) -> bool:
    s = get_settings()
    if not (s.callmebot_phone and s.callmebot_apikey):
        return False
    try:
        async with httpx.AsyncClient(timeout=30) as c:
            r = await c.get(CALLMEBOT, params={"phone": s.callmebot_phone, "text": text,
                                               "apikey": s.callmebot_apikey})
        ok = r.status_code == 200 and "error" not in r.text.lower()[:300]
        if not ok:
            log.warning("CallMeBot respondeu %s: %s", r.status_code, r.text[:200])
        return ok
    except httpx.HTTPError as exc:
        log.error("Falha no CallMeBot: %s", exc)
        return False


def send_android(title: str, text: str) -> bool:
    s = get_settings()
    exe = shutil.which("termux-notification")
    if not (s.notify_termux and exe):
        return False
    plain = text.replace("*", "")
    try:
        subprocess.run([exe, "--title", title, "--content", plain[:1000], "--priority", "high"],
                       check=True, timeout=15)
        return True
    except (subprocess.SubprocessError, OSError) as exc:
        log.error("Falha na notificação Android: %s", exc)
        return False


async def notify(text: str, title: str = "InvestBot") -> bool:
    """Envia por todos os canais disponíveis. True se pelo menos um funcionou."""
    wa = await send_whatsapp(text)
    an = send_android(title, text)
    if not (wa or an):
        log.info("Sem canal de alerta configurado. Mensagem:\n%s", text)
    return wa or an
