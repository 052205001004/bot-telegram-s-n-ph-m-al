"""Public-facing LHBAppPremiumAI Shop identity."""

BRAND_NAME = "LHBAppPremiumAI Shop"
BRAND_NAME_VI = "LHBAppPremiumAI Shop | Tài khoản AI & App Premium"
BRAND_NAME_EN = "LHBAppPremiumAI Shop | AI & Premium Apps"
SLOGAN_VI = "Mọi ứng dụng Premium – Một nơi duy nhất."
SLOGAN_EN = "All Your Premium Apps in One Place."
SUPPORT_USERNAME = "Lehoaibao09"


def shop_heading(locale="vi", context=None):
    name = BRAND_NAME_EN if locale == "en" else BRAND_NAME_VI
    return f"{name} · {context}" if context else name


def slogan(locale="vi"):
    return SLOGAN_EN if locale == "en" else SLOGAN_VI
