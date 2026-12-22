"""Fixed, versioned lists the AI may choose from (MAT-12). Anything else is rejected.

Self-reported signals only, never diagnoses or protected attributes: no health, religion, politics,
ethnicity, sexuality, gender or attractiveness can be expressed, because no list contains them.
Changing a list means a new VERSION; stored results of an older version are re-derived.
"""

from typing import Literal, get_args

VERSION = 1

Topic = Literal[
    "food",
    "cooking",
    "travel",
    "music",
    "films",
    "series",
    "books",
    "poetry",
    "art",
    "photography",
    "history",
    "science",
    "technology",
    "gaming",
    "sport",
    "football",
    "outdoors",
    "nature",
    "animals",
    "family_life",
    "work_life",
    "studies",
    "languages",
    "culture",
    "fashion",
    "design",
    "cars",
    "comedy",
    "everyday_life",
    "hometowns",
]
Communication = Literal[
    "listener",
    "talker",
    "balanced",
    "slow_paced",
    "lively",
    "humorous",
    "deep_conversations",
    "light_chat",
    "structured",
    "spontaneous",
]
Motivation = Literal["travel", "family", "work", "study", "culture", "friends", "heritage", "fun"]
PartnerPreference = Literal[
    "patient",
    "corrects_gently",
    "corrects_often",
    "good_listener",
    "talkative",
    "humorous",
    "curious",
    "reliable",
    "relaxed",
    "structured",
]

CATEGORIES: dict[str, tuple[str, ...]] = {
    "topics": get_args(Topic),
    "communication": get_args(Communication),
    "motivations": get_args(Motivation),
    "partner_preferences": get_args(PartnerPreference),
}
LIMITS = {"topics": 8, "communication": 4, "motivations": 3, "partner_preferences": 4}
Category = Literal["topics", "communication", "motivations", "partner_preferences"]
