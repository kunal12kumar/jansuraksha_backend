"""
Universal Agent ID generation utilities
"""
import random
import string
from datetime import datetime


def generate_universal_agent_id() -> str:
    """
    Generate a unique Universal Agent ID
    Format: JS-YYYYMMDD-XXXXXX (JS = Jan Suraksha, date, random alphanumeric)
    """
    date_str = datetime.now().strftime("%Y%m%d")
    random_suffix = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
    return f"JS-{date_str}-{random_suffix}"

