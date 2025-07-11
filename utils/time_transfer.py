from datetime import datetime


def timestamp_to_str(ts: str, fmt: str = "%Y-%m-%d %H:%M:%S") -> str:
    """时间戳转时间字符串，支持秒和毫秒"""
    try:
        ts = ts.strip()
        if len(ts) == 13:
            dt = datetime.fromtimestamp(int(ts) / 1000)
        elif len(ts) == 10:
            dt = datetime.fromtimestamp(int(ts))
        else:
            return "时间戳格式错误，必须是10位（秒）或13位（毫秒）"
        return dt.strftime(fmt)
    except Exception as e:
        return f"转换失败: {e}"


def str_to_timestamp(time_str: str, fmt: str = "%Y-%m-%d %H:%M:%S", ms: bool = False) -> str:
    """时间字符串转时间戳"""
    try:
        dt = datetime.strptime(time_str, fmt)
        ts = int(dt.timestamp())
        return str(ts * 1000) if ms else str(ts)
    except Exception as e:
        return f"转换失败: {e}"


def interactive_convert():
    print("时间戳转换工具")
    print("1. 时间戳 ➜ 时间字符串")
    print("2. 时间字符串 ➜ 时间戳")
    choice = input("请选择操作（1/2）：").strip()

    if choice == "1":
        ts = input("请输入时间戳（支持秒/毫秒）：").strip()
        fmt = input("请输入格式（默认 %Y-%m-%d %H:%M:%S）：").strip() or "%Y-%m-%d %H:%M:%S"
        print("转换结果：", timestamp_to_str(ts, fmt))
    elif choice == "2":
        time_str = input("请输入时间字符串：").strip()
        fmt = input("请输入格式（默认 %Y-%m-%d %H:%M:%S）：").strip() or "%Y-%m-%d %H:%M:%S"
        ms_input = input("是否输出毫秒时间戳？(y/n)：").strip().lower()
        ms = ms_input == "y"
        print("转换结果：", str_to_timestamp(time_str, fmt, ms))
    else:
        print("无效选项")


if __name__ == "__main__":
    interactive_convert()