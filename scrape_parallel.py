"""
scrape_parallel.py

Parallelisierter Abruf von Patentseiten mit Playwright ueber asyncio.
Dieses Modul verwendet dieselbe Datensatzstruktur wie scrape_serial.py und
greift fuer gemeinsam verwendete Extraktions- und Cleanup-Schritte direkt auf
die dort definierten Hilfsfunktionen zu.
"""

from __future__ import annotations

import asyncio
from typing import Any, Dict, List, Tuple

from playwright.async_api import TimeoutError as PlaywrightTimeoutError
from playwright.async_api import async_playwright

import config
from scrape_serial import _extract_fields_from_record
from scrape_serial import _store_raw_page_content


# ============================================================
# Typen und Wiederverwendung serieller Hilfsfunktionen
# ============================================================
# Zentrale Variablen:
# - MasterRecord: beschreibt einen Datensatz aus dem zentralen Master-Array
# - _store_raw_page_content: gemeinsame Hilfsfunktion aus scrape_serial.py zum
#   Ablegen von raw_html und raw_text im Datensatz
# - _extract_fields_from_record: gemeinsame Hilfsfunktion aus scrape_serial.py
#   fuer die Feldextraktion und das optionale Leeren der Rohdaten
# Logische Funktion:
# - Dieser Block stellt sicher, dass parallel und seriell dieselbe
#   Datenstruktur und dieselbe Extraktionslogik verwenden.
# Abhaengigkeiten:
# - scrape_serial.py liefert die gemeinsam genutzten Datensatz-Helfer.
# - config.py liefert Timeout und MAX_PARALLEL.
MasterRecord = Dict[str, Any]


# ============================================================
# Asynchronen Seiteninhalt fuer einen Datensatz laden
# ============================================================
# Zentrale Variablen:
# - page: einzelne Playwright-Seite des aktuellen Workers
# - url: Zieladresse des aktuellen Patentdatensatzes
# - timeout_ms: aus config.SCRAPING_TIME_OUT abgeleiteter Timeout in Millisekunden
# - html_content / body_text: Rohdaten, die spaeter im Datensatz abgelegt werden
# Logische Funktion:
# - Diese Funktion kapselt genau einen asynchronen Seitenabruf und liefert
#   sowohl den HTML-Quelltext als auch den sichtbaren Body-Text zurueck.
# Abhaengigkeiten:
# - playwright.async_api page.goto, page.content und page.inner_text.
async def _fetch_page_content_async(page, url: str) -> Tuple[str, str]:
    """
    Laedt eine URL asynchron mit Playwright und liefert HTML sowie sichtbaren Body-Text.
    """
    timeout_ms = config.SCRAPING_TIME_OUT * 1000
    await page.goto(url, wait_until="networkidle", timeout=timeout_ms)
    html_content = await page.content()
    body_text = await page.inner_text("body")
    return html_content, body_text


# ============================================================
# Worker-Funktion fuer genau einen Datensatz
# ============================================================
# Zentrale Variablen:
# - record: aktueller Datensatz aus dem Master-Array, der von diesem Worker exklusiv bearbeitet wird
# - browser: gemeinsam genutzte Browserinstanz fuer alle Worker des aktuellen Laufs
# - semaphore: begrenzt, wie viele Worker gleichzeitig den eigentlichen Abrufblock betreten duerfen
# - max_attempts: Anzahl aller Abrufversuche pro URL inklusive Retries
# Logische Funktion:
# - Ein Worker ist die kleinste parallele Arbeitseinheit und bearbeitet genau einen Datensatz.
# - Der Block `async with semaphore` ist die technische Begrenzung fuer MAX_PARALLEL:
#   Nur Worker innerhalb dieses Blocks zaehlen als gleichzeitig aktive Scrapes.
# - Jeder Worker oeffnet seine eigene Seite, laedt HTML und Body-Text, schreibt diese
#   in denselben Datensatz zurueck, extrahiert die Patentfelder und setzt Status/Error.
# Abhaengigkeiten:
# - _fetch_page_content_async fuer den asynchronen Abruf.
# - _store_raw_page_content und _extract_fields_from_record aus scrape_serial.py
#   fuer gemeinsame Speicher- und Extraktionslogik.
async def _scrape_record_worker(
    record: MasterRecord,
    browser,
    semaphore: asyncio.Semaphore,
) -> tuple[MasterRecord, bool]:
    """
    Bearbeitet genau einen Datensatz parallel als eigener Worker.
    """
    url = record.get("url", "")
    max_attempts = config.N_RETRIES + 1

    async with semaphore:
        page = await browser.new_page()

        try:
            for attempt_number in range(1, max_attempts + 1):
                try:
                    raw_html, raw_text = await _fetch_page_content_async(page, url)
                    _store_raw_page_content(record, raw_html, raw_text)
                    _extract_fields_from_record(record)
                    record["error"] = None
                    return record, True

                except PlaywrightTimeoutError:
                    record["scrape_status"] = "timeout"
                    record["error"] = (
                        f"Timeout while loading URL. Attempt {attempt_number} of {max_attempts}."
                    )

                except Exception as exc:
                    record["scrape_status"] = "scrape_error"
                    record["error"] = (
                        f"Error while loading URL. Attempt {attempt_number} of {max_attempts}: {exc}"
                    )

            return record, False

        finally:
            await page.close()


# ============================================================
# Asynchrone Orchestrierung des parallelen Scrapings
# ============================================================
# Zentrale Variablen:
# - master_array: Liste aller eindeutigen URL-Datensaetze des aktuellen Laufs
# - semaphore: zaehlt freie Parallel-Slots und erzwingt config.MAX_PARALLEL
# - tasks: alle eingeplanten Worker-Aufgaben fuer die Datensaetze im Master-Array
# - completed_scrape_count: Anzahl der bereits fertiggestellten Worker fuer die Terminal-Ausgabe
# Logische Funktion:
# - Diese Funktion plant fuer jeden Datensatz einen Worker ein.
# - Durch `asyncio.as_completed(tasks)` wird der Fortschritt in der Reihenfolge
#   der Fertigstellung beobachtet, nicht in der Reihenfolge der Datensaetze.
# - Genau dadurch ist eine Ausgabe wie "5 von 10 scrapes abgeschlossen" moeglich,
#   ohne dass die konkrete Datensatz-Reihenfolge noch relevant ist.
# Abhaengigkeiten:
# - async_playwright startet den Browser im asynchronen Modus.
# - _scrape_record_worker uebernimmt die eigentliche Arbeit pro Datensatz.
async def _run_parallel_scraping(master_array: List[MasterRecord]) -> Tuple[List[MasterRecord], Dict[str, int]]:
    """
    Fuehrt das parallele Scraping asynchron fuer das komplette Master-Array aus.
    """
    scrape_stats = {
        "records_total": len(master_array),
        "playwright_successful_returns": 0,
        "records_loaded": 0,
        "records_failed": 0,
    }

    if len(master_array) == 0:
        return master_array, scrape_stats

    semaphore = asyncio.Semaphore(config.MAX_PARALLEL)

    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=True)

        try:
            tasks = [
                asyncio.create_task(_scrape_record_worker(record, browser, semaphore))
                for record in master_array
            ]

            completed_scrape_count = 0
            for finished_task in asyncio.as_completed(tasks):
                record, playwright_return_success = await finished_task
                completed_scrape_count += 1

                print(
                    f"{completed_scrape_count} von {scrape_stats['records_total']} scrapes abgeschlossen."
                )

                if playwright_return_success is True:
                    scrape_stats["playwright_successful_returns"] += 1

                if record.get("scrape_status") == "extracted":
                    scrape_stats["records_loaded"] += 1
                else:
                    scrape_stats["records_failed"] += 1

        finally:
            await browser.close()

    return master_array, scrape_stats


# ============================================================
# Synchroner Einstiegspunkt fuer main.py
# ============================================================
# Zentrale Variablen:
# - master_array: gemeinsame Datenstruktur, die von main.py uebergeben und nach
#   dem parallelen Lauf wieder an main.py zurueckgegeben wird
# - scrape_stats: Rueckgabestatistik analog zur seriellen Implementierung
# Logische Funktion:
# - Dieser Block kapselt `asyncio.run(...)`, damit main.py fuer seriell und
#   parallel dieselbe synchrone Schnittstelle verwenden kann.
# Abhaengigkeiten:
# - _run_parallel_scraping ist die eigentliche asynchrone Orchestrierung.
def scrape_master_array_parallel(master_array: List[MasterRecord]) -> Tuple[List[MasterRecord], Dict[str, int]]:
    """
    Synchroner Wrapper, damit main.py das parallele Scraping wie eine normale Funktion aufrufen kann.
    """
    return asyncio.run(_run_parallel_scraping(master_array))
