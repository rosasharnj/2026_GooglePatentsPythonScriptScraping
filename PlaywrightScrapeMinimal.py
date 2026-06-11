from playwright.sync_api import sync_playwright

def scrape_simple_text():
    # 1. URL vom Benutzer abfragen
    url = input("Bitte gib die vollständige URL ein (z.B. https://example.com): ")

    # 2. Playwright Prozess starten
    with sync_playwright() as p:
        # Browser im "headless" Modus starten (man sieht kein Fenster)
        # Wir nutzen Chromium, die Engine hinter Google Chrome
        browser = p.chromium.launch(headless=True)

        # Einen neuen Tab (Page) öffnen
        page = browser.new_page()

        try:
            print(f"\nLade Inhalte von {url}...\n")

            # 3. Die Webseite aufrufen
            # wait_until="networkidle" wartet, bis keine Netzwerkaktivität mehr stattfindet
            page.goto(url, wait_until="networkidle")

            # 4. Den Text extrahieren
            # Wir greifen auf den "body" zu und lassen uns nur den sichtbaren Text geben.
            # Tags wie <script>, <style> oder HTML-Klammern werden ignoriert.
            seiten_text = page.inner_text("body")

            # 5. Ergebnis ausgeben
            print("-" * 30)
            print("EXTRAHIERTER TEXT:")
            print("-" * 30)
            print(seiten_text)
            print("-" * 30)

        except Exception as e:
            print(f"Ein Fehler ist aufgetreten: {e}")

        # 6. Browser sauber schließen
        browser.close()


if __name__ == "__main__":
    scrape_simple_text()