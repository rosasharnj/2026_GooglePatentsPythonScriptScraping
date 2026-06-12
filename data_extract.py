import re
from bs4 import BeautifulSoup


# ============================================================
# Clean text
# ============================================================

def clean_text(text: str) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


# ============================================================
# Parse HTML
# ============================================================

def parse_html(html: str) -> BeautifulSoup:
    return BeautifulSoup(html, "html.parser")


# ============================================================
# Extract title
# ============================================================

def extract_title(html: str) -> str:
    soup = parse_html(html)

    meta_title = soup.find("meta", attrs={"name": "DC.title"})
    if meta_title and meta_title.get("content"):
        return clean_text(meta_title["content"])

    h1 = soup.find("h1")
    if h1:
        return clean_text(h1.get_text(" "))

    return ""


# ============================================================
# Extract abstract
# ============================================================

def extract_abstract(html: str) -> str:
    soup = parse_html(html)

    abstract = soup.select_one("section#abstract patent-text")
    if abstract:
        return clean_text(abstract.get_text(" "))

    abstract_section = soup.select_one("section#abstract")
    if abstract_section:
        return clean_text(abstract_section.get_text(" "))

    return ""


# ============================================================
# Extract claims
# ============================================================

def extract_claims(html: str) -> str:
    soup = parse_html(html)

    claims_section = soup.select_one("section#claims")
    if claims_section:
        return clean_text(claims_section.get_text(" "))

    claims = soup.select("div.claim, li.claim, .claim-text")
    if claims:
        return clean_text(" ".join(c.get_text(" ") for c in claims))

    return ""


# ============================================================
# Extract technical description
# ============================================================

def extract_technical_description(html: str) -> str:
    soup = parse_html(html)

    description = soup.select_one("section#description")
    if not description:
        return ""

    text = clean_text(description.get_text(" "))

    # Optional: nur "Technical field" bis "Background/Summary"
    match = re.search(
        r"(technical field|field of the invention)\s*(.*?)(background|summary)",
        text,
        flags=re.IGNORECASE,
    )

    if match:
        return clean_text(match.group(2))

    return text


# ============================================================
# Extract number of citations
# ============================================================

def extract_number_of_citations(html: str) -> str:
    soup = parse_html(html)
    text = soup.get_text(" ")

    match = re.search(r"Patent citations\s*\((\d+)\)", text, flags=re.IGNORECASE)
    if match:
        return match.group(1)

    return ""


# ============================================================
# Extract number of cited by
# ============================================================

def extract_number_of_cited_by(html: str) -> str:
    soup = parse_html(html)
    text = soup.get_text(" ")

    match = re.search(r"Cited by\s*\((\d+)\)", text, flags=re.IGNORECASE)
    if match:
        return match.group(1)

    return ""


# ============================================================
# Normalize integer output
# ============================================================
# Key variables:
# - value: raw extracted string that should represent an integer value
# - normalized_value: cleaned text after whitespace removal via clean_text
# Logical function:
# - This helper validates whether extracted count-like fields really contain
#   integer content and converts them into Python integers for later Excel output.
# Libraries and dependencies:
# - Uses clean_text from this file and Python built-ins only.
# - Called by scrape_serial.py after extract_number_of_citations() and
#   extract_number_of_cited_by() have produced raw text values.
def normalize_integer_output(value: str) -> int | None:
    normalized_value = clean_text(value)
    if normalized_value == "":
        return None
    if re.fullmatch(r"\d+", normalized_value) is None:
        return None
    return int(normalized_value)



# ============================================================
# Extract classifications
# ============================================================
#
# Zweck:
# Extrahiert alle Patentklassifikationen aus dem Google-Patents-HTML.
#
# Vorgehen:
# 1. Zuerst werden gezielt Google-Patents-Strukturen durchsucht,
#    in denen Klassifikationen typischerweise liegen:
#
#       - classification-viewer
#       - classification-tree
#       - concept-mention
#
# 2. Daraus werden CPC-/IPC-artige Codes per Regex extrahiert,
#    z. B.:
#
#       H01M4/62
#       H01M10/054
#       Y02E60/10
#
# 3. Zusätzlich wird als Fallback der gesamte Seitentext durchsucht,
#    falls Google die Struktur leicht verändert.
#
# 4. Die Ergebnisse werden in einem Set gesammelt, um Duplikate
#    automatisch zu entfernen.
#
# Rückgabe:
#
#     list[str]
#
# Beispiel:
#
#     [
#         "H01M4/62",
#         "H01M10/054",
#         "Y02E60/10"
#     ]
#
# ============================================================



def extract_classifications(html: str) -> list[str]:
    soup = parse_html(html)

    classifications = set()

    classification_pattern = re.compile(
        r"\b[A-HY]\d{2}[A-Z]\s*\d+/\d+\b|\b[A-HY]\d{2}[A-Z]\b"
    )

    # 1. Primär: gezielt Klassifikationsbereiche durchsuchen
    classification_selectors = [
        "classification-viewer",
        "classification-tree",
        "concept-mention",
    ]

    for selector in classification_selectors:
        for tag in soup.select(selector):
            tag_text = clean_text(tag.get_text(" "))

            for match in classification_pattern.findall(tag_text):
                classifications.add(clean_text(match))

    # 2. Fallback: gesamten sichtbaren Text durchsuchen
    full_text = clean_text(soup.get_text(" "))

    for match in classification_pattern.findall(full_text):
        classifications.add(clean_text(match))

    return sorted(classifications)



# ============================================================
# Extract patent family IDs
# ============================================================
#
# Zweck:
# Extrahiert alle Patent-IDs, die zur Patentfamilie bzw.
# zu den verwandten Anmeldungen des aktuellen Patents gehören.
#
# Vorgehen:
# 1. Das HTML wird mit BeautifulSoup geparst.
#
# 2. Es werden nur Bereiche untersucht, deren Überschrift
#    auf Patentfamilien bzw. Prioritätsbeziehungen hinweist:
#
#       - Priority and Related Applications
#       - Priority Applications
#       - Applications Claiming Priority
#       - Related Applications
#       - Family Applications
#
#    Dadurch werden Patentzitate (citations),
#    ähnliche Dokumente (similar documents) und andere
#    Patentlisten ausgeschlossen.
#
# 3. Innerhalb dieser Bereiche werden HTML-Elemente mit
#    dem Attribut "data-result" durchsucht.
#
# 4. Aus Einträgen der Form
#
#       patent/CN117117197B/en
#
#    wird die eigentliche Patent-ID
#
#       CN117117197B
#
#    extrahiert.
#
# 5. Die Patent-ID wird zusätzlich mittels Regex validiert,
#    damit nur echte Patentnummern übernommen werden.
#
# 6. Die IDs werden als Set gesammelt, um Duplikate
#    automatisch zu entfernen.
#
# Rückgabe:
#
#     list[str]
#
# Beispiel:
#
#     [
#         "CN117117197B",
#         "CN115487971A",
#         "WO2022212345A1",
#         "EP4289123A1"
#     ]
#
# Die Größe der Patentfamilie ergibt sich anschließend aus:
#
#     len(family_ids)
#
# ============================================================

def extract_patent_family_ids(html: str) -> list[str]:

    soup = parse_html(html)

    family_ids = set()

    patent_id_pattern = re.compile(
        r"^[A-Z]{2}\d+[A-Z]?\d?$"
    )

    family_section_keywords = [
        "Priority and Related Applications",
        "Priority Applications",
        "Applications Claiming Priority",
        "Related Applications",
        "Family Applications",
    ]

    for heading in soup.find_all(["h2", "h3", "h4"]):

        heading_text = clean_text(
            heading.get_text(" ")
        )

        if not any(
            keyword.lower() in heading_text.lower()
            for keyword in family_section_keywords
        ):
            continue

        current = heading.find_next_sibling()

        while current:

            if current.name in ["h2", "h3", "h4"]:
                break

            for tag in current.find_all(
                attrs={"data-result": True}
            ):

                data_result = tag.get(
                    "data-result", ""
                )

                match = re.search(
                    r"patent/([^/]+)/?",
                    data_result
                )

                if match:

                    patent_id = (
                        match.group(1).strip()
                    )

                    if patent_id_pattern.match(
                        patent_id
                    ):
                        family_ids.add(
                            patent_id
                        )

            current = current.find_next_sibling()

    return sorted(family_ids)


# ============================================================
# Extract trans national indicator
# ============================================================
# Key variables:
# - family_ids: list of extracted patent family identifiers from the same record
# - country_code_matches: set of matched country prefixes from national filings
# - qualifying_country_codes: national country prefixes that count toward the
#   "at least three countries" rule for the trans_national decision
# Logical function:
# - This helper derives the boolean trans_national field from already extracted
#   family_ids using the agreed OR logic:
#   1. any family ID contains "WO"
#   2. any family ID contains "EP"
#   3. at least three distinct IDs belong to the qualifying national code group
# Libraries and dependencies:
# - Uses Python built-ins and regular expressions only.
# - Intended to be called from scrape_serial.py after
#   extract_patent_family_ids() has returned the family_ids list.
def extract_trans_national(family_ids: list[str]) -> bool:
    qualifying_country_codes = {"JP", "US", "DE", "CN", "KR", "IN", "GB", "RU"}

    for family_id in family_ids:
        if "WO" in family_id:
            return True
        if "EP" in family_id:
            return True

    country_code_matches = set()
    for family_id in family_ids:
        country_code_match = re.match(r"^([A-Z]{2})", family_id)
        if country_code_match is None:
            continue

        country_code = country_code_match.group(1)
        if country_code in qualifying_country_codes:
            country_code_matches.add(country_code)

    return len(country_code_matches) >= 3
