# -*- coding: utf-8 -*-
"""把几个日志按时间合成一条时间线（各自的时区换算好），看「某件事发生前后，别的日志里发生了什么」。

  log_merge.py controller.log pc.log@UTC --grep "PumpTimeout|CMD"           合并后只看匹配的行
  log_merge.py controller.log pc.log@UTC --around PumpTimeout --before 10     每次 PumpTimeout 之前 10 秒内所有日志的内容
  log_merge.py a.log@+9 b.log@-5 --around ERROR --before 5 --after 2 --from b.log

时区写在文件名后面：@UTC、@+9、@+09:00、@-5。不写的按 --tz（默认 +9，日本时间）。时间末尾带 Z 或 +hh:mm 的会自动识别。
输出的时间统一换成 --tz 的时区。--around 模式最后会统计「每次事件之前，别的日志里最后一条是什么」。
"""
import argparse
import collections
import datetime
import re
import sys

TS = re.compile(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})[T ](\d{1,2}):(\d{2}):(\d{2})(?:[.,](\d{1,6}))?\s*(Z|[+-]\d{2}:?\d{2})?")
NORM = [(re.compile(r"0x[0-9a-fA-F]+"), "<地址>"), (re.compile(r"\d+"), "<n>")]


def parse_tz(s):
    s = (s or "").strip().upper()
    if s in ("Z", "UTC", "GMT"):
        return datetime.timedelta(0)
    m = re.fullmatch(r"([+-])(\d{1,2}):?(\d{2})?", s)
    if not m:
        raise ValueError("时区写法不对：%r（写成 UTC、+9、+09:00、-5）" % s)
    d = datetime.timedelta(hours=int(m.group(2)), minutes=int(m.group(3) or 0))
    return d if m.group(1) == "+" else -d


def read_lines(path):
    raw = open(path, "rb").read()
    for enc in ("utf-8-sig", "utf-8", "cp932", "gbk"):
        try:
            return raw.decode(enc).splitlines()
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace").splitlines()


def load(spec, default_tz, out_tz):
    path, _, tz = spec.partition("@")
    tz = parse_tz(tz) if tz else default_tz
    events, no_ts, zoned = [], 0, 0
    last = None
    for i, line in enumerate(read_lines(path), 1):
        m = TS.search(line[:40])
        if not m:
            if last is not None and line.strip():     # 没有时间的行（Traceback 之类）跟着上一条
                events.append((last, path, i, line))
            else:
                no_ts += 1
            continue
        y, mo, d, h, mi, s, frac, zone = m.groups()
        t = datetime.datetime(int(y), int(mo), int(d), int(h), int(mi), int(s), int((frac or "0").ljust(6, "0")[:6]))
        src_tz = parse_tz(zone) if zone else tz
        if zone:
            zoned += 1
        t = t - src_tz + out_tz
        last = t
        events.append((t, path, i, line))
    return events, no_ts, tz, zoned


def short(path):
    return path.replace("\\", "/").split("/")[-1]


def main():
    ap = argparse.ArgumentParser(description="几个日志按时间合并", epilog=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+", help="日志文件，可以在后面加 @时区")
    ap.add_argument("--tz", default="+9", help="不写时区的文件按这个算，输出也用这个（默认 +9）")
    ap.add_argument("--grep", help="只显示匹配这个正则的行")
    ap.add_argument("--around", help="以匹配这个正则的行为中心")
    ap.add_argument("--from", dest="from_", help="--around 只在这个文件里找中心事件")
    ap.add_argument("--before", type=float, default=10, help="中心事件之前几秒（默认 10）")
    ap.add_argument("--after", type=float, default=0, help="中心事件之后几秒（默认 0）")
    ap.add_argument("--max", type=int, default=15, help="最多显示几个中心事件的上下文（统计不受影响）")
    ap.add_argument("-i", "--ignore-case", action="store_true")
    a = ap.parse_args()
    try:
        out_tz = parse_tz(a.tz)
        allev, info = [], []
        for spec in a.files:
            ev, no_ts, tz, zoned = load(spec, out_tz, out_tz)
            allev += ev
            how = "时间自带时区，按自带的换算" if zoned and zoned >= len(ev) * 0.9 else "按 UTC%s 读" % ("%+g" % (tz.total_seconds() / 3600))
            info.append("%s：%d 行有时间（%s）%s" % (short(spec.partition("@")[0]), len(ev), how, "，%d 行没认出时间" % no_ts if no_ts else ""))
    except (ValueError, OSError) as e:
        sys.exit(str(e))
    allev.sort(key=lambda e: e[0])
    print("合并了 %d 个文件，时间统一换成 UTC%s：" % (len(a.files), "%+g" % (out_tz.total_seconds() / 3600)))
    print("\n".join("  " + x for x in info))
    if allev:
        print("  时间范围：%s ～ %s" % (allev[0][0], allev[-1][0]))
    flags = re.I if a.ignore_case else 0
    fmt = lambda e: "%s  [%s:%d] %s" % (e[0].strftime("%m-%d %H:%M:%S.%f")[:-3], short(e[1]), e[2], e[3].strip()[:160])  # noqa
    if a.around:
        rx = re.compile(a.around, flags)
        centers = [k for k, e in enumerate(allev) if rx.search(e[3]) and (not a.from_ or short(e[1]) == short(a.from_))]
        print("\n「%s」一共 %d 次。" % (a.around, len(centers)))
        last_before = collections.Counter()
        nothing = 0
        times = [e[0] for e in allev]
        import bisect
        for n, k in enumerate(centers):
            c = allev[k]
            lo = bisect.bisect_left(times, c[0] - datetime.timedelta(seconds=a.before))
            hi = bisect.bisect_right(times, c[0] + datetime.timedelta(seconds=a.after))
            others = [e for e in allev[lo:k] if e[1] != c[1]]
            if others:
                msg = others[-1][3]
                m = TS.search(msg[:40])
                body = msg[m.end():] if m else msg
                for pat, rep in NORM:
                    body = pat.sub(rep, body)
                last_before["%s：%s" % (short(others[-1][1]), " ".join(body.split())[:80])] += 1
            else:
                nothing += 1
            if n < a.max:
                print("\n--- 第 %d 次：%s" % (n + 1, fmt(c)))
                for e in allev[lo:hi]:
                    if e is not c:
                        print("    " + ("前 " if e[0] <= c[0] else "后 ") + fmt(e))
        print("\n## 统计：每次之前 %g 秒内，别的日志里最后一条是什么" % a.before)
        for k, v in last_before.most_common(10):
            print("- %d 次  %s" % (v, k))
        print("- %d 次  （之前 %g 秒内别的日志里什么都没有）" % (nothing, a.before))
        return
    rows = [e for e in allev if not a.grep or re.search(a.grep, e[3], flags)]
    print("\n%d 行%s：" % (len(rows), "（匹配 %s）" % a.grep if a.grep else ""))
    for e in rows[:200]:
        print(fmt(e))
    if len(rows) > 200:
        print("…（只显示前 200 行，加 --grep 缩小范围）")


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa
        pass
    main()
