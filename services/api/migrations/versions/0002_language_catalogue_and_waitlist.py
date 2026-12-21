"""language catalogue and waiting lists (Phase 3.3)

Seeds the initial catalogue: 41 languages and 9 Arabic dialects, with English, Arabic and native names
plus common aliases. This is starting data, not a limit: operations staff add languages and change
their status as configuration (Phase 3.8). English and Arabic are open for matching; every other
entry starts on the waiting list (LAN-04). No language is marked AI-supported, because no AI feature
exists yet (LAN-02).

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-19 19:10:00

"""

import uuid
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from heloyu.modules.languages.search import search_key

revision: str = "0002"
down_revision: str | Sequence[str] | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# code, parent, script, direction, native name(s), English names, Arabic names. First name = primary.
Entry = tuple[str, str | None, str, str, list[str], list[str], list[str]]
CATALOGUE: list[Entry] = [
    ("en", None, "Latn", "ltr", ["English"], ["English"], ["الإنجليزية", "الانجليزي", "إنجليزي"]),
    (
        "ar",
        None,
        "Arab",
        "rtl",
        ["عربي", "العربية", "الفصحى"],
        ["Arabic", "Modern Standard Arabic", "MSA", "Fusha"],
        ["العربية", "العربية الفصحى", "الفصحى"],
    ),
    (
        "arz",
        "ar",
        "Arab",
        "rtl",
        ["مصري"],
        ["Egyptian Arabic", "Masri"],
        ["العربية المصرية", "العامية المصرية"],
    ),
    ("es", None, "Latn", "ltr", ["Español"], ["Spanish", "Castilian"], ["الإسبانية"]),
    ("fr", None, "Latn", "ltr", ["Français"], ["French"], ["الفرنسية"]),
    ("de", None, "Latn", "ltr", ["Deutsch"], ["German"], ["الألمانية"]),
    ("ru", None, "Cyrl", "ltr", ["Русский"], ["Russian"], ["الروسية"]),
    (
        "apc",
        "ar",
        "Arab",
        "rtl",
        ["شامي"],
        ["Levantine Arabic", "Shami"],
        ["العربية الشامية", "اللهجة الشامية"],
    ),
    (
        "afb",
        "ar",
        "Arab",
        "rtl",
        ["خليجي"],
        ["Gulf Arabic", "Khaleeji"],
        ["العربية الخليجية", "اللهجة الخليجية"],
    ),
    ("acm", "ar", "Arab", "rtl", ["عراقي"], ["Iraqi Arabic"], ["العربية العراقية", "اللهجة العراقية"]),
    (
        "ary",
        "ar",
        "Arab",
        "rtl",
        ["الدارجة"],
        ["Moroccan Arabic", "Darija"],
        ["العربية المغربية", "الدارجة المغربية"],
    ),
    (
        "arq",
        "ar",
        "Arab",
        "rtl",
        ["دزيري"],
        ["Algerian Arabic", "Darja"],
        ["العربية الجزائرية", "الدارجة الجزائرية"],
    ),
    (
        "aeb",
        "ar",
        "Arab",
        "rtl",
        ["تونسي"],
        ["Tunisian Arabic", "Tounsi"],
        ["العربية التونسية", "اللهجة التونسية"],
    ),
    ("ayl", "ar", "Arab", "rtl", ["ليبي"], ["Libyan Arabic"], ["العربية الليبية", "اللهجة الليبية"]),
    ("apd", "ar", "Arab", "rtl", ["سوداني"], ["Sudanese Arabic"], ["العربية السودانية", "اللهجة السودانية"]),
    ("it", None, "Latn", "ltr", ["Italiano"], ["Italian"], ["الإيطالية"]),
    ("pt", None, "Latn", "ltr", ["Português"], ["Portuguese"], ["البرتغالية"]),
    ("zh", None, "Hans", "ltr", ["中文", "普通话"], ["Chinese", "Mandarin"], ["الصينية", "الماندرين"]),
    ("ja", None, "Jpan", "ltr", ["日本語"], ["Japanese"], ["اليابانية"]),
    ("ko", None, "Kore", "ltr", ["한국어"], ["Korean"], ["الكورية"]),
    ("tr", None, "Latn", "ltr", ["Türkçe"], ["Turkish"], ["التركية"]),
    ("fa", None, "Arab", "rtl", ["فارسی"], ["Persian", "Farsi"], ["الفارسية"]),
    ("ur", None, "Arab", "rtl", ["اردو"], ["Urdu"], ["الأردية"]),
    ("hi", None, "Deva", "ltr", ["हिन्दी"], ["Hindi"], ["الهندية"]),
    ("bn", None, "Beng", "ltr", ["বাংলা"], ["Bengali", "Bangla"], ["البنغالية"]),
    ("pa", None, "Guru", "ltr", ["ਪੰਜਾਬੀ"], ["Punjabi"], ["البنجابية"]),
    ("id", None, "Latn", "ltr", ["Bahasa Indonesia"], ["Indonesian"], ["الإندونيسية"]),
    ("ms", None, "Latn", "ltr", ["Bahasa Melayu"], ["Malay"], ["الملايوية"]),
    ("vi", None, "Latn", "ltr", ["Tiếng Việt"], ["Vietnamese"], ["الفيتنامية"]),
    ("th", None, "Thai", "ltr", ["ไทย"], ["Thai"], ["التايلاندية"]),
    ("nl", None, "Latn", "ltr", ["Nederlands"], ["Dutch"], ["الهولندية"]),
    ("sv", None, "Latn", "ltr", ["Svenska"], ["Swedish"], ["السويدية"]),
    ("nb", None, "Latn", "ltr", ["Norsk bokmål"], ["Norwegian", "Norwegian Bokmål"], ["النرويجية"]),
    ("da", None, "Latn", "ltr", ["Dansk"], ["Danish"], ["الدنماركية"]),
    ("fi", None, "Latn", "ltr", ["Suomi"], ["Finnish"], ["الفنلندية"]),
    ("pl", None, "Latn", "ltr", ["Polski"], ["Polish"], ["البولندية"]),
    ("uk", None, "Cyrl", "ltr", ["Українська"], ["Ukrainian"], ["الأوكرانية"]),
    ("el", None, "Grek", "ltr", ["Ελληνικά"], ["Greek"], ["اليونانية"]),
    ("he", None, "Hebr", "rtl", ["עברית"], ["Hebrew"], ["العبرية"]),
    ("ro", None, "Latn", "ltr", ["Română"], ["Romanian"], ["الرومانية"]),
    ("cs", None, "Latn", "ltr", ["Čeština"], ["Czech"], ["التشيكية"]),
    ("hu", None, "Latn", "ltr", ["Magyar"], ["Hungarian"], ["المجرية"]),
    ("sw", None, "Latn", "ltr", ["Kiswahili"], ["Swahili"], ["السواحيلية"]),
    ("am", None, "Ethi", "ltr", ["አማርኛ"], ["Amharic"], ["الأمهرية"]),
    ("ta", None, "Taml", "ltr", ["தமிழ்"], ["Tamil"], ["التاميلية"]),
    ("fil", None, "Latn", "ltr", ["Filipino"], ["Filipino", "Tagalog"], ["الفلبينية", "التاغالوغية"]),
    ("ckb", None, "Arab", "rtl", ["کوردیی ناوەندی"], ["Central Kurdish", "Sorani"], ["الكردية السورانية"]),
    ("ps", None, "Arab", "rtl", ["پښتو"], ["Pashto"], ["البشتو", "البشتونية"]),
    ("ga", None, "Latn", "ltr", ["Gaeilge"], ["Irish"], ["الأيرلندية"]),
    ("so", None, "Latn", "ltr", ["Soomaali"], ["Somali"], ["الصومالية"]),
]
OPEN = {"en", "ar"}
UI_LOCALIZED = {"en", "ar"}


def _id(kind: str, *parts: str) -> uuid.UUID:
    return uuid.uuid5(uuid.NAMESPACE_URL, ":".join(("heloyu", kind, *parts)))


def upgrade() -> None:
    op.create_table(
        "languages",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("code", sa.String(length=35), nullable=False),
        sa.Column("parent_id", sa.Uuid(), nullable=True),
        sa.Column("script", sa.String(length=4), nullable=False),
        sa.Column("direction", sa.String(length=3), nullable=False),
        sa.Column("native_name", sa.String(length=100), nullable=False),
        sa.Column("matching_status", sa.String(length=16), nullable=False),
        sa.Column("ui_localized", sa.Boolean(), nullable=False),
        sa.Column("ai_supported", sa.Boolean(), nullable=False),
        sa.Column("level_scale", sa.String(length=16), nullable=False),
        sa.Column("listed", sa.Boolean(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "code ~ '^[a-z]{2,3}(-[A-Za-z0-9]{2,8})*$'", name=op.f("ck_languages_code_is_bcp47")
        ),
        sa.CheckConstraint("direction IN ('ltr', 'rtl')", name=op.f("ck_languages_direction_known")),
        sa.CheckConstraint("level_scale IN ('cefr')", name=op.f("ck_languages_level_scale_known")),
        sa.CheckConstraint(
            "matching_status IN ('open', 'waitlist', 'closed')",
            name=op.f("ck_languages_matching_status_known"),
        ),
        sa.CheckConstraint("parent_id IS NULL OR parent_id <> id", name=op.f("ck_languages_not_own_parent")),
        sa.CheckConstraint("script ~ '^[A-Z][a-z]{3}$'", name=op.f("ck_languages_script_is_iso15924")),
        sa.ForeignKeyConstraint(
            ["parent_id"],
            ["languages.id"],
            name=op.f("fk_languages_parent_id_languages"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_languages")),
    )
    op.create_index("uq_languages_code_lower", "languages", [sa.text("lower(code)")], unique=True)
    op.create_table(
        "language_names",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("language_id", sa.Uuid(), nullable=False),
        sa.Column("locale", sa.String(length=35), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("search_key", sa.String(length=100), nullable=False),
        sa.Column("is_primary", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(
            ["language_id"],
            ["languages.id"],
            name=op.f("fk_language_names_language_id_languages"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_language_names")),
        sa.UniqueConstraint("language_id", "locale", "name", name="uq_language_names_language_locale_name"),
    )
    op.create_index(op.f("ix_language_names_language_id"), "language_names", ["language_id"], unique=False)
    op.create_index(
        "uq_language_names_primary",
        "language_names",
        ["language_id", "locale"],
        unique=True,
        postgresql_where=sa.text("is_primary"),
    )
    op.create_table(
        "language_waitlist",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("language_id", sa.Uuid(), nullable=False),
        sa.Column("offered_language_id", sa.Uuid(), nullable=True),
        sa.Column("format", sa.String(length=16), nullable=False),
        sa.Column("level", sa.String(length=16), nullable=False),
        sa.Column("scope", sa.String(length=16), nullable=False),
        sa.Column("consent_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("format IN ('partner', 'circle')", name=op.f("ck_language_waitlist_format_known")),
        sa.CheckConstraint(
            "level IN ('unknown', 'beginner', 'a1', 'a2', 'b1', 'b2', 'c1', 'c2')",
            name=op.f("ck_language_waitlist_level_known"),
        ),
        sa.CheckConstraint(
            "offered_language_id IS NULL OR offered_language_id <> language_id",
            name=op.f("ck_language_waitlist_pair_differs"),
        ),
        sa.CheckConstraint(
            "scope IN ('campus', 'country', 'world')", name=op.f("ck_language_waitlist_scope_known")
        ),
        sa.ForeignKeyConstraint(
            ["consent_id"],
            ["consent_records.id"],
            name=op.f("fk_language_waitlist_consent_id_consent_records"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["language_id"],
            ["languages.id"],
            name=op.f("fk_language_waitlist_language_id_languages"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["offered_language_id"],
            ["languages.id"],
            name=op.f("fk_language_waitlist_offered_language_id_languages"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_language_waitlist_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_language_waitlist")),
        sa.UniqueConstraint(
            "user_id", "language_id", "format", name="uq_language_waitlist_user_language_format"
        ),
    )
    op.create_index(
        "ix_language_waitlist_language_format", "language_waitlist", ["language_id", "format"], unique=False
    )
    op.create_index(op.f("ix_language_waitlist_user_id"), "language_waitlist", ["user_id"], unique=False)
    _seed()


def _seed() -> None:
    languages = sa.table(
        "languages",
        sa.column("id", sa.Uuid()),
        sa.column("code", sa.String()),
        sa.column("parent_id", sa.Uuid()),
        sa.column("script", sa.String()),
        sa.column("direction", sa.String()),
        sa.column("native_name", sa.String()),
        sa.column("matching_status", sa.String()),
        sa.column("ui_localized", sa.Boolean()),
        sa.column("ai_supported", sa.Boolean()),
        sa.column("level_scale", sa.String()),
        sa.column("listed", sa.Boolean()),
        sa.column("sort_order", sa.Integer()),
    )
    names = sa.table(
        "language_names",
        sa.column("id", sa.Uuid()),
        sa.column("language_id", sa.Uuid()),
        sa.column("locale", sa.String()),
        sa.column("name", sa.String()),
        sa.column("search_key", sa.String()),
        sa.column("is_primary", sa.Boolean()),
    )
    # Parents first, so dialect rows can reference them.
    ordered = sorted(enumerate(CATALOGUE), key=lambda item: item[1][1] is not None)
    op.bulk_insert(
        languages,
        [
            {
                "id": _id("language", code),
                "code": code,
                "parent_id": _id("language", parent) if parent else None,
                "script": script,
                "direction": direction,
                "native_name": native[0],
                "matching_status": "open" if code in OPEN else "waitlist",
                "ui_localized": code in UI_LOCALIZED,
                "ai_supported": False,
                "level_scale": "cefr",
                "listed": True,
                "sort_order": (position + 1) * 10,
            }
            for position, (code, parent, script, direction, native, _, _) in ordered
        ],
    )
    rows = []
    for code, _, _, _, native, english, arabic in CATALOGUE:
        # For English and Arabic the native locale is also an interface locale: merge, interface name first.
        by_locale: dict[str, list[str]] = {}
        for locale, values in (("en", english), ("ar", arabic), (code, native)):
            by_locale.setdefault(locale, []).extend(values)
        for locale, values in by_locale.items():
            for index, name in enumerate(dict.fromkeys(values)):
                rows.append(
                    {
                        "id": _id("language-name", code, locale, name),
                        "language_id": _id("language", code),
                        "locale": locale,
                        "name": name,
                        "search_key": search_key(name),
                        "is_primary": index == 0,
                    }
                )
    op.bulk_insert(names, rows)


def downgrade() -> None:
    op.drop_index(op.f("ix_language_waitlist_user_id"), table_name="language_waitlist")
    op.drop_index("ix_language_waitlist_language_format", table_name="language_waitlist")
    op.drop_table("language_waitlist")
    op.drop_index(
        "uq_language_names_primary", table_name="language_names", postgresql_where=sa.text("is_primary")
    )
    op.drop_index(op.f("ix_language_names_language_id"), table_name="language_names")
    op.drop_table("language_names")
    op.drop_index("uq_languages_code_lower", table_name="languages")
    op.drop_table("languages")
