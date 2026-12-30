import argparse

from collections import Counter, defaultdict
from database.seed.seed_decks import SEED_DECK_SOURCES

Deck = list[tuple[str, int]]
Decks = dict[str, Deck]
DeckSignature = tuple[tuple[str, int], ...]

def normalize_deck(card_list: Deck) -> DeckSignature:
    """Generates order-independent Deck Signature"""

    cards = Counter()
    for card_name, quantity in card_list:
        cards[card_name] += quantity

    return tuple(sorted(cards.items()))

def find_duplicate_decks(decks: Decks) -> list[list[str]]:
    """Group decks containing exactly the same cards"""
    groups = defaultdict(list)
    for deck_key, card_list in decks.items():
        if not card_list:
            continue

        signature = normalize_deck(card_list)
        groups[signature].append(deck_key)

    return [deck_keys for deck_keys in groups.values() if len(deck_keys) > 1]

def find_duplicate_duelist_decks(sources: list[dict[str, Decks]], duelist_filter: str | None = None) -> list[str]:
    """Find identical decks owned by a duelist"""
    decks_by_duelist = defaultdict(dict)
    for source in sources:
        for duelist_key, decks in source.items():
            if duelist_filter is not None and duelist_key != duelist_filter:
                continue

            decks_by_duelist[duelist_key].update(decks)

    duplicates = []

    for duelist_key, decks in sorted(decks_by_duelist.items()):
        for group in find_duplicate_decks(decks):
            duplicates.append(
                f"{duelist_key} | "
                f"{' = '.join(group)}"
            )

    return duplicates

def main() -> int:
    parser = argparse.ArgumentParser(description="Find decks with identical content")
    parser.add_argument("--duelist", help="Filter by duelist key")

    args = parser.parse_args()
    duplicates = find_duplicate_duelist_decks(SEED_DECK_SOURCES, args.duelist)
    if not duplicates:
        print("No duplicate decks found.")
        return 0
    print(f"Duplicate deck groups: {len(duplicates)}")
    for duplicate in duplicates:
        print(f"    - {duplicate}")

    return 0

if __name__ == "__main__":
    raise SystemExit(main())
