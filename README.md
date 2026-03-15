# web_crawling_descricao_reels_instagram

Crawler de descrições de Reels do Instagram usando **Playwright** (Python).

Captura a URL e a descrição (caption) de cada reel de um perfil público e salva cada uma em um arquivo `.txt` separado.

---

## Pré-requisitos

- Python 3.10+
- Node.js (para o Playwright baixar os browsers — já incluído no instalador)

---

## Instalação

```bash
# 1. Crie o ambiente virtual
python -m venv .venv

# 2. Ative o ambiente virtual
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # Linux/macOS

# 3. Instale as dependências
pip install -r requirements.txt

# 4. Baixe o browser Chromium
.venv\Scripts\python -m playwright install chromium
```

---

## Uso

### Passo 1 — Login (fazer apenas uma vez)

Abre um browser real para você fazer login. A sessão fica salva em `.playwright-profile/` e é reutilizada pelo crawler.

```bash
.venv\Scripts\python login.py
```

### Passo 2 — Executar o Crawler

```bash
# Captura 10 reels do usuário padrão (usuarioinstagram)
.venv\Scripts\python crawler.py

# Escolher quantidade de reels
.venv\Scripts\python crawler.py --max-reels 50

# Outro usuário
.venv\Scripts\python crawler.py --user outro_usuario --max-reels 20

# Pasta de saída personalizada
.venv\Scripts\python crawler.py --max-reels 30 --output ./meus_reels

# Sem abrir janela do browser
.venv\Scripts\python crawler.py --max-reels 100 --headless
```

### Todas as opções

| Opção | Padrão | Descrição |
|---|---|---|
| `--user` | `usuarioinstagram` | Username do Instagram |
| `--max-reels` | `10` | Quantidade máxima de reels |
| `--output` | `./output` | Pasta de saída dos arquivos .txt |
| `--headless` | `False` | Roda sem abrir janela do browser |

---

## Saída

```
output/
├── 001_<reel_id>_<slug_desc>.txt   ← descrição do 1º reel
├── 002_<reel_id>_<slug_desc>.txt   ← descrição do 2º reel
├── ...
└── _index.json                     ← índice geral com todos os resultados
```

Cada `.txt` contém:

```
URL: https://www.instagram.com/reel/XXXXX/
Capturado em: 2026-03-15 12:00:00
────────────────────────────────────────────────────────────
Texto da descrição do reel aqui...
```

---

## Como funciona

1. **Login persistente**: salva a sessão autenticada no perfil do Chromium em `.playwright-profile/`, evitando login a cada execução.
2. **Coleta de links**: acessa a página de reels e rola automaticamente para carregar mais vídeos até atingir `--max-reels`.
3. **Extração de descrição**: usa 3 estratégias em sequência:
   - `<meta property="og:description">` (mais rápido e confiável)
   - Seletores DOM no `<article>`
   - JSON-LD estruturado na página
4. **Salvamento**: cada reel é salvo em um `.txt` com nome único, mais um `_index.json` com todos os resultados.

---

## Estrutura do Projeto

```
.
├── .playwright-profile/   ← sessão autenticada (ignorado pelo git)
├── .venv/                 ← ambiente virtual Python
├── output/                ← arquivos .txt gerados
├── crawler.py             ← script principal do crawler
├── login.py               ← script de autenticação interativa
├── requirements.txt       ← dependências Python
└── README.md
```

---

## Observações

- O perfil `.playwright-profile/` **não é commitado** (está no `.gitignore`). Cada usuário precisa fazer seu próprio login.
- O Instagram tem proteções anti-bot; o uso de um perfil persistente autenticado é a abordagem mais confiável.
- Se o crawler parar de funcionar, execute `login.py` novamente para renovar a sessão.