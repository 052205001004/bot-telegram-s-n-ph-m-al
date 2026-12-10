"""Read-only, secret-free runtime settings for local administration."""

import os


_MODES = frozenset({"MOCK", "LIVE_READ_ONLY", "STARS_TEST", "LIVE_PURCHASE"})
_TRUTHY = frozenset({"1", "true", "yes", "on"})


def _is_enabled(environ, name):
    value = environ.get(name, "")
    return isinstance(value, str) and value.strip().casefold() in _TRUTHY


def runtime_settings_snapshot(mode, environ=None):
    """Return a deterministic view model containing only safe, allowlisted values.

    ``mode`` must be supplied by the caller so this module never guesses which
    configuration source the running process used. Environment values are
    converted to booleans; secrets, paths, raw values, and unknown keys are
    never copied into the result.
    """
    environ = os.environ if environ is None else environ
    normalized_mode = mode.strip().upper() if isinstance(mode, str) else ""
    safe_mode = normalized_mode if normalized_mode in _MODES else "UNKNOWN"

    flags = (
        ("live_purchase", "Cho phép mua trực tiếp", "BWD_ENABLE_LIVE_PURCHASE"),
        ("mock_restock_push", "Gửi thông báo nhập kho giả lập", "MOCK_RESTOCK_PUSH"),
        ("live_restock_push", "Gửi thông báo nhập kho CanBoSo", "LIVE_RESTOCK_PUSH"),
        ("internal_inventory", "Kho mã nội bộ (chỉ MOCK)", "INTERNAL_INVENTORY_KEY"),
    )
    rows = [{
        "key": "shop_mode",
        "label": "Chế độ cửa hàng",
        "status": safe_mode,
        "enabled": None,
    }]
    for key, label, variable in flags:
        enabled = (bool(environ.get(variable, "").strip()) if key == "internal_inventory"
                   else _is_enabled(environ, variable))
        rows.append({
            "key": key,
            "label": label,
            "status": "Bật" if enabled else "Tắt",
            "enabled": enabled,
        })
    return tuple(rows)
