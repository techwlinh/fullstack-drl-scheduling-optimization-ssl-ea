from datetime import datetime


def get_interval(num: int, unit: str):
    units = {"sec": 1, "s": 1, "min": 60, "hr": 3600, "day": 86400, "pieces": 1, "": 1}
    if num is None:
        return None
    if unit in units:
        return num * units[unit]
    else:
        raise ValueError(f"Unit {unit} not known.")


def default(d, a1, de):
    return d[a1] if a1 in d else de


def alt(d, a1, a2):
    return d[a1] if a1 in d else (d[a2] if a2 is not None else None)


def date_time_parse(st: str) -> datetime:
    return datetime.strptime(st, "%m/%d/%y %H:%M:%S")
