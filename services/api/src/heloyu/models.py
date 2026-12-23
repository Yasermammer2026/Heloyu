"""Imports every ORM model so Base.metadata is complete (Alembic, tests). Add new model modules here."""

from heloyu.modules.accounts import models as accounts_models
from heloyu.modules.audit import models as audit_models
from heloyu.modules.enrichment import models as enrichment_models
from heloyu.modules.introductions import models as introductions_models
from heloyu.modules.languages import models as languages_models
from heloyu.modules.media import models as media_models
from heloyu.modules.privacy import models as privacy_models
from heloyu.modules.profiles import models as profiles_models
from heloyu.modules.questions import models as questions_models
from heloyu.modules.rooms import models as rooms_models
from heloyu.modules.safety import models as safety_models
from heloyu.modules.staff import models as staff_models
from heloyu.modules.switches import models as switches_models
from heloyu.modules.test_people import models as test_people_models
from heloyu.modules.universities import models as universities_models

__all__ = [
    "accounts_models",
    "audit_models",
    "enrichment_models",
    "introductions_models",
    "languages_models",
    "media_models",
    "privacy_models",
    "profiles_models",
    "questions_models",
    "rooms_models",
    "safety_models",
    "staff_models",
    "switches_models",
    "test_people_models",
    "universities_models",
]
