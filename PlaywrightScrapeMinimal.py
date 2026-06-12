from playwright.sync_api import sync_playwright

# ==========================================
# Pfad zur Ausgabedatei
# ==========================================
OUTPUT_FILE = r"C:\Users\nec\Fraunhofer\NEC-Data - Programming\2025_AI_Patentanalyse\patent_page_source_body.txt"


def save_html_to_txt():
    # URL vom Benutzer abfragen
    url = input("Bitte gib die vollständige URL ein: ")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()

        try:
            print(f"\nLade Inhalte von {url} ...")

            page.goto(url, wait_until="networkidle")

            # Gesamten HTML-Quelltext holen
            html_content = page.content()
            # Oder nur den Body
            # html_content = page.inner_text("body")

            # In TXT-Datei speichern
            with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
                f.write(html_content)

            print(f"\nHTML erfolgreich gespeichert:")
            print(OUTPUT_FILE)

        except Exception as e:
            print(f"Ein Fehler ist aufgetreten: {e}")

        finally:
            browser.close()


if __name__ == "__main__":
    save_html_to_txt()