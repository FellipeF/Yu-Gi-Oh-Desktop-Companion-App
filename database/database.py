import logging
import os
import sqlite3

from config import DB_NAME
from time import perf_counter

logger = logging.getLogger(__name__)

def get_database_path():
    local_app_data = os.getenv("LOCALAPPDATA")

    if not local_app_data:
        raise RuntimeError("LOCALAPPDATA environment variable was not found")

    app_data_dir = os.path.join(local_app_data, "YGO Desktop Companion")
    os.makedirs(app_data_dir, exist_ok=True)

    return os.path.join(app_data_dir, DB_NAME)

def get_connection() -> sqlite3.Connection:
    debug_enabled = logger.isEnabledFor(logging.DEBUG)
    if debug_enabled:
        start = perf_counter()

    conn = sqlite3.connect(DB_NAME)

    if debug_enabled:
        logger.debug("SQLite connection opened in %.2f ms", (perf_counter() - start) * 1000)
    # ----------------------------------------------------------------------------------------------------
    # Enable Foreign Keys:
    # https://stackoverflow.com/questions/6288871/foreign-key-support-in-sqlite3?answertab=oldest#tab-top
    # ----------------------------------------------------------------------------------------------------
    pragmas = (
        "PRAGMA foreign_keys = ON",
        "PRAGMA journal_mode = WAL",
        "PRAGMA synchronous = NORMAL",
        "PRAGMA temp_store = MEMORY",
        "PRAGMA cache_size = -10000",
    )

    try:
        for pragma in pragmas:
            if debug_enabled:
                start = perf_counter()

            conn.execute(pragma)
            if debug_enabled:
                logger.debug("%s executed in %.2f ms", pragma, (perf_counter() - start) * 1000)

        return conn
    except Exception:
        conn.close()
        raise

def create_tables():
    conn = get_connection()
    cursor = conn.cursor()

    # Cards table stores universal data. Things that are changed on translation are stored in Cards Translation table.
    # Type, archetype and attribute fields are not translated on other languages in the API

    # Card ID is defined by Konami themselves, so that's not an Auto Increment

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS cards (
        id INTEGER PRIMARY KEY,
        type TEXT,
        readablecardtype TEXT,
        archetype TEXT,
        attribute TEXT,
        atk INTEGER,
        def INTEGER,
        level INTEGER,
        race TEXT,
        scale INTEGER,
        linkval INTEGER,
        linkmarkers TEXT
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS cards_translations (
        card_id INTEGER NOT NULL,
        language_code TEXT NOT NULL,
        name TEXT NOT NULL,
        description TEXT,
        FOREIGN KEY(card_id) REFERENCES cards(id),
        UNIQUE(card_id, language_code)
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS duelists (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        key TEXT UNIQUE NOT NULL,
        img_path TEXT,
        media TEXT,
        duelist_type TEXT NOT NULL DEFAULT 'duelist'
    )
    """)

    # Categories of decks that are shared between multiple duelists, like anime arcs or video games.

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS deck_categories (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        key TEXT UNIQUE NOT NULL
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS deck_category_translations (
        deck_category_id INTEGER NOT NULL,
        language_code TEXT NOT NULL,
        name TEXT NOT NULL,
        PRIMARY KEY (deck_category_id, language_code),
        FOREIGN KEY (deck_category_id) REFERENCES deck_categories(id)
    )
    """)

    # Decks that are unique to duelists. Order index is here to be used with enumerate on the seed when we're populating
    # this table on seed_decks.py for a consistent approach on deck order when switching duelists. The order in which
    # decks are populated is defined on each duelist deck file.
    # Since a deck could be part of a category or not, we can configure deck_category_id to be NULL when needed.
    # Example: Kaiba - Battle City. Joey - Battle City. Joey - Super Warrior (Only duelist who has a deck called that)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS duelist_decks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        duelist_id INTEGER NOT NULL,
        deck_category_id INTEGER,
        key TEXT NOT NULL,
        order_index INTEGER DEFAULT 0,
        cover_card_id INTEGER,
        FOREIGN KEY (duelist_id) REFERENCES duelists(id) ON DELETE CASCADE,
        FOREIGN KEY (deck_category_id) REFERENCES deck_categories(id) ON DELETE SET NULL,
        UNIQUE(duelist_id, key)
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS duelist_deck_translations (
        deck_id INTEGER NOT NULL,
        language_code TEXT NOT NULL,
        name TEXT NOT NULL,
        PRIMARY KEY (deck_id, language_code),
        FOREIGN KEY (deck_id) REFERENCES duelist_decks(id) ON DELETE CASCADE
    )
    """)

    # Shows what cards are part of a given deck. When the card doesn't exist on the API, this means it's an exclusive
    # Manga/Anime/Novel/Game/Movie card, and as such doesn't have an official Konami ID. If that's the case, store
    # its name instead of ID.

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS deck_contents (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        deck_id INTEGER NOT NULL,
        card_id INTEGER,
        card_name TEXT,
        quantity INTEGER NOT NULL,
        FOREIGN KEY(deck_id) REFERENCES duelist_decks(id) ON DELETE CASCADE,
        FOREIGN KEY(card_id) REFERENCES cards(id),
        UNIQUE(deck_id, card_id),
        UNIQUE(deck_id, card_name)
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS user_decks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE NOT NULL,
        is_used INTEGER NOT NULL DEFAULT 0,
        notes TEXT NOT NULL DEFAULT ''
        )
        """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS user_deck_contents (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        deck_id INTEGER NOT NULL,
        card_id INTEGER,
        card_name TEXT,
        quantity INTEGER NOT NULL,
        FOREIGN KEY(deck_id) REFERENCES user_decks(id) ON DELETE CASCADE,
        FOREIGN KEY(card_id) REFERENCES cards(id),
        UNIQUE(deck_id, card_id),
        UNIQUE(deck_id, card_name)
        )
        """)

    # Stores metadata so that app can check if there's a new database schema or if dataset has been updated.
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS app_metadata (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL
        )
        """)

    # Index for speeding up case-insensitive card name lookups filtered by language_code.
    cursor.execute("""
    CREATE INDEX IF NOT EXISTS idx_cards_translations_lang_name_nocase
    ON cards_translations(language_code, name COLLATE NOCASE)
    """)

    # Speeds up fallback case-insensitive card name lookups across all language_codes
    cursor.execute("""
    CREATE INDEX IF NOT EXISTS idx_cards_translations_name_nocase
    ON cards_translations(name COLLATE NOCASE)
    """)

    # Index for all the decks of a particular duelist
    cursor.execute("""
    CREATE INDEX IF NOT EXISTS idx_duelist_decks_duelist_id_order
    ON duelist_decks(duelist_id, order_index)
    """)

    # Searching translation by language
    cursor.execute("""
    CREATE INDEX IF NOT EXISTS idx_duelist_deck_translations_deck_lang
    ON duelist_deck_translations(deck_id, language_code)
    """)

    # Searching translated category by language
    cursor.execute("""
    CREATE INDEX IF NOT EXISTS idx_deck_category_translations_category_lang
    ON deck_category_translations(deck_category_id, language_code)
    """)

    # Load Duelist deck contents
    cursor.execute("""
    CREATE INDEX IF NOT EXISTS idx_deck_contents_deck_id
    ON deck_contents(deck_id)
    """)

    # Load User Deck Contents
    cursor.execute("""
    CREATE INDEX IF NOT EXISTS idx_user_deck_contents_deck_id
    ON user_deck_contents(deck_id)
    """)

    conn.commit()
    conn.close()

def _column_exists(cursor, table_name: str, column_name: str) -> bool:
    """Checks if the column already exists for newly created versions"""
    cursor.execute(f"PRAGMA table_info({table_name})")
    columns = cursor.fetchall()
    return any(column[1] == column_name for column in columns)

def _migrate_user_decks_notes(cursor):
    """Adding the column NOTES on an user deck"""
    if _column_exists(cursor, "user_decks", "notes"):
        return

    cursor.execute("ALTER TABLE user_decks ADD COLUMN notes TEXT NOT NULL DEFAULT ''")

def run_migrations():
    conn = get_connection()
    cursor = conn.cursor()

    try:
        _migrate_user_decks_notes(cursor)
        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()