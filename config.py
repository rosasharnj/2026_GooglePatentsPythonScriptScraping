"""
config.py

Zentrale Konfigurationsdatei für das Scraping aus Excel, über Python / Playwright, in Excel

In dieser Datei werden alle Pfade, Worksheet-Namen, Spaltennamen,
und einstellbaren Parameter definiert.
"""

from pathlib import Path
from datetime import datetime


# ============================================================
# 1. PROJEKT- UND DATEIPFADE
# ============================================================

# Basisverzeichnis des Python Projekts
BASE_DIR = Path(__file__).resolve().parent

# Verzeichnis des Patentprojekts, Ablageort der Excel Daten
PROJECT_DIR = Path(
    r"C:\Users\nec\Fraunhofer\ISI.Batteries - 04_Vorträge eingeladen\73_AABC 2026\CATL"
)

# Eingabe-Exceldatei
INPUT_EXCEL_PATH = PROJECT_DIR / f"CATL_H01M_2024-20260612-034021.xlsx"

# Ausgabe-Exceldatei
OUTPUT_EXCEL_PATH = PROJECT_DIR / f"CATL_H01M_2024-20260612-034021.xlsx"

# Fehlerprotokoll
ERROR_LOG_PATH = PROJECT_DIR / f"error_log_{datetime.now():%Y%m%d_%H%M}"

# Ausführungsprotokoll
RUN_LOG_PATH = PROJECT_DIR / f"scraping_run_log_{datetime.now():%Y%m%d_%H%M}.txt"

# ============================================================
# 2. EXCEL-KONFIGURATION
# ============================================================
# Zeilen in Excel werden ab 1 gezählt.

# Relevantes Worksheet
WORKSHEET_NAME = "2024-20260612"

# Anzahl Header-Zeilen in Excel
HEADER_ROW = 3

# Zeilennummer mit Spaltenbeschriftungen
TITLE_ROW = 3

# Erste Datenzeile (None = ab erster Zeile nach Header, alles kleiner HEADER_ROW + 1 = ab erster Zeile nach Header)
START_ROW = 4

# Maximale Anzahl Zeilen für Testläufe (None = alle Zeilen), gezählt ab START_ROW
MAX_ROWS = None
# Ansonsten: MAX_ROWS = None setzen

# Name der Eingabespalte mit der URL
INPUT_URL_COLUMN = "Result_link"

# Name der Ausgabespalten in Excel
OUTPUT_ABSTRACT_COLUMN = "Abstract"
OUTPUT_TITLE_COLUMN = "Title_extract"
OUTPUT_CLAIMS_COLUMN = "Claims"
OUTPUT_TECH_FIELD_COLUMN = "Technical_Field"
OUTPUT_FAM_SIZE_COLUMN = "Family_Size"
OUTPUT_TRANS_NAT_COLUMN = "Trans_National"
OUTPUT_FAM_IDS_COLUMN = "Family_IDs"
OUTPUT_PAT_CLASS_COLUMN = "Patent_Classifications"
OUTPUT_N_CITATIONS_COLUMN = "Number_of_Citations"
OUTPUT_N_CITED_BY_COLUMN = "Number_of_Cited_by"
OUTPUT_COMMENT_COLUMN = "Scrape_Result"

# ============================================================
# 3. Scraping Optionen
# ============================================================

# Serielles Scraping der Patentdaten (1) oder paralleles scraping (2)
SCRAPING_MODE = 2

# Timeout für scrape Versuch in Sekunden
SCRAPING_TIME_OUT = 30

# Anzahl retries bei timeout, 0 bedeutet nur der initiale Versuch
N_RETRIES = 1

# Anzahl der maximal parallel laufenden scrapes. Hat keine Bedeutung wenn SCRAPING_MODE = 1
MAX_PARALLEL = 3

# Rohdaten aus Playwright werden zunaechst immer im Master-Array abgelegt.
# Diese Schalter steuern, ob die Rohdaten nach der Extraktion im Datensatz erhalten bleiben.
KEEP_RAW_HTML_AFTER_EXTRACTION = False
KEEP_RAW_TEXT_AFTER_EXTRACTION = False

# Welche Parameter sollen gescraped werden?
SCRAPE_ABSTRACT = True
SCRAPE_TITLE = True
SCRAPE_CLAIMS = True
SCRAPE_TECH_FIELD = True
SCRAPE_CLASSIFICATIONS = True
SCRAPE_FAM_SIZE = True
SCRAPE_FAM_IDS = True
SCRAPE_TRANS_NAT = True
SCRAPE_N_CITATIONS = True
SCRAPE_N_CITED_BY = True

# ============================================================
# 4. LOGGING UND FEHLERBEHANDLUNG
# ============================================================

# Fehlerdatei bei jedem Lauf neu schreiben.
OVERWRITE_ERROR_LOG_ON_RUN = True

# Zusätzlich Warnungen protokollieren.
LOG_WARNINGS = True

# Zusätzlich Debug-Informationen protokollieren.
LOG_DEBUG_INFO = False


# ============================================================
# 5. AUSGABEOPTIONEN
# ============================================================

# Bestehende Ausgabespalten überschreiben. 
# Falls False, so werden nur Excel-Zeilen für das Scraping berücksichtigt, die noch keine Scrape Infos enthalten
OVERWRITE_EXISTING_OUTPUT_COLUMNS = False

# Original-Excelstruktur möglichst erhalten.
PRESERVE_EXCEL_FORMATTING = True

# Zusätzlich separates Ausführungsprotokoll erzeugen.
CREATE_REVIEW_FILE = True
