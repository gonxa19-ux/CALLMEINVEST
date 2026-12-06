# InvestBot 📈

Recomendações de ações e cripto com base em notícias e no que os grandes investidores
estão a fazer. **Custo: 0 €. Sem contas nem chaves de API.**

> ⚠️ Informação educativa, não constitui aconselhamento financeiro.

## Como funciona
A cada 30 minutos, o GitHub corre o bot de graça:
1. **Recolhe** notícias (RSS: Yahoo Finance, CoinDesk, Cointelegraph, Decrypt), preços (Yahoo, Binance),
   posicionamento dos traders de futuros (Binance/OKX), fundos (SEC 13F) e, opcionalmente, baleias (Telegram).
2. **Analisa**: sentimento das notícias + momentum + tendência + RSI + investidores + posicionamento.
3. **Decide**: COMPRA / MANTER / VENDA / OBSERVAR, com confiança e o porquê.
4. **Publica o dashboard** (GitHub Pages), com a barra de notícias em tempo real.
5. **Avisa-te no telemóvel** (opcional, app ntfy) quando um sinal muda para COMPRA ou VENDA, mais um resumo às 8h.

## 🚀 Pôr a funcionar
Já funciona sozinho. O dashboard fica em:
**https://raw.githack.com/gonxa19-ux/callmeinvest/dashboard/index.html**

(Opcional) Para teres um link mais bonito, ativa **Settings → Pages → Source: GitHub Actions**
e passa também a estar em `https://gonxa19-ux.github.io/callmeinvest/`.

Depois corre sozinho a cada 30 min.

**Mudar a lista de ativos** (opcional): Settings → Secrets and variables → Actions → *Variables* →
`WATCHLIST` = `NVDA,AAPL,BTC,ETH` (e `RISK_PROFILE` = conservador / moderado / agressivo).

### Notificações no telemóvel (opcional, grátis, sem conta)
1. Instala a app **ntfy** (Play Store ou F-Droid).
2. Na app, carrega em **+** e subscreve um nome difícil de adivinhar, ex.: `investbot-x7k2p9q`.
3. No GitHub, cria o *secret* `NTFY_TOPIC` com esse mesmo nome.

> ℹ️ O GitHub desativa workflows agendados em repositórios sem atividade há 60 dias.
> Se receberes um email a avisar, basta clicar em "Enable workflow".

### Baleias pelo Telegram (opcional)
Precisas de gerar a sessão **uma vez**, num computador ou no Termux:
```bash
cd backend && pip install telethon pydantic-settings
TELEGRAM_API_ID=123 TELEGRAM_API_HASH=abc python -m app.tools.telegram_login
```
Cola o texto que aparece no secret `TELEGRAM_SESSION_STRING`. Trata-o como uma password.

---

## 📱 Alternativa: correr no Android (Termux)
```bash
pkg update && pkg upgrade -y
pkg install python rust binutils termux-api -y      # + app "Termux:API" do F-Droid
cd callmeinvest && cp .env.example backend/.env
cd backend && pip install -r requirements.txt
pytest -q                                            # deve dar "17 passed"
python -m app.run_once                               # um ciclo completo
termux-wake-lock
uvicorn app.main:app --host 0.0.0.0 --port 8000      # dashboard em http://localhost:8000
```
Assim também recebes notificações do Android, mas o telemóvel tem de ficar ligado.

---

## Estrutura
```
.github/workflows/investbot.yml   ← corre tudo de 30 em 30 min (grátis)
site/index.html                   ← dashboard + barra de notícias
backend/app/
  providers/   rss · yahoo · binance (+OKX) · sec_edgar · telegram_whales
  analysis/    sentiment (léxico) · indicators · score · explain
  pipeline.py  análise → sinais → alertas → resumo diário
  notify.py    ntfy (push no telemóvel) + Android (Termux)
  run_once.py  um ciclo completo
backend/tests/                    ← 17 testes
```

## Limites a conhecer
- **Sentimento sem IA paga**: usa um dicionário de palavras financeiras (em inglês). Funciona bem
  com títulos claros ("beats", "plunges", "downgrade"), mas falha ironia e nuances.
- **Yahoo Finance**: endpoint público não oficial; se mudar, troca-se o provider.
- **Os sinais não são garantias.** Vê a "Taxa de acerto" no dashboard antes de confiares neles.
