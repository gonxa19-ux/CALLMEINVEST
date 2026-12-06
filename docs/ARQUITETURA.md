# Arquitetura — InvestBot

## Versão custo zero

```
GitHub Actions (a cada 30 min, grátis)
   │
   ├─ providers ─► Yahoo (preços ações) · Binance (preços cripto) · Binance/OKX (traders, funding)
   │               RSS: Yahoo Finance, CoinDesk, Cointelegraph, Decrypt (notícias)
   │               SEC EDGAR (13F) · Telegram Whale Alert (baleias)
   │
   ├─ SQLite (guardado na cache do Actions entre execuções)
   │
   ├─ análise ─► sentimento por léxico → score (6 componentes) → sinal + explicação
   │
   ├─ alertas ─► ntfy (push no telemóvel, opcional) · resumo diário às 8h
   │
   └─ export ─► site/data.json ─► GitHub Pages (dashboard + barra de notícias)
```

O mesmo código corre no Termux (Android) com `uvicorn app.main:app`, que agenda o
mesmo ciclo e serve o dashboard em localhost.
