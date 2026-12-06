"""SEC EDGAR (grátis, sem chave): últimas posições 13F de fundos que escolhes seguir.

Para insiders (Form 4) usamos o Finnhub, que já entrega os dados estruturados.
Aqui seguimos fundos conhecidos via CIK e comparamos os dois últimos 13F.
"""
from datetime import datetime, timezone

from app.providers.base import ActivityProvider, InvestorActivity

SUBMISSIONS = "https://data.sec.gov/submissions/CIK{cik:010d}.json"

# Fundos seguidos (CIK da SEC). Edita à vontade.
TRACKED_FUNDS = {
    1067983: "Berkshire Hathaway",
    1350694: "Bridgewater Associates",
    1649339: "Scion Asset Management (Michael Burry)",
    1336528: "Pershing Square (Bill Ackman)",
}


class SecEdgar13F(ActivityProvider):
    """Assinala quando um fundo seguido publicou um 13F novo (últimos 45 dias).

    Comparar posições linha a linha exige descarregar e interpretar o XML de cada
    13F; fica preparado em `parse_holdings` para a fase 2, para não sobrecarregar
    a recolha periódica.
    """
    name = "sec_edgar"

    def enabled(self) -> bool:
        return "@" in self.settings.sec_user_agent

    async def fetch_activity(self, tickers: list[str]) -> list[InvestorActivity]:
        headers = {"User-Agent": self.settings.sec_user_agent}
        out: list[InvestorActivity] = []
        now = datetime.now(timezone.utc)
        for cik, fund in TRACKED_FUNDS.items():
            d = await self.http.get_json(SUBMISSIONS.format(cik=cik), headers=headers, cache_ttl=21600)
            recent = (d or {}).get("filings", {}).get("recent", {})
            for form, date, acc in zip(recent.get("form", []), recent.get("filingDate", []),
                                       recent.get("accessionNumber", [])):
                if form != "13F-HR":
                    continue
                filed = datetime.fromisoformat(date).replace(tzinfo=timezone.utc)
                if (now - filed).days <= 45:
                    out.append(InvestorActivity(
                        ticker="*", kind="fund_13f", actor=fund, action="filing",
                        value_usd=None, ts=filed, provider=self.name,
                        source_url=f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc.replace('-', '')}/",
                    ))
                break   # só o 13F mais recente
        return out
