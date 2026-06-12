# Python Patent Scraping

This project extracts selected patent information from Google Patents pages with Playwright.
The input is an Excel file that contains patent result URLs. The script reads the URLs,
deduplicates them, scrapes the corresponding patent pages, extracts configured patent
fields, and writes the results back to Excel.

## Purpose

The project is designed for structured patent data enrichment from Google Patents.
It focuses on:

- reading patent URLs from Excel
- scraping the patent page content with Playwright
- extracting selected patent fields from the HTML
- writing the extracted values back into the Excel sheet
- logging the execution mode, runtime, and scraping counts

## Pipeline

The high-level pipeline is:

1. `main.py` starts the pipeline and measures total runtime.
2. `excel_io.py` reads the Excel sheet and builds the `master_array`.
3. URLs are validated and duplicate URLs are skipped during array creation.
4. Depending on `SCRAPING_MODE`, either `scrape_serial.py` or `scrape_parallel.py` processes the `master_array`.
5. Playwright loads the patent pages and stores `raw_html` and `raw_text` temporarily in each record.
6. `data_extract.py` extracts the configured patent fields from the HTML.
7. Optional cleanup removes raw page content from the records after extraction.
8. `excel_io.py` writes the extracted values and the scrape status back to Excel.
9. `main.py` writes a run log to `RUN_LOG_PATH`.

## Core Data Structure

The central data structure is the `master_array` defined in `main.py`.
It is a list of records. Each record represents one unique patent URL and stores:

- Excel row reference
- URL and normalized URL key
- scrape status and error text
- optional raw page content
- extracted patent fields such as abstract, title, claims, classifications, family IDs, and citation counts

## File Overview

### `main.py`

Entry point of the pipeline.
Responsibilities:

- start the pipeline
- choose scraping mode from `config.py`
- call Excel read and write functions
- write the run log
- print pipeline progress to the terminal

### `config.py`

Central configuration file.
Contains:

- Excel paths and worksheet settings
- scrape mode and timeout settings
- field selection flags
- raw content retention flags
- output column names
- run log path

### `excel_io.py`

Handles Excel import and export.
Responsibilities:

- read URLs from Excel
- determine the effective data range
- validate URLs
- skip duplicate URLs
- skip already processed rows when configured
- write extracted values back to Excel
- write `scrape_status` and error information into the comment column

### `scrape_serial.py`

Serial Playwright processing.
Responsibilities:

- load pages one by one
- store raw page content in the current record
- extract patent fields via `data_extract.py`
- apply retry and timeout logic
- clean raw content after extraction depending on config

### `scrape_parallel.py`

Parallel Playwright processing with `asyncio`.
Responsibilities:

- process multiple records concurrently
- enforce `MAX_PARALLEL` with `asyncio.Semaphore`
- reuse the extraction logic from `scrape_serial.py`
- report progress based on completed scrapes

### `data_extract.py`

HTML extraction logic.
Responsibilities:

- parse Google Patents HTML
- extract configured patent fields
- normalize count fields to integers
- derive the `trans_national` flag from family IDs

### `PlaywrightScrapeMinimal.py`

Minimal standalone example for testing a Playwright page load and writing page content to disk.
This file is useful as a reference or debugging helper, but it is not part of the main pipeline.

## Scraping Modes

`SCRAPING_MODE` in `config.py` controls how URLs are processed:

- `1`: serial processing via `scrape_serial.py`
- `2`: parallel processing via `scrape_parallel.py`

Both modes operate on the same `master_array` structure.

## External Dependencies

The active pipeline uses these packages:

- `playwright`
- `beautifulsoup4`
- `openpyxl`

After installing `playwright`, the browser binaries must also be installed separately, for example:

```powershell
playwright install
```

## Output

The pipeline produces:

- updated Excel output at `OUTPUT_EXCEL_PATH`
- run log text file at `RUN_LOG_PATH`
- terminal progress output during execution
