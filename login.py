"""
login.py — Autenticação interativa no Instagram

Execute UMA VEZ para salvar a sessão autenticada.
Após o login, feche o browser manualmente (ou pressione Enter no terminal).
A sessão fica salva em .playwright-profile/Default e é reutilizada pelo crawler.

Uso:
    .venv\\Scripts\\python login.py
"""

from playwright.sync_api import sync_playwright
from pathlib import Path

PROFILE_DIR = str(Path(__file__).parent / ".playwright-profile")
INSTAGRAM_URL = "https://www.instagram.com/"


def main():
    print("=" * 60)
    print("  LOGIN INTERATIVO NO INSTAGRAM")
    print("=" * 60)
    print(f"\n📁 Sessão será salva em: {PROFILE_DIR}")
    print("\n⚠️  Instruções:")
    print("   1. Um browser será aberto")
    print("   2. Faça login no Instagram normalmente")
    print("   3. Após o login, volte aqui e pressione ENTER")
    print("   4. A sessão será salva automaticamente\n")

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=PROFILE_DIR,
            headless=False,
            args=[
                "--disable-blink-features=AutomationControlled",
            ],
            viewport={"width": 1280, "height": 800},
            locale="pt-BR",
        )

        page = context.new_page()
        page.goto(INSTAGRAM_URL, wait_until="domcontentloaded")

        print("🌐 Browser aberto. Faça o login no Instagram...")
        input("\n✅ Após o login, pressione ENTER para salvar a sessão e fechar: ")

        # Salva cookies/storage explicitamente
        context.storage_state(path=str(Path(PROFILE_DIR) / "storage_state.json"))
        context.close()

    print("\n✅ Sessão salva com sucesso! Agora você pode executar o crawler.")
    print("   .venv\\Scripts\\python crawler.py --max-reels 10\n")


if __name__ == "__main__":
    main()
