"""
crawler.py — Web Crawler de Reels do Instagram

Acessa o perfil de reels de um usuário do Instagram, coleta a URL
e a descrição (caption) de cada reel e salva em arquivos .txt separados.

Uso:
    .venv\\Scripts\\python crawler.py <URL_PERFIL> [OPÇÕES]

Argumentos:
    URL_PERFIL  URL do perfil ou username do Instagram
                Ex: https://www.instagram.com/fulano/
                Ex: fulano

Opções:
    --max-reels Quantidade máxima de reels a capturar (padrão: 10)
    --output    Pasta de saída dos arquivos .txt (padrão: ./output)
    --headless  Executa sem abrir janela do browser (padrão: False)

Exemplos:
    .venv\\Scripts\\python crawler.py https://www.instagram.com/usuarioinstagram/ --max-reels 20
    .venv\\Scripts\\python crawler.py usuarioinstagram --max-reels 50 --output ./reels
    .venv\\Scripts\\python crawler.py https://www.instagram.com/outro_usuario/ --max-reels 100 --headless
"""

import argparse
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

# ── Configurações ────────────────────────────────────────────────────────────
PROFILE_DIR = str(Path(__file__).parent / ".playwright-profile")
DEFAULT_MAX_REELS = 10
DEFAULT_OUTPUT = "./output"

INSTAGRAM_BASE = "https://www.instagram.com/"

# Quanto tempo esperar (ms) ao rolar a página para carregar mais reels
SCROLL_PAUSE_MS = 2500
# Máximo de tentativas de scroll sem novos reels antes de desistir
MAX_SCROLL_ATTEMPTS_WITHOUT_NEW = 5
# Timeout para navegação (ms)
NAV_TIMEOUT = 30_000


# ── Helpers ──────────────────────────────────────────────────────────────────

def parse_profile_url(profile_input: str) -> tuple[str, str]:
    """
    Recebe uma URL completa ou username e retorna (username, reels_url).
    Exemplos aceitos:
      - https://www.instagram.com/fulano/
      - https://www.instagram.com/fulano/reels/
      - fulano
    """
    # Remove trailing slash e espaços
    raw = profile_input.strip().rstrip("/")

    if raw.startswith("http"):
        # Extrai o username do path da URL
        path = raw.replace("https://www.instagram.com", "").replace("http://www.instagram.com", "")
        parts = [p for p in path.split("/") if p and p != "reels"]
        if not parts:
            print("❌ Não foi possível extrair o username da URL informada.")
            sys.exit(1)
        username = parts[0]
    else:
        # Assumir que é o username diretamente
        username = raw

    reels_url = f"{INSTAGRAM_BASE}{username}/reels/"
    return username, reels_url


def slugify(text: str, max_len: int = 60) -> str:
    """Gera um slug seguro para usar como nome de arquivo."""
    text = re.sub(r"[^\w\s-]", "", text, flags=re.UNICODE)
    text = re.sub(r"[\s_-]+", "_", text).strip("_")
    return text[:max_len] if text else "sem_descricao"


def sanitize_filename(url: str, description: str, index: int) -> str:
    """Cria um nome de arquivo único baseado no índice e início da descrição."""
    reel_id = url.rstrip("/").split("/")[-1]
    desc_slug = slugify(description[:40]) if description.strip() else "sem_descricao"
    return f"{index:03d}_{reel_id}_{desc_slug}.txt"


def save_reel(output_dir: Path, index: int, url: str, description: str) -> Path:
    """Salva um reel em arquivo .txt e retorna o caminho do arquivo."""
    filename = sanitize_filename(url, description, index)
    filepath = output_dir / filename

    content = (
        f"URL: {url}\n"
        f"Capturado em: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
        f"{'─' * 60}\n"
        f"{description}\n"
    )
    filepath.write_text(content, encoding="utf-8")
    return filepath


# ── Coleta de links de reels ─────────────────────────────────────────────────

def collect_reel_links(page, reels_url: str, max_reels: int) -> list[str]:
    """
    Acessa a página de reels e rola até coletar `max_reels` links únicos.
    Retorna uma lista de URLs de reels.
    """
    print(f"\n🔍 Acessando: {reels_url}")
    page.goto(reels_url, wait_until="domcontentloaded", timeout=NAV_TIMEOUT)

    # Espera a grade de reels carregar
    try:
        page.wait_for_selector("article", timeout=NAV_TIMEOUT)
    except PlaywrightTimeoutError:
        print("⚠️  Não encontrou artigos. Verifique se está logado ou se o perfil é público.")

    collected: set[str] = set()
    scroll_attempts_without_new = 0

    print(f"📜 Coletando links... (alvo: {max_reels} reels)\n")

    while len(collected) < max_reels:
        # Captura todos os links de reels visíveis na página
        links = page.eval_on_selector_all(
            "a[href*='/reel/']",
            "els => els.map(e => e.href)"
        )

        new_links = {
            url for url in links
            if "/reel/" in url and url not in collected
        }

        if new_links:
            for link in new_links:
                if len(collected) < max_reels:
                    collected.add(link)
            scroll_attempts_without_new = 0
            print(f"   ↳ {len(collected)}/{max_reels} links coletados", end="\r")
        else:
            scroll_attempts_without_new += 1

        if len(collected) >= max_reels:
            break

        if scroll_attempts_without_new >= MAX_SCROLL_ATTEMPTS_WITHOUT_NEW:
            print(f"\n⚠️  Não há mais reels para carregar (encontrei {len(collected)}).")
            break

        # Rola até o fim da página para carregar mais
        page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        page.wait_for_timeout(SCROLL_PAUSE_MS)

    print(f"\n✅ Total de links coletados: {len(collected)}")
    return list(collected)[:max_reels]


# ── Extração da descrição de um reel ─────────────────────────────────────────

def extract_description(page, reel_url: str) -> str:
    """
    Acessa a página individual do reel e extrai a descrição/caption.
    Tenta múltiplas estratégias de seleção.
    """
    try:
        page.goto(reel_url, wait_until="domcontentloaded", timeout=NAV_TIMEOUT)
        page.wait_for_timeout(2000)
    except PlaywrightTimeoutError:
        print(f"      ⏱️  Timeout ao acessar {reel_url}")
        return ""

    description = ""

    # Estratégia 1: meta tag og:description (mais confiável, sem JS)
    try:
        meta = page.locator('meta[property="og:description"]')
        content = meta.get_attribute("content", timeout=5000)
        if content:
            # Remove o sufixo padrão do Instagram
            description = re.sub(
                r'\s*\d+[KkMm]?\s+[Ll]ikes?,\s+\d+\s+[Cc]omments?.*$',
                '',
                content
            ).strip()
    except Exception:
        pass

    # Estratégia 2: elemento do DOM com a caption
    if not description:
        selectors = [
            "article h1",
            "article span[class*='caption']",
            # selector genérico de span dentro de article que contenha texto longo
            "article div > span",
        ]
        for selector in selectors:
            try:
                elements = page.locator(selector).all()
                for el in elements:
                    text = el.inner_text(timeout=3000).strip()
                    if len(text) > 10:
                        description = text
                        break
                if description:
                    break
            except Exception:
                continue

    # Estratégia 3: JSON-LD / dados estruturados na página
    if not description:
        try:
            scripts = page.locator('script[type="application/ld+json"]').all()
            for script in scripts:
                raw = script.inner_text(timeout=2000)
                data = json.loads(raw)
                caption = data.get("caption") or data.get("description") or ""
                if caption:
                    description = caption
                    break
        except Exception:
            pass

    return description.strip()


# ── Main ─────────────────────────────────────────────────────────────────────

def parse_args():
    parser = argparse.ArgumentParser(
        description="Instagram Reels Crawler — captura descrições de reels e salva em .txt",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "profile_url",
        help="URL do perfil ou username do Instagram. "
             "Ex: https://www.instagram.com/fulano/  ou apenas  fulano"
    )
    parser.add_argument(
        "--max-reels", type=int, default=DEFAULT_MAX_REELS,
        help=f"Quantidade máxima de reels (padrão: {DEFAULT_MAX_REELS})"
    )
    parser.add_argument(
        "--output", default=DEFAULT_OUTPUT,
        help=f"Pasta de saída (padrão: {DEFAULT_OUTPUT})"
    )
    parser.add_argument(
        "--headless", action="store_true",
        help="Executa sem abrir janela do browser"
    )
    return parser.parse_args()


def main():
    args = parse_args()
    username, reels_url = parse_profile_url(args.profile_url)
    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 60)
    print("  INSTAGRAM REELS CRAWLER")
    print("=" * 60)
    print(f"  Usuário  : @{username}")
    print(f"  URL      : {reels_url}")
    print(f"  Reels    : até {args.max_reels}")
    print(f"  Saída    : {output_dir.resolve()}")
    print(f"  Headless : {args.headless}")
    print(f"  Sessão   : {PROFILE_DIR}")
    print("=" * 60)

    # Verifica se há sessão salva
    profile_path = Path(PROFILE_DIR)
    if not profile_path.exists() or not any(profile_path.iterdir()):
        print("\n⚠️  ATENÇÃO: Nenhuma sessão encontrada!")
        print("   Execute primeiro: .venv\\Scripts\\python login.py")
        sys.exit(1)

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=PROFILE_DIR,
            headless=args.headless,
            args=[
                "--disable-blink-features=AutomationControlled",
            ],
            viewport={"width": 1280, "height": 900},
            locale="pt-BR",
        )

        page = context.new_page()

        # ── Etapa 1: coletar links ───────────────────────────────────────────
        reel_links = collect_reel_links(page, reels_url, args.max_reels)

        if not reel_links:
            print("\n❌ Nenhum reel encontrado. Verifique se está autenticado.")
            context.close()
            sys.exit(1)

        # ── Etapa 2: extrair descrições ──────────────────────────────────────
        print(f"\n📝 Extraindo descrições de {len(reel_links)} reels...\n")

        results = []
        for i, url in enumerate(reel_links, start=1):
            print(f"  [{i:03d}/{len(reel_links):03d}] {url}")
            description = extract_description(page, url)

            preview = description[:80].replace("\n", " ") if description else "(sem descrição)"
            print(f"         ↳ {preview}{'...' if len(description) > 80 else ''}")

            filepath = save_reel(output_dir, i, url, description)
            print(f"         💾 Salvo em: {filepath.name}\n")

            results.append({"index": i, "url": url, "description": description, "file": str(filepath)})

            # Pequena pausa entre requests para não sobrecarregar
            if i < len(reel_links):
                time.sleep(1.5)

        context.close()

    # ── Relatório final ──────────────────────────────────────────────────────
    success = sum(1 for r in results if r["description"])
    empty = len(results) - success

    print("=" * 60)
    print("  CONCLUÍDO!")
    print("=" * 60)
    print(f"  ✅ Reels com descrição : {success}")
    print(f"  ⚠️  Reels sem descrição  : {empty}")
    print(f"  📁 Arquivos salvos em  : {output_dir.resolve()}")
    print("=" * 60)

    # Salva um índice geral em JSON
    index_file = output_dir / "_index.json"
    index_file.write_text(
        json.dumps(results, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )
    print(f"\n📋 Índice geral salvo em: {index_file}")


if __name__ == "__main__":
    main()
