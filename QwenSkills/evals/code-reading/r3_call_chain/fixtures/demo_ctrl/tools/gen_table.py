"""警报一览表を生成するツール"""
import re


def parse(path):
    out = []
    for line in open(path, encoding="cp932"):
        m = re.match(r"#define\s+(ALM_\w+)\s+(0x[0-9A-Fa-f]+)", line)
        if m:
            out.append((m.group(1), int(m.group(2), 16)))
    return out


class Table:
    def __init__(self, rows):
        self.rows = rows

    def to_csv(self):
        return "\n".join("%s,%d" % r for r in self.rows)


if __name__ == "__main__":
    print(Table(parse("src/alarm/alarm_def.h")).to_csv())
