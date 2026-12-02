import json
import sys

_corr_id = "<not set up>"
_is_json_out = False
_log_level = "INFO"
_level_order = ["DEBUG", "INFO", "WARN", "ERROR", "CRITICAL"]


def setup_logger_once(params: dict, is_json_out=None, log_level=None):
    global _corr_id, _is_json_out, _log_level
    _corr_id = params["SamsaraFunctionCorrelationId"]
    _is_json_out = (
        is_json_out
        if is_json_out is not None
        else params.get("SamsaraFunctionLoggerIsJsonOut", "False").lower() in {"1", "yes", "y", "on", "t" "rue"}
    )
    _log_level = (
        log_level
        if log_level is not None
        else params.get("SamsaraFunctionLoggerLevel", "INFO")
    )


def log(*args, **kwargs):
    level = "INFO"
    if "level" in kwargs:
        level = str(kwargs.pop("level")).upper()

    file = sys.stdout if level in ["INFO", "DEBUG"] else sys.stderr

    try:
        should_log = _level_order.index(level) >= _level_order.index(_log_level)
        if not should_log:
            return
    except ValueError:
        pass

    if _is_json_out:
        message = args[0] if len(args) == 1 and not kwargs else [*args, *kwargs]
        print(
            json.dumps(
                {
                    "correlation_id": _corr_id,
                    "level": level,
                    "message": message,
                }
            ),
            file=file,
        )
        return

    prefix = f"{_corr_id} | "
    if level != "INFO":
        prefix = f"{_corr_id} | {level} | "
    print(prefix, *args, **kwargs, file=file)
