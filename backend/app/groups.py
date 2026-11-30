"""Age and fairness-group logic. Audit only: the model never sees any of this."""
from datetime import date

from .application import EMPLOYMENT

GROUPS = [  # key, label (order = order on the Fairness page)
    ("under_30", "Under 30"),
    ("age_30_plus", "30 and above"),
    ("salaried", "Salaried"),
    ("self_employed", "Self-employed"),
    ("employment_not_stated", "Employment not stated"),
    ("no_credit_history", "No credit history"),
    ("women", "Women"),
    ("men", "Men"),
    ("gender_other", "Other gender"),
    ("gender_not_said", "Gender not stated"),
    ("homemakers", "Homemakers"),
    ("tier_1", "Tier 1 city"),
    ("tier_2", "Tier 2 city"),
    ("tier_3", "Tier 3 town"),
    ("single", "Single"),
    ("married", "Married"),
    ("divorced", "Divorced"),
    ("widowed", "Widowed"),
]
LABELS = dict(GROUPS)
OPTIONAL = {"gender_other", "gender_not_said", "divorced", "widowed"}  # shown only when someone is in them
EMPLOYMENT_GROUP = {"Salaried": "salaried", "Self-employed": "self_employed", "Not stated": "employment_not_stated"}
GENDER = {"Woman": "women", "Man": "men", "Other": "gender_other", "Prefer not to say": "gender_not_said"}


def age_on(dob, today=None):
    dob = date.fromisoformat(dob) if isinstance(dob, str) else dob
    today = today or date.today()
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))


def group_keys(inputs, audit, today=None):
    keys = ["under_30" if age_on(audit["date_of_birth"], today) < 30 else "age_30_plus",
            EMPLOYMENT_GROUP[EMPLOYMENT.get(inputs["employment_type"], inputs["employment_type"])]]
    if inputs.get("no_credit_history"):
        keys.append("no_credit_history")
    keys.append(GENDER[audit["gender"]])
    if audit.get("homemaker"):
        keys.append("homemakers")
    if audit.get("city_tier"):
        keys.append(audit["city_tier"].lower().replace(" ", "_"))
    if audit.get("marital_status"):
        keys.append(audit["marital_status"].lower())
    return keys
