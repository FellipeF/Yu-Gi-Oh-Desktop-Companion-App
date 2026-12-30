import ast
import re

from collections import Counter
from pathlib import Path

from data.deck_categories import DECK_CATEGORY_TRANSLATIONS
from database.seed.seed_decks import SEED_DECK_SOURCES, DECK_COVER_CARDS_BY_ANIME

from database.seed.seed_duelists import SEED_DUELIST_SOURCES
from database.seed.seed_decks_translations import SEED_DECK_TRANSLATION_SOURCES

from tools.deck_comparator import find_duplicate_duelist_decks

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
SUPPORTED_LANGUAGES = ("en", "pt")
KEY_PATTERN = re.compile(r"[a-z0-9]+(?:_[a-z0-9]+)*")

def collect_duelist_keys() -> list[str]:
    return [duelist[0] for source, _duelist_type in SEED_DUELIST_SOURCES for duelist in source]

def collect_deck_keys() -> list[tuple[str, str]]:
    return [(duelist_key, deck_key) for source in SEED_DECK_SOURCES for duelist_key, decks in source.items() for deck_key in decks]

def validate_duplicate_dictionary_keys() -> list[str]:
    errors = []

    for file_path in sorted(DATA_DIR.glob("*.py")):
        tree = ast.parse(file_path.read_text(encoding="utf-8-sig"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Dict):
                continue
            seen_keys = set()
            for key in node.keys:
                if not isinstance(key, ast.Constant):
                    continue
                if not isinstance(key.value, str):
                    continue

                if key.value in seen_keys:
                    relative_path = file_path.relative_to(DATA_DIR)
                    errors.append(f"{relative_path} : {key.lineno} - Duplicate key: {key.value}")
                    seen_keys.add(key.value)

    return errors

def validade_duelists(duelist_keys: list[str], deck_keys: list[tuple[str, str]], ) -> list[str]:
    errors = []
    counts = Counter(duelist_keys)
    for key, count in counts.items():
        if count > 1:
            errors.append(f"Duplicate duelist registration: {key}")

        registered_duelists = set(duelist_keys)
        for duelist_key, deck_key in deck_keys:
            if duelist_key not in registered_duelists:
                errors.append(f"Unregistred duelist: {duelist_key} / {deck_key}")

    return errors

def validate_deck_keys(deck_keys: list[tuple[str, str]], ) -> tuple[list[str], list[str]]:
    errors = []
    warnings = []
    counts = Counter(deck_keys)

    for (duelist_key, deck_key), count in counts.items():
        if count > 1:
            errors.append(f"Duplicate deck: {duelist_key} / {deck_key}")
        if not KEY_PATTERN.fullmatch(deck_key):
            warnings.append(f"{duelist_key} / {deck_key}")

    return errors, warnings

def validate_translations(deck_keys: set[tuple[str, str]], ) -> tuple[list[str], list[str], list[str]]:
    orphan_translations = []
    redundant_translations = []
    missing_translations = []
    specific_translations = {}

    for source in SEED_DECK_TRANSLATION_SOURCES:
        for duelist_key, decks in source.items():
            for deck_key, translations in decks.items():
                pair = (duelist_key, deck_key)

                if pair not in deck_keys:
                    orphan_translations.append(f"{duelist_key} / {deck_key}")
                    continue

                specific_translations.setdefault(pair, {}).update(translations)
                global_translations = (DECK_CATEGORY_TRANSLATIONS.get(deck_key, {}))

                if translations and global_translations and all(global_translations.get(lang) == name for lang, name in translations.items()):
                    redundant_translations.append(f"{duelist_key} / {deck_key}")

    for duelist_key, deck_key in sorted(deck_keys):
        global_translations = DECK_CATEGORY_TRANSLATIONS.get(deck_key, {})
        local_translations = specific_translations.get((duelist_key, deck_key), {})

        for language in SUPPORTED_LANGUAGES:
            if not global_translations.get(language) and not local_translations.get(language):
                missing_translations.append(f"{duelist_key} / {deck_key} - {language}")

    return orphan_translations, redundant_translations, missing_translations

def validate_categories() -> list[str]:
    warnings = []

    for key, translations in DECK_CATEGORY_TRANSLATIONS.items():
        if not KEY_PATTERN.fullmatch(key):
            warnings.append(f"Non-standard category key: {key}")
        for language in SUPPORTED_LANGUAGES:
            if not translations.get(language):
                warnings.append(f"Missing category translation: {key} / {language}")

    return warnings

def validate_cover_cards(deck_keys: set[tuple[str,str]], ) -> list[str]:
    """Check if there are any cover cards linked to nonexistent decks"""
    errors = []

    for duelist_key, covers in DECK_COVER_CARDS_BY_ANIME.items():
        for deck_key in covers:
            if (duelist_key, deck_key) not in deck_keys:
                errors.append(f"{duelist_key} / {deck_key}")

    return errors

def validate_unique_cover_cards(deck_keys: set[tuple[str, str]]) -> list[str]:
    warnings = []
    for duelist_key, covers in sorted(DECK_COVER_CARDS_BY_ANIME.items()):
        decks_by_cover = {}
        for deck_key, cover_card in covers.items():
            if (duelist_key, deck_key) not in deck_keys:
                continue
            if not cover_card:
                continue
            decks_by_cover.setdefault(cover_card, []).append(deck_key)

        for cover_card, decks in decks_by_cover.items():
            if len(decks) > 1:
                warnings.append(
                    f"{duelist_key} / {cover_card} "
                    f"({len(decks)} decks): "
                    f"{', '.join(decks)}"
                )

    return warnings

def validate_missing_cover_cards(deck_keys: set[tuple[str, str]]) -> list[str]:
    warnings = []
    for duelist_key, deck_key in sorted(deck_keys):
        covers = DECK_COVER_CARDS_BY_ANIME.get(duelist_key, {})
        if not covers.get(deck_key):
            warnings.append(f"{duelist_key} / {deck_key}")

    return warnings

def print_report(title: str, issues: list[str], severity: str = "WARNING", ) -> None:
    if not issues:
        print(f"[OK] {title}")
        return

    print(f"[{severity}] {title} ({len(issues)})")
    for issue in issues:
        print(f"    - {issue}")

def main() -> int:
    print("=" * 60)
    print("YU-GI-OH! DESKTOP COMPANION APP - DATA VALIDATION")
    print("=" * 60)

    duelist_keys = collect_duelist_keys()
    deck_keys = collect_deck_keys()
    unique_deck_keys = set(deck_keys)
    duplicate_keys = validate_duplicate_dictionary_keys()
    duelist_errors = validade_duelists(duelist_keys, deck_keys)
    deck_errors, non_standard_keys = validate_deck_keys(deck_keys)
    category_warnings = validate_categories()
    (orphan_translations, redundant_translations, missing_translations) = validate_translations(unique_deck_keys)
    cover_errors = validate_cover_cards(unique_deck_keys)
    duplicate_decks = find_duplicate_duelist_decks(SEED_DECK_SOURCES)
    duplicate_covers = validate_unique_cover_cards(unique_deck_keys)
    missing_covers = validate_missing_cover_cards(unique_deck_keys)

    print_report("Duplicate dictionary keys", duplicate_keys, "ERROR")
    print_report("Duelist registrations", duelist_errors, "ERROR")
    print_report("Duplicate deck registrations", deck_errors, "ERROR")
    print_report("Deck categories", category_warnings)
    print_report("Non-standard deck keys", non_standard_keys)
    print_report("Orphan translations", orphan_translations, "ERROR")
    print_report("Redundant translations", redundant_translations)
    print_report("Missing translations", missing_translations)
    print_report("Orphan cover cards", cover_errors, "ERROR")
    print_report("Duplicate deck contents", duplicate_decks)
    print_report("Duplicate cover cards", duplicate_covers)
    print_report("Missing cover cards", missing_covers)

    total_errors = sum(map(len, (duplicate_keys, duelist_errors, deck_errors, orphan_translations, cover_errors)))
    total_warnings = sum(map(len, (category_warnings, non_standard_keys, redundant_translations, missing_translations, duplicate_decks, duplicate_covers, cover_errors)))

    print("-" * 60)
    print(f"Duelists: {len(set(duelist_keys))}")
    print(f"Decks: {len(unique_deck_keys)}")
    print(f"Categories: {len(DECK_CATEGORY_TRANSLATIONS)}")
    print(f"Errors: {total_errors}")
    print(f"Warnings: {total_warnings}")
    print("=" * 60)

    return 1 if total_errors else 0

if __name__ == "__main__":
    raise SystemExit(main())