#!/usr/bin/env python3
"""Prepare a local handoff, preserve a first pass, release feedback, check coverage."""
import argparse
import json
import os
from pathlib import Path
import re
import sys
import tempfile

HERE = Path(__file__).resolve().parents[1]
CODES = [f"{group}.{i}" for group, size in enumerate((3, 4, 3, 4, 3, 1), 1)
         for i in range(1, size+1)]
STATES = ("发现", "未见", "待核", "不适用")
REF = re.compile(r"(?<![A-Za-z0-9])E[1-9]\d*(?![A-Za-z0-9])")

def require(ok, reason):
    if not ok:
        raise ValueError(reason)

def load(path):
    return json.loads(path.read_text(encoding="utf-8"))

def write(path, body):
    with path.open("x", encoding="utf-8") as out:
        out.write(body.rstrip()+"\n")

def read_packet():
    data = json.load(sys.stdin)
    require(isinstance(data, dict) and set(data) == {"scope","limits","records","feedback"},
            "输入仅含 scope、limits、records、feedback")
    for key in ("scope","limits"):
        require(isinstance(data[key], str) and data[key].strip(), "须说明 "+key)
    for key, width, prefix in [("records",3,"E"), ("feedback",2,"F")]:
        rows = data[key]
        require(isinstance(rows,list), key+" 需要数组")
        for idx, row in enumerate(rows,1):
            require(isinstance(row,list) and len(row)==width and
                    all(isinstance(x,str) and x.strip() for x in row) and
                    row[0]==f"{prefix}{idx}", f"{key} 第 {idx} 行格式或编号不符")
    require(data["records"], "至少提供一条可定位的现场材料")
    return data

def prepare():
    data = read_packet()
    feedback = data.pop("feedback")
    root = Path(tempfile.mkdtemp(prefix="review-agent-")).resolve()
    public = root/"case"
    public.mkdir(mode=0o700)
    write(root/"feedback.json", json.dumps(feedback, ensure_ascii=False, indent=2))
    write(public/"evidence.json", json.dumps(data, ensure_ascii=False, indent=2))
    print(public)

def case_data(case):
    require(case and case.name=="case" and case.parent.name.startswith("review-agent-"),
            "请指定 prepare 返回的本次 case 绝对路径")
    ev = load(case/"evidence.json")
    return {r[0] for r in ev["records"]}

def check_refs(body, allowed):
    used = set(REF.findall(body))
    require(used, "至少引用一条现场编号 E1 等")
    require(used <= allowed, "未知证据编号 "+str(sorted(used-allowed)))

def validate(body, evidence, feedback):
    check_refs(body, evidence)
    matches = re.findall(r"^(发现|未见|待核|不适用)[：:]([^\n]*)", body, re.M)
    require(len(matches)==4 and set(k for k,_ in matches)==set(STATES),
            "覆盖区须四行，行首依次为 发现、未见、待核、不适用，后跟冒号及编号或无")
    seen = []
    for _, raw in matches:
        if raw.strip() in ("无","—","-"):
            continue
        seen.extend(re.split(r"[，、,\s]+",raw.strip()))
    unknown = sorted(set(seen)-set(CODES))
    missing = sorted(set(CODES)-set(seen))
    repeat = sorted({k for k in seen if seen.count(k)>1})
    require(not (missing or repeat or unknown),
            f"覆盖区缺少 {missing}，重复 {repeat}，未知符号 {unknown}")
    rows = re.findall(r"^(F[1-9]\d*)[：:]\s*([^\n]+)", body, re.M)
    require(sorted(k for k,_ in rows)==sorted(f[0] for f in feedback),
            "逐条核实反馈，每项一行，以 F1：等开头，不能漏项、重复或新增编号")
    for ident, row in rows:
        require(any(s in row for s in ("属实","部分属实","不支持","无法判断")), ident+" 缺核实结论")
        require(REF.search(row) or "无法判断" in row, ident+" 需要现场证据")
    if not feedback:
        require("无执行反馈" in body, "没有反馈时写明无执行反馈")
    for h in ("材料与限制","外审发现","反馈核实","改进与复测","覆盖"):
        require("## "+h in body, "缺少二级标题 "+h)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=("prepare","record","release","finish"))
    parser.add_argument("case", nargs="?", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    if args.step=="prepare":
        return prepare()
    case = args.case.resolve() if args.case else None
    allowed = case_data(case)
    first = case/"initial.md"
    revealed = case/"feedback.json"
    if args.step=="record":
        body = sys.stdin.read().strip()
        check_refs(body,allowed)
        require(not re.search(r"(?<![A-Za-z0-9])F[1-9]\d*[：:]",body), "初审不能含执行反馈条目")
        write(first,body)
        print("初审已记录",first)
        return
    require(first.is_file() and first.stat().st_size, "尚未记录独立初审")
    if args.step=="release":
        if not revealed.exists():
            write(revealed,(case.parent/"feedback.json").read_text(encoding="utf-8"))
        print("已交付反馈",revealed)
        return
    require(revealed.is_file(), "原对话尚未交付执行反馈")
    body = sys.stdin.read().strip()
    validate(body,allowed,load(revealed))
    write(case/"report.md",body)
    print("报告已保存，编号检查通过",case/"report.md")

if __name__=="__main__":
    try:
        main()
    except (OSError,ValueError,KeyError,TypeError) as exc:
        sys.exit("review-agent: "+str(exc))
