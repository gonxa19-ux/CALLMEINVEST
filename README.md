# InvestBot 📈

Alertas no WhatsApp com recomendações de ações e cripto, baseadas em notícias e no que
os grandes investidores estão a fazer. **Custo: 0 €.**

> ⚠️ Informação educativa, não constitui aconselhamento financeiro.

## Como funciona
A cada 30 minutos, o GitHub corre o bot de graça:
1. **Recolhe** notícias (Finnhub, CryptoPanic), preços (Yahoo, Binance), insiders (Finnhub),
   fundos (SEC 13F), top traders de futuros (Binance) e baleias (canal do Whale Alert no Telegram).
2. **Analisa**: sentimento das notícias + momentum + tendência + RSI + investidores + posicionamento.
3. **Decide**: COMPRA / MANTER / VENDA / OBSERVAR, com confiança e o porquê.
4. **Avisa-te no WhatsApp** quando um sinal muda para COMPRA ou VENDA, mais um resumo às 8h.
5. **Atualiza o dashboard** (GitHub Pages), com a barra de notícias em tempo real.

---

## 🚀 Instalação no GitHub (recomendado — não precisa do telemóvel ligado)

### 1. Criar as contas grátis (10 min)
| O quê | Onde | Obrigatório? |
|---|---|---|
| GitHub | github.com | ✅ |
| CallMeBot (WhatsApp) | adiciona o contacto do CallMeBot (número em callmebot.com) e envia-lhe `I allow callmebot to send me messages`. Recebes a chave por WhatsApp. | ✅ |
| Finnhub | finnhub.io/register | recomendado (ações) |
| CryptoPanic | cryptopanic.com/developers/api | recomendado (cripto) |
| Telegram API | my.telegram.org → API development tools | opcional (baleias) |

### 2. Pôr o código no GitHub
1. Cria um repositório **público** (no GitHub, o Actions é grátis e ilimitado em repositórios públicos;
   as tuas chaves ficam escondidas nos *Secrets*, nunca no código).
2. Carrega todos os ficheiros desta pasta (no telemóvel: *Add file → Upload files*).

### 3. Colocar as chaves
Em **Settings → Secrets and variables → Actions**:

**Secrets** (privados):
`CALLMEBOT_PHONE` (ex: +351912345678), `CALLMEBOT_APIKEY`, `FINNHUB_API_KEY`,
`CRYPTOPANIC_API_KEY`, `SEC_USER_AGENT` (ex: `InvestBot teu@email.com`)
e, se quiseres as baleias, `TELEGRAM_API_ID`, `TELEGRAM_API_HASH`, `TELEGRAM_SESSION_STRING`.

**Variables** (opcionais): `WATCHLIST` (ex: `NVDA,AAPL,BTC,ETH`), `RISK_PROFILE`, `DIGEST_HOUR`, `MAX_ALERTS_PER_DAY`.

### 4. Ligar o dashboard
**Settings → Pages → Source: GitHub Actions.**

### 5. Arrancar
**Actions → InvestBot → Run workflow.** Ao fim de ~2 min tens o dashboard em
`https://<o-teu-user>.github.io/<repositório>/`, e a partir daí corre sozinho a cada 30 min.

> ℹ️ O GitHub desativa workflows agendados em repositórios sem atividade há 60 dias.
> Se receberes um email a avisar, basta clicar em "Enable workflow" (ou fazer um commit).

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
cd investbot && cp .env.example backend/.env && nano backend/.env
cd backend && pip install -r requirements.txt
pytest -q                                            # deve dar "15 passed"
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
  providers/   yahoo · binance · finnhub · cryptopanic · sec_edgar · telegram_whales
  analysis/    sentiment (léxico) · indicators · score · explain
  pipeline.py  análise → sinais → alertas → resumo diário
  notify.py    WhatsApp (CallMeBot) + Android (Termux)
  run_once.py  um ciclo completo
backend/tests/                    ← 15 testes
```

## Limites a conhecer
- **Sentimento sem IA paga**: usa um dicionário de palavras financeiras (em inglês). Funciona bem
  com títulos claros ("beats", "plunges", "downgrade"), mas falha ironia e nuances.
- **CallMeBot**: só envia (não aceita comandos) e é só para uso pessoal.
- **Yahoo Finance**: endpoint público não oficial; se mudar, troca-se o provider.
- **Os sinais não são garantias.** Vê a "Taxa de acerto" no dashboard antes de confiares neles.
