from datetime import datetime

def timestamp_to_str(ts: str, fmt: str = "%Y-%m-%d %H:%M:%S") -> str:
    ts = ts.strip()
    if len(ts) == 13:
        dt = datetime.fromtimestamp(int(ts)/1000)
    elif len(ts) == 10:
        dt = datetime.fromtimestamp(int(ts))
    else:
        raise ValueError("时间戳格式错误")
    return dt.strftime(fmt)

def str_to_timestamp(time_str: str, fmt: str = "%Y-%m-%d %H:%M:%S", ms: bool = False) -> int:
    dt = datetime.strptime(time_str, fmt)
    ts = int(dt.timestamp())
    return ts * 1000 if ms else ts