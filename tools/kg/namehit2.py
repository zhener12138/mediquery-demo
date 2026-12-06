# -*- coding: utf-8 -*-
"""名称命中豁免的第二版口径：整名命中 或 词长>=3。

第一版（词长>=3）能压住噪声里的「阴茎」→阴茎癌，
但会误杀 c55「查出乙肝好多年了」→乙肝 —— 「乙肝」两个字就是完整病名，
病人原话说出病名的时候不该被当作噪声。

所以豁免拆成两条：
  a) 命中的词 == 疾病名（整名说出，不管几个字）
  b) 命中的词长 >= 3（够具体，如「偏头痛」「口腔溃疡」）
两条都不满足就仍走密度门槛。

对比三档：current / kw3 / exact-or-kw3。
"""
import io
import json
import sys

sys.path.insert(0, r"E:\JavaAIProject\_kg")
import namehit as N  # noqa: E402

RULES = ("current", "kw3", "exact")


def keep_exact(total, name_hit, best_kw, disease_name, nkw):
    if total <= 0:
        return False
    if name_hit and (best_kw == disease_name or len(best_kw) >= 3):
        return True
    return total / max(nkw, 1) >= N.MIN_HIT_DENSITY


def keep_for(rule, total, name_hit, best_kw, disease_name, nkw):
    if rule == "exact":
        return keep_exact(total, name_hit, best_kw, disease_name, nkw)
    return N.keep(total, name_hit, best_kw, nkw, rule)


def rank(rule, text, diseases):
    kws = N.tokenize(text)
    ranked = []
    for d in diseases:
        t, nh, bk = N.score_one(d, kws)
        if keep_for(rule, t, nh, bk, d["name"], len(kws)):
            ranked.append((t, d["name"]))
    ranked.sort(key=lambda x: -x[0])
    return [n for _, n in ranked[:3]]


def main():
    diseases = N.load_diseases()
    cases = json.loads(io.open(
        r"E:\JavaAIProject\mediquery-demo\backend\src\test\resources\eval\retrieval-cases.json",
        encoding="utf-8").read())
    out = []

    for rule in RULES:
        noise = rank(rule, N.NOISE, diseases)
        hit3, rr, total = 0, 0.0, 0
        for c in cases:
            expect = c.get("expectDiseases") or []
            if not expect:
                continue
            total += 1
            top = rank(rule, c["complaint"], diseases)
            if any(e in top for e in expect):
                hit3 += 1
            for i, n in enumerate(top, 1):
                if n in expect:
                    rr += 1.0 / i
                    break
        out.append("%-8s noise=%-46s Recall@3=%.3f (%d/%d) MRR=%.3f"
                   % (rule, str(noise[:3]), hit3 / total, hit3, total, rr / total))

    io.open(r"E:\JavaAIProject\_kg\namehit2.txt", "w", encoding="utf-8",
            newline="\n").write("\n".join(out))
    sys.stdout.buffer.write(("\n".join(out) + "\n").encode("utf-8"))


if __name__ == "__main__":
    main()
