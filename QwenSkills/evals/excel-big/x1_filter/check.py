# -*- coding: utf-8 -*-
import csv
import io
from evalkit import Check, near, num

c = Check()

a = c.json("answer.json") or {}
a = a if isinstance(a, dict) else {}
c.ok("重故障 51 条（没把隐藏的旧版表算进去）", num(a.get("count")) == 51, a.get("count"))
got = sorted(str(x).strip() for x in a.get("flow_codes", [])) if isinstance(a.get("flow_codes"), list) else []
c.ok("带「流量」的重故障是这 8 条", got == ['ALM2000', 'ALM2016', 'ALM2112', 'ALM2120', 'ALM2128', 'ALM2152', 'ALM2224', 'ALM2232'], got)
c.done()
