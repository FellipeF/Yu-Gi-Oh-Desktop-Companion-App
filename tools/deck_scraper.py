import argparse
import json
import re
import requests

from bs4 import BeautifulSoup, Tag

API_URL = "https://yugioh.fandom.com/api.php"

Decks = dict[str, list[tuple[str, int]]]

def fetch_page(page: str) -> str:
    params = {
        "action": "parse",
        "page": page,
        "prop": "text",
        "format": "json",
        "formatversion": 2,
    }

    response = requests.get(API_URL, params=params, timeout=30)
    response.raise_for_status()
    payload = response.json()

    if "error" in payload:
        raise RuntimeError(payload["error"].get("info", "Unknown API Error"))

    return payload["parse"]["text"]

def clean_brackets(text: str) -> str:
    """Remove bracketed references and normalize whitespace"""
    text = re.sub(r"\[[^\]]*\]", "", text)
    return " ".join(text.split())

def parse_quantity(line: str) -> tuple[str, int]:
    line = clean_brackets(line)
    match = re.search(r"\s*[xX×]\s*(\d+)$", line)

    if match:
        name = line[:match.start()].strip()
        qty = int(match.group(1))

        return name, qty

    return line, 1

def get_heading_text(h: Tag) -> str:
    span = h.find("span", class_="mw-headline")
    return span.get_text(strip=True) if span else h.get_text(" ", strip=True)

def get_deck_title(deck_div: Tag) -> str:
    big = deck_div.find("big")
    if big:
        return big.get_text(strip=True)
    return deck_div.get_text(" ", strip=True)[:60] or "Unknown Deck"

def parse_decks(html: str) -> Decks:
    soup = BeautifulSoup(html, "html.parser")
    root = soup.select_one("div.mw-parser-output") or soup

    decks: Decks = {}
    used_keys = {}
    current_h3 = None
    current_h4 = None

    for el in root.find_all(["h3", "h4", "div"]):
        if not isinstance(el, Tag):
            continue
        if el.name == "h3":
            current_h3 = get_heading_text(el).strip()
            current_h4 = None
        elif el.name == "h4":
            current_h4 = get_heading_text(el).strip()
        elif el.name == "div" and "decklist" in (el.get("class") or []):
            deck_title = get_deck_title(el)
            if current_h3 and current_h4:
                base_key = f"{current_h3} / {current_h4} - {deck_title}"
            elif current_h3:
                base_key = f"{current_h3} - {deck_title}"
            else:
                base_key = deck_title

            n = used_keys.get(base_key, 0) + 1
            used_keys[base_key] = n

            deck_key = base_key if n == 1 else f"{base_key} ({n})"
            cards = []

            for li in el.select("li"):
                line = li.get_text(" ", strip=True)
                if not line:
                    continue

                name, qty = parse_quantity(line)
                if not name:
                    continue

                cards.append((name, qty))

            decks[deck_key] = cards

    return decks

def scrape_decks(page: str) -> Decks:
    html = fetch_page(page)
    return parse_decks(html)

def print_decks(decks: Decks) -> None:
    print("DECKS = {")
    for deck_name, card_list in decks.items():
        safe_name = json.dumps(deck_name, ensure_ascii=False)
        print(f"    {safe_name}: [")

        for card, qty in card_list:
            safe_card = json.dumps(card, ensure_ascii=False)
            print(f"        ({safe_card}, {qty}),")

        print("     ],")
    print("}")

def main() -> int:
    parser = argparse.ArgumentParser(description="Extract decks from Yu-Gi-Oh! Wiki.")
    parser.add_argument("page", help="Wiki page title")
    args = parser.parse_args()
    decks = scrape_decks(args.page)

    if not decks:
        print("No decks found")
        return 1

    print_decks(decks)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
