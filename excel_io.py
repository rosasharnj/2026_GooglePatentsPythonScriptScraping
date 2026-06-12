"""
excel_io.py

Dieses Modul liest Patent-URLs aus Excel, baut daraus das Master-Array auf,
erkennt Dubletten und schreibt die Scrape-Ergebnisse wieder zurück in die
gleiche Excel-Struktur.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Tuple
from urllib.parse import urlparse

from openpyxl import load_workbook

import config


# ============================================================
# Importe, Typen und Feldzuordnung
# ============================================================
# Zentrale Variablen:
# - MasterRecord: beschreibt einen Datensatz im Master-Array als Dict
# - FIELD_TO_COLUMN_MAP: verbindet interne Ergebnisfelder mit Excel-Spaltennamen aus config.py
# - FIELD_TO_FLAG_MAP: steuert, welche Felder überhaupt geschrieben werden sollen
# Logische Funktion:
# - Diese Block definiert die gemeinsame Daten-Schnittstelle zwischen Excel, Scraping und Rückschreiben.
# Abhängigkeiten:
# - openpyxl wird zum Lesen und Schreiben der Arbeitsmappe benötigt.
# - config.py liefert alle Pfade, Sheet-Namen, Header-Positionen und Spaltennamen.
MasterRecord = Dict[str, Any]

FIELD_TO_COLUMN_MAP = {
    "abstract": config.OUTPUT_ABSTRACT_COLUMN,
    "title": config.OUTPUT_TITLE_COLUMN,
    "claims": config.OUTPUT_CLAIMS_COLUMN,
    "technical_field": config.OUTPUT_TECH_FIELD_COLUMN,
    "classifications": config.OUTPUT_PAT_CLASS_COLUMN,
    "family_size": config.OUTPUT_FAM_SIZE_COLUMN,
    "family_ids": config.OUTPUT_FAM_IDS_COLUMN,
    "trans_national": config.OUTPUT_TRANS_NAT_COLUMN,
    "number_of_citations": config.OUTPUT_N_CITATIONS_COLUMN,
    "number_of_cited_by": config.OUTPUT_N_CITED_BY_COLUMN,
}

FIELD_TO_FLAG_MAP = {
    "abstract": config.SCRAPE_ABSTRACT,
    "title": config.SCRAPE_TITLE,
    "claims": config.SCRAPE_CLAIMS,
    "technical_field": config.SCRAPE_TECH_FIELD,
    "classifications": getattr(config, "SCRAPE_CLASSIFICATIONS", False),
    "family_size": config.SCRAPE_FAM_SIZE,
    "family_ids": getattr(config, "SCRAPE_FAM_IDS", False),
    "trans_national": config.SCRAPE_TRANS_NAT,
    "number_of_citations": config.SCRAPE_N_CITATIONS,
    "number_of_cited_by": config.SCRAPE_N_CITED_BY,
}


# ============================================================
# Hilfsfunktionen für Validierung, Normalisierung und Zellzugriff
# ============================================================
# Zentrale Variablen:
# - value: wird als Zellinhalt oder URL verarbeitet
# - header_map: Ordnet Spaltenüberschriften den Spaltenindizes zu
# - last_row: bestimmt die letzte tatsächlich gefüllte Excel-Zeile
# - master_array: wird für lineare Suche nach bereits vorhandenen URLs verwendet
# Logische Funktion:
# - Diese Funktionen prüfen URL-Werte, finden die relevanten Excel-Spalten und
#   ermitteln die reale Datensatzgrenze ohne leere Endzeilen mitzunehmen.
# - Zusätzlich wird über lineare Suche geprüft, ob eine URL bereits im Master-Array existiert.
# Abhängigkeiten:
# - Standardbibliothek urllib.parse für die URL-Prüfung.
# - openpyxl-Arbeitsblätter für Zugriff auf Header und Zellen.
def _normalize_text(value: Any) -> str:
    """Wandelt Zellwerte in einen bereinigten String um."""
    if value is None:
        return ""
    return str(value).strip()


def is_url(value: Any) -> bool:
    """
    Prüft konservativ, ob ein Zellwert wie eine HTTP/HTTPS-URL aussieht.

    Es wird nur ein gültiges Schema mit Netzlokal erwartet, damit keine
    zufälligen Zellinhalte als URL interpretiert werden.
    """
    text = _normalize_text(value)
    if not text:
        return False

    parsed = urlparse(text)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def normalize_url(value: Any) -> str:
    """
    Erzeugt einen stabilen Schlüssel für Dublettenprüfung und Matching.

    Der Schlüssel ist bewusst konservativ:
    - führende und nachgestellte Leerzeichen werden entfernt
    - Schema und Host werden vereinheitlicht
    - der restliche URL-Pfad bleibt erhalten
    """
    text = _normalize_text(value)
    if not text:
        return ""

    parsed = urlparse(text)
    if not parsed.scheme or not parsed.netloc:
        return text.rstrip("/")

    scheme = parsed.scheme.lower()
    netloc = parsed.netloc.lower()
    path = parsed.path.rstrip("/")
    normalized = parsed._replace(scheme=scheme, netloc=netloc, path=path)
    return normalized.geturl()


def _build_header_map(sheet) -> Dict[str, int]:
    """
    Baut aus der Header-Zeile ein Mapping Name -> Spaltenindex.

    `TITLE_ROW` aus config.py bestimmt, welche Zeile als Spaltenüberschrift
    gelesen wird.
    """
    header_map: Dict[str, int] = {}
    for cell in sheet[config.TITLE_ROW]:
        header_name = _normalize_text(cell.value)
        if header_name:
            header_map[header_name] = cell.column
    return header_map


def _find_last_filled_row(sheet, start_row: int) -> int:
    """
    Findet die letzte tatsächlich gefüllte Zeile im Sheet.

    Dadurch werden leere Zeilen am Ende der Tabelle nicht mit eingelesen.
    Als gefüllt zählt eine Zeile, wenn mindestens eine Zelle einen Wert hat.
    """
    for row_idx in range(sheet.max_row, start_row - 1, -1):
        row_values = next(
            sheet.iter_rows(
                min_row=row_idx,
                max_row=row_idx,
                values_only=True,
            )
        )
        if any(_normalize_text(value) for value in row_values):
            return row_idx
    return start_row - 1


def _create_master_record(excel_row: int, url_value: Any) -> MasterRecord:
    """
    Erstellt einen einheitlichen Datensatz für das Master-Array.

    Wichtige Felder:
    - excel_row: Referenzzeile für das initiale Einlesen
    - url / url_key: Identifikator für Matching und Dublettenprüfung
    - scrape_status / error: Zustände für Debugging und Logging
    - raw_html / raw_text: optionale Rohdaten aus Playwright für Debugging oder Kontrolle
    - Patentfelder: werden später durch das Scraping befüllt
    """
    url_text = _normalize_text(url_value)
    url_key = normalize_url(url_text)

    return {
        "excel_row": excel_row,
        "url": url_text,
        "url_key": url_key,
        "scrape_status": "pending",
        "error": None,
        "raw_html": None,
        "raw_text": None,
        "abstract": None,
        "title": None,
        "claims": None,
        "technical_field": None,
        "classifications": None,
        "family_size": None,
        "family_ids": None,
        "trans_national": None,
        "number_of_citations": None,
        "number_of_cited_by": None,
    }


def _url_exists_in_master_array(master_array: List[MasterRecord], url_key: str) -> bool:
    """
    Prüft per linearer Suche, ob eine normalisierte URL bereits im Master-Array existiert.

    Diese Funktion setzt bewusst keine zusätzliche Indexstruktur ein, damit die
    gesamte Dublettenlogik ausschließlich über das Master-Array läuft.
    """
    for record in master_array:
        if record.get("url_key") == url_key:
            return True
    return False


def _find_record_by_url_key(master_array: List[MasterRecord], url_key: str) -> MasterRecord | None:
    """
    Sucht per linearer Suche den Datensatz mit passender URL im Master-Array.

    Die Funktion wird beim Rückschreiben verwendet, damit Excel-Zeilen direkt
    gegen die eindeutigen Datensätze im Master-Array gematcht werden können.
    """
    for record in master_array:
        if record.get("url_key") == url_key:
            return record
    return None


# ============================================================
# Vorfilter fuer bereits befuellte Output-Zellen
# ============================================================
# Zentrale Variablen:
# - header_map: ordnet die Excel-Spaltennamen den Spaltenindizes zu
# - excel_row: bezeichnet die aktuell gepruefte Datenzeile im Worksheet
# - required_empty_columns: enthaelt die Output-Spalten, die gemeinsam leer sein muessen
# Logische Funktion:
# - Wenn OVERWRITE_EXISTING_OUTPUT_COLUMNS auf False steht, wird eine Excel-Zeile nur dann
#   in das Master-Array aufgenommen, wenn die relevanten Output-Zellen alle leer sind.
# - Damit wird die Filterlogik bereits beim Einlesen angewendet und nicht erst spaeter.
# Abhaengigkeiten:
# - config.py liefert die Namen der zu pruefenden Output-Spalten.
# - openpyxl wird ueber das uebergebene Worksheet fuer den Zellzugriff verwendet.
def _should_include_row_based_on_output_cells(sheet, header_map: Dict[str, int], excel_row: int) -> bool:
    """
    Prueft, ob eine Excel-Zeile trotz vorhandener Output-Spalten in das Master-Array darf.
    """
    if config.OVERWRITE_EXISTING_OUTPUT_COLUMNS:
        return True

    required_empty_columns = [
        config.OUTPUT_ABSTRACT_COLUMN,
        config.OUTPUT_TITLE_COLUMN,
        config.OUTPUT_FAM_SIZE_COLUMN,
        config.OUTPUT_FAM_IDS_COLUMN,
    ]

    for column_name in required_empty_columns:
        if column_name not in header_map:
            raise KeyError(
                f"Ausgabespalte '{column_name}' wurde in Zeile {config.TITLE_ROW} nicht gefunden."
            )

        column_index = header_map[column_name]
        cell_value = sheet.cell(row=excel_row, column=column_index).value
        if _normalize_text(cell_value):
            return False

    return True


# ============================================================
# Einlesen der Excel-Daten in das Master-Array
# ============================================================
# Zentrale Variablen:
# - master_array: enthält nur eindeutige, gültige URLs als Datensätze
# - read_stats: sammelt Kennzahlen zu gelesenen, verworfenen und übernommenen Excel-Zeilen
# - record: wird pro Excel-Zeile erzeugt und bei Bedarf in das Master-Array übernommen
# - header_map: wird auch fuer die Vorfilterung bereits befuellter Output-Zellen verwendet
# Logische Funktion:
# - Das Sheet wird über config.py geöffnet, die Header-Spalte für URLs wird gesucht
#   und nur bis zur letzten tatsächlich gefüllten Zeile eingelesen.
# - Während des Einlesens werden leere Zellen, ungültige URLs und Dubletten
#   direkt verworfen, sodass nur eindeutige URLs im Master-Array verbleiben.
# - Falls bestehende Output-Zellen nicht überschrieben werden sollen, werden bereits
#   bearbeitete Zeilen schon beim Einlesen ausgeschlossen.
# Abhängigkeiten:
# - config.py liefert Pfade, Sheet-Namen und die Start-/Header-Zeilen.
# - openpyxl lädt die Arbeitsmappe aus INPUT_EXCEL_PATH.
def load_master_array_from_excel() -> Tuple[List[MasterRecord], Dict[str, int]]:
    """
    Liest das Excel-Sheet ein und erzeugt:
    - master_array: nur eindeutige und gültige URLs als Datensätze
    - read_stats: Kennzahlen zum Einlesen, etwa letzte gefüllte Zeile und Anzahl gelesener Datensätze
    """
    input_path = Path(config.INPUT_EXCEL_PATH)
    if not input_path.exists():
        raise FileNotFoundError(f"Excel-Datei nicht gefunden: {input_path}")

    workbook = load_workbook(input_path)
    if config.WORKSHEET_NAME not in workbook.sheetnames:
        raise KeyError(f"Worksheet '{config.WORKSHEET_NAME}' wurde nicht gefunden.")

    sheet = workbook[config.WORKSHEET_NAME]
    header_map = _build_header_map(sheet)

    if config.INPUT_URL_COLUMN not in header_map:
        raise KeyError(
            f"URL-Spalte '{config.INPUT_URL_COLUMN}' wurde in Zeile {config.TITLE_ROW} nicht gefunden."
        )

    url_column_index = header_map[config.INPUT_URL_COLUMN]
    last_filled_row = _find_last_filled_row(sheet, config.START_ROW)
    effective_last_row = last_filled_row
    if config.MAX_ROWS is not None:
        effective_last_row = min(effective_last_row, config.START_ROW + config.MAX_ROWS - 1)

    master_array: List[MasterRecord] = []

    read_stats = {
        "first_data_row": config.START_ROW,
        "last_filled_row": last_filled_row,
        "effective_last_row": effective_last_row,
        "rows_read": 0,
        "rows_added_to_master_array": 0,
        "empty_url_count": 0,
        "invalid_url_count": 0,
        "duplicate_url_count": 0,
        "prefilled_output_skip_count": 0,
    }

    if effective_last_row < config.START_ROW:
        return master_array, read_stats

    for excel_row in range(config.START_ROW, effective_last_row + 1):
        url_value = sheet.cell(row=excel_row, column=url_column_index).value
        record = _create_master_record(excel_row, url_value)
        read_stats["rows_read"] += 1

        if not record["url_key"]:
            read_stats["empty_url_count"] += 1
            continue

        if not is_url(record["url"]):
            read_stats["invalid_url_count"] += 1
            continue

        if _url_exists_in_master_array(master_array, record["url_key"]):
            read_stats["duplicate_url_count"] += 1
            continue

        if not _should_include_row_based_on_output_cells(sheet, header_map, excel_row):
            read_stats["prefilled_output_skip_count"] += 1
            continue

        master_array.append(record)
        read_stats["rows_added_to_master_array"] += 1

    return master_array, read_stats


# ============================================================
# Rückschreiben der Scrape-Ergebnisse in das Excel-Sheet
# ============================================================
# Zentrale Variablen:
# - master_array: enthält die eindeutigen URLs mit den von Scraping und Extraktion befüllten Feldern
# - header_map: dient dem Finden der Zielspalten im Excel-Sheet
# - field_name: bezeichnet das interne Feld im Datensatz
# - excel_url_key: normalisierte URL der aktuell geprüften Excel-Zeile
# Logische Funktion:
# - Das Excel-Sheet wird erneut zeilenweise durchlaufen.
# - Für jede Excel-Zeile wird geprüft, ob ihre URL im Master-Array vorkommt.
# - Nur bei einem Treffer werden die Patentfelder in genau diese Excel-Zeile geschrieben.
# Abhängigkeiten:
# - config.py steuert, welche Felder geschrieben werden und ob bestehende Inhalte
#   überschrieben werden dürfen.
# - openpyxl speichert die aktualisierte Arbeitsmappe als OUTPUT_EXCEL_PATH.
def write_master_array_to_excel(master_array: List[MasterRecord]) -> None:
    """
    Schreibt die Daten aus dem Master-Array zurück in die Excel-Datei.

    Das Matching erfolgt über die URL:
    - Wenn mehrere Zeilen dieselbe URL besitzen, erhalten alle denselben Wert.
    - Nur Felder, die in config.py aktiviert sind, werden geschrieben.
    """
    output_path = Path(config.OUTPUT_EXCEL_PATH)
    input_path = Path(config.INPUT_EXCEL_PATH)

    source_path = output_path if output_path.exists() else input_path
    workbook = load_workbook(source_path)

    if config.WORKSHEET_NAME not in workbook.sheetnames:
        raise KeyError(f"Worksheet '{config.WORKSHEET_NAME}' wurde nicht gefunden.")

    sheet = workbook[config.WORKSHEET_NAME]
    header_map = _build_header_map(sheet)
    if config.INPUT_URL_COLUMN not in header_map:
        raise KeyError(
            f"URL-Spalte '{config.INPUT_URL_COLUMN}' wurde in Zeile {config.TITLE_ROW} nicht gefunden."
        )

    url_column_index = header_map[config.INPUT_URL_COLUMN]
    last_filled_row = _find_last_filled_row(sheet, config.START_ROW)
    effective_last_row = last_filled_row
    if config.MAX_ROWS is not None:
        effective_last_row = min(effective_last_row, config.START_ROW + config.MAX_ROWS - 1)

    for field_name, column_name in FIELD_TO_COLUMN_MAP.items():
        if not FIELD_TO_FLAG_MAP.get(field_name, False):
            continue
        if column_name not in header_map:
            raise KeyError(
                f"Ausgabespalte '{column_name}' wurde in Zeile {config.TITLE_ROW} nicht gefunden."
            )

    comment_column_index = header_map.get(config.OUTPUT_COMMENT_COLUMN)

    for excel_row in range(config.START_ROW, effective_last_row + 1):
        excel_url_value = sheet.cell(row=excel_row, column=url_column_index).value
        excel_url_key = normalize_url(excel_url_value)
        if not excel_url_key:
            continue

        source_record = _find_record_by_url_key(master_array, excel_url_key)
        if source_record is None:
            continue

        for field_name, column_name in FIELD_TO_COLUMN_MAP.items():
            if not FIELD_TO_FLAG_MAP.get(field_name, False):
                continue

            column_index = header_map[column_name]
            cell = sheet.cell(row=excel_row, column=column_index)
            new_value = source_record.get(field_name)

            if not config.OVERWRITE_EXISTING_OUTPUT_COLUMNS and _normalize_text(cell.value):
                continue

            cell.value = new_value

        if comment_column_index:
            comment_parts = [source_record.get("scrape_status", "")]
            if source_record.get("error"):
                comment_parts.append(str(source_record["error"]))
            cell = sheet.cell(row=excel_row, column=comment_column_index)
            cell.value = " | ".join(part for part in comment_parts if part)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(output_path)
