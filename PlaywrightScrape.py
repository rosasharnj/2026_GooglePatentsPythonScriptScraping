import sys
import io
from playwright.sync_api import sync_playwright

# Diese Zeile direkt an den Anfang der Funktion oder oben ins Skript setzen:
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

def scrape_for_vba():
    # 1. Prüfen, ob eine URL übergeben wurde
    # sys.argv[0] ist der Name des Skripts, sys.argv[1] ist das erste Argument
    if len(sys.argv) < 2:
        print("Fehler: Keine URL übergeben.")
        sys.exit(1)

    url = sys.argv[1]
    # print("Hallo, kommt was zurück.")

    with sync_playwright() as p:
        try:
            # Browser starten
            browser = p.chromium.launch(headless=True)
            page = browser.new_page()

            # Webseite aufrufen
            page.goto(url, wait_until="networkidle", timeout=25000)

            # Nur den Text des Body-Tags extrahieren
            # .inner_text() ist ideal, da es nur den sichtbaren Text liefert
            result_text = page.inner_text("body")

            # 2. Das Ergebnis an die Standardausgabe (stdout) senden.
            # Das ist der Kanal, den VBA später ausliest.
            if len(result_text) > 0:
                print(result_text.encode('utf-8', errors='replace').decode('utf-8'))
            else:
                print("Kein Webresultat erhalten")

            browser.close()

        except Exception as e:
            print(f"Fehler beim Scraping: {str(e)}")
            sys.exit(1)

if __name__ == "__main__":
    scrape_for_vba()