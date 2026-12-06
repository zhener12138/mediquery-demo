# -*- coding: utf-8 -*-
"""诊断「嘴里长了个溃疡，疼得吃不下饭」为什么排成三个无关溃疡病。

复刻 SymptomNormalizer 的归一化（别名最长匹配 + 虚词夹字松散匹配）与
DiseaseScorer 的分层排序，输出实际命中的症状与每个候选的命中明细。
"""
import io
import re
import subprocess
import sys
from collections import defaultdict

DB = "mediquery"
TEXT = "嘴里长了个溃疡，疼得吃不下饭"

GAP_ALLOWED = ("了着过得的地个只些点儿一两三四几半里外上下中内前后边"
               "是有很太都也还就又再才刚一直点儿种样么之其该把被让给对从向于"
               "长出起"
               "月日天周年")
MAX_GAP = 3
NEGATIONS = ["没有", "没", "不", "无", "否认", "未", "从未"]
DOUBLE = ["不排除", "无法排除", "不能排除", "难以排除", "不否认", "未排除"]
PUNCT = "，。、；！？,.!?;：\n\r"


def sql(q):
    p = subprocess.run(["mysql", "-uroot", "-p123456", "-N", DB, "-e", q],
                       capture_output=True)
    out = p.stdout.decode("utf-8", "replace")
    return [line.rstrip("\r") for line in out.split("\n") if line.strip("\r")]


def load_vocab():
    rows = sql("SELECT s.id, s.name, a.alias, a.weight FROM symptom s "
               "JOIN symptom_alias a ON a.symptom_id=s.id WHERE s.status=1")
    vocab = []
    for row in rows:
        parts = row.split("\t")
        if len(parts) != 4:
            continue
        sid, name, alias, weight = parts
        vocab.append((int(sid), name, alias, float(weight)))
    names = sql("SELECT id, name FROM symptom WHERE status=1")
    for row in names:
        parts = row.split("\t")
        if len(parts) != 2:
            continue
        vocab.append((int(parts[0]), parts[1], parts[1], 1.00))
    vocab.sort(key=lambda v: (-len(v[2]), -v[3]))
    return vocab


def is_negated(text, idx):
    start = idx
    while start > 0 and text[start - 1] not in PUNCT:
        start -= 1
    window = text[start:idx]
    for d in DOUBLE:
        window = window.replace(d, "")
    return any(n in window for n in NEGATIONS)


def normalize(text, vocab):
    taken = [False] * len(text)
    hits = {}

    def overlaps(s, e):
        return any(taken[i] for i in range(max(0, s), min(len(taken), e)))

    def mark(s, e):
        for i in range(max(0, s), min(len(taken), e)):
            taken[i] = True

    def collect(sid, name, matched, weight, loose):
        prev = hits.get(sid)
        if prev is None or weight > prev["weight"]:
            hits[sid] = {"name": name, "matched": matched,
                         "weight": weight, "loose": loose}

    for sid, name, token, weight in vocab:
        matched_exactly = False
        idx = text.find(token)
        while idx >= 0:
            end = idx + len(token)
            matched_exactly = True
            if not overlaps(idx, end) and not is_negated(text, idx):
                mark(idx, end)
                collect(sid, name, text[idx:end], weight, False)
            idx = text.find(token, idx + 1)
        if matched_exactly or len(token) < 2:
            continue
        # 松散：前缀 + 夹字 + 后缀
        max_gap = 2 if len(token) == 2 else MAX_GAP
        found = False
        for prefix_len in range(len(token) - 1, 0, -1):
            prefix = token[:prefix_len]
            suffix = token[prefix_len:]
            start = text.find(prefix)
            while start >= 0 and not found:
                after = start + prefix_len
                for gap in range(1, max_gap + 1):
                    s2 = after + gap
                    e2 = s2 + len(suffix)
                    if e2 > len(text):
                        break
                    if text[s2:e2] != suffix:
                        continue
                    if overlaps(start, e2):
                        break
                    if any(text[i] not in GAP_ALLOWED for i in range(after, s2)):
                        continue
                    if is_negated(text, start):
                        break
                    mark(start, e2)
                    collect(sid, name, text[start:e2], weight, True)
                    found = True
                    break
                start = text.find(prefix, start + 1)
            if found:
                break
    return hits


def main():
    vocab = load_vocab()
    hits = normalize(TEXT, vocab)
    lines = ["vocab=%d" % len(vocab), "text=%s" % TEXT, "--- 归一命中 ---"]
    for sid, h in sorted(hits.items()):
        lines.append("  %6d %-14s matched=%-14s w=%.2f loose=%s"
                     % (sid, h["name"], h["matched"], h["weight"], h["loose"]))
    ids = ",".join(str(i) for i in hits)
    if not ids:
        lines.append("  (无命中)")
    else:
        rows = sql("SELECT ds.illness_id, i.name, i.data_source, ds.symptom_id, "
                   "ds.weight, ds.is_cardinal FROM disease_symptom ds "
                   "JOIN illness i ON i.id=ds.illness_id "
                   "WHERE i.deleted=0 AND i.status=1 AND ds.symptom_id IN (%s) "
                   "ORDER BY i.data_source, ds.illness_id" % ids)
        agg = defaultdict(lambda: {"name": "", "src": "", "hits": []})
        for row in rows:
            p = row.split("\t")
            if len(p) != 6:
                continue
            iid, name, src, sid, w, card = p
            e = agg[(iid, name, src)]
            e["hits"].append((int(sid), float(w), card == "1"))
        lines.append("--- 候选（按层） ---")
        for (iid, name, src), e in sorted(agg.items(), key=lambda kv: (kv[0][2], kv[0][0])):
            detail = []
            score = 0.0
            for sid, w, card in e["hits"]:
                h = hits.get(sid, {})
                detail.append("%s(w=%.2f,c=%s)" % (h.get("name", sid), w, card))
                score += w
            lines.append("  %-8s %-3s %6s %-22s hits=%d sum=%.2f %s"
                         % (src, "", iid, name, len(e["hits"]), score, " ".join(detail)))
    io.open(r"E:\JavaAIProject\_kg\why_oral.txt", "w", encoding="utf-8",
            newline="\n").write("\n".join(lines))
    sys.stdout.buffer.write(("\n".join(lines) + "\n").encode("utf-8"))


if __name__ == "__main__":
    main()
