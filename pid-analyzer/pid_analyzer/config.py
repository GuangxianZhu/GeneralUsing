"""默认配置。用 JSON 文件覆盖：python -m pid_analyzer 图纸.pdf --config my.json

带 _u 的长度以“文字行高”为单位（自动取页面上文字行高的中位数），图纸缩放后不用改。
"""
from __future__ import annotations

import copy
import json

DEFAULT = {
    "tol": 0.7,                      # 两个图元相距多少 pt 以内算“碰到”
    "unit": None,                    # 文字行高（pt）。None = 自动
    "text": {"min_h": 2.5, "max_h": 30.0},
    "fonts": [],                     # 额外的字体文件路径（用来认轮廓文字）
    "fonts_exclude": [],
    "long_wire_u": 6.0,              # 比这长的横竖线一定是管线
    "symbol_max_u": 14.0,            # 小符号的最大边长
    "stem_u": 2.4,                   # 阀体到执行器的连杆最长多少
    "bar_u": 2.8,                    # 符号上的短横杠（单向阀挡板等）最长多少
    "margin_u": 2.5,                 # 符号附件允许超出符号外接框多少
    "hop_u": 3.0,                    # 跨线弧的最大跨度
    "dot_u": 1.5,                    # 接头圆点的最大直径
    "arrow_u": 4.0,                  # 箭头的最大边长
    "tag_dist_u": 4.5,               # 位号离符号最远多少
    "label_dist_u": 7.0,             # 管头的名称文字离管头最远多少
    "tag_patterns": ["^[A-Z]{1,4}-?[0-9]{1,4}[A-Z]?$"],
    "classes": {                     # 位号前缀 -> 设备类别
        "valve": ["AV", "MV", "FCV", "PCV", "RG", "NV", "V"],
        "check_valve": ["CV"],
        "pump": ["P"],
        "sensor": ["PS", "FS", "LS", "TS", "PI", "TI", "LI", "FI", "PG", "FIC", "TIC", "LIC", "PIC", "FT", "PT", "TT", "LT"],
        "filter": ["FL", "F"],
        "heater": ["HE", "H", "E"],
        "tank": ["T", "TK"],
    },
    "closable": ["valve"],           # 哪些类别可以在“关阀影响”里被关掉
    "sources": ["DIW", "HDIW", "N2", "CDA", "AIR", "CHEM", "SUPPLY"],
    "sinks": ["DRAIN", "DR", "EXH", "VENT", "WASTE"],
    "offpage_code": "^([A-Z][0-9]{0,2}):",   # 跨页连接符里的配对编号
    "diff_ignore": ["MV", "CV", "FL", "PG", "RG"],  # 对表时不报“表里没有”的前缀
}


def load_config(path=None, overrides=None):
    cfg = copy.deepcopy(DEFAULT)
    for src in (json.load(open(path, encoding="utf-8")) if path else None, overrides):
        if not src:
            continue
        for k, v in src.items():
            if isinstance(v, dict) and isinstance(cfg.get(k), dict):
                cfg[k].update(v)
            else:
                cfg[k] = v
    return cfg
