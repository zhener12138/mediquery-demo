# -*- coding: utf-8 -*-
"""修 sync_aliases：只导出「前面文件里没有的」别名。

## 踩到的错

    ERROR 1062 Duplicate entry '鼻子堵' for key 'symptom_alias.uk_alias'

真实库是「在线增量加出来的」，里面同时躺着：
  * seed-knowledge.sql 本来就有的 601 条人工别名；
  * seed-knowledge-extra.sql 里第三轮追加的几条；
  * qwen-plus 生成、过滤后留下的那批。

把全部 2602 条原样导回 seed-kg.sql 末尾，等于把前两个文件已经插过的再插一遍。
`uk_alias` 是全局唯一，必撞。

## 改法

先从前两个 seed 文件里把已有的别名名字全部解析出来，导出时跳过它们。
这样一个别名在整条灌库链路上只出现一次，文件顺序也不再敏感。
"""
import io
import re
import subprocess

SEED = r'E:\JavaAIProject\mediquery-demo\backend\src\main\resources\db\seed-kg.sql'
DB = r'E:\JavaAIProject\mediquery-demo\backend\src\main\resources\db'
EARLIER = [DB + r'\seed-knowledge.sql', DB + r'\seed-knowledge-extra.sql']
MARKER = '-- ---------- 症状别名（'

# (symptom_id, 'alias', weight) —— 兼容单行与多行两种写法的元组
TUPLES = re.compile(r"\(\s*(\d+)\s*,\s*'((?:[^']|'')*)'\s*,\s*[\d.]+\s*\)")


def mysql(sql):
    p = subprocess.run(
        ['mysql', '-uroot', '-p123456', '-N', '--default-character-set=utf8mb4', 'mediquery', '-e', sql],
        capture_output=True)
    if p.returncode != 0:
        raise SystemExit('mysql 失败: ' + p.stderr.decode('utf-8', 'replace'))
    return p.stdout.decode('utf-8')


def q(v):
    return "'" + v.replace('\\', '\\\\').replace("'", "''") + "'"


def aliases_already_inserted():
    """前两个文件里 INSERT 进 symptom_alias 的别名名字。"""
    names = set()
    for path in EARLIER:
        text = io.open(path, encoding='utf-8').read()
        for chunk in re.split(r'INSERT INTO `symptom_alias`', text)[1:]:
            body = chunk.split(';', 1)[0]
            for m in TUPLES.finditer(body):
                names.add(m.group(2).replace("''", "'"))
    return names


def build_block(rows):
    chunks = []
    CHUNK = 500
    for start in range(0, len(rows), CHUNK):
        part = rows[start:start + CHUNK]
        chunks.append(
            'INSERT INTO `symptom_alias` (`symptom_id`, `alias`, `weight`) VALUES\n'
            + ',\n'.join('(%d, %s, %s)' % (a, q(b), c) for a, b, c in part) + ';')
    return (
        '\n\n' + MARKER + '%d 条，生成批次，从真实库导出） ----------\n' % len(rows)
        + '-- 人工精修那批在 seed-knowledge.sql 里，第三轮在 seed-knowledge-extra.sql 里，\n'
          '-- 本段只放前两个文件没有的（uk_alias 全局唯一，重复会撞车）。\n'
          '-- 由 tools/kb/sync_aliases.py 生成，必须在 import_kg.py 之后跑。\n'
        + '\n'.join(chunks) + '\n'
    )


def main():
    have = aliases_already_inserted()
    print('前两个文件已有别名 %d 条' % len(have))

    rows = []
    skipped = 0
    for line in mysql('SELECT symptom_id, alias, weight FROM symptom_alias ORDER BY symptom_id, id').splitlines():
        parts = line.split('\t')
        if len(parts) != 3:
            continue
        alias = parts[1]
        if alias in have:
            skipped += 1
            continue
        rows.append((int(parts[0]), alias, parts[2]))

    print('可写入 %d 条，跳过已有 %d 条' % (len(rows), skipped))
    if not rows:
        raise SystemExit('没有可写入的别名，先确认 import_kg.py 已经跑过')

    seed = io.open(SEED, encoding='utf-8').read()
    idx = seed.find(MARKER)
    if idx >= 0:
        seed = seed[:idx].rstrip()
        print('已有别名段，先移除再重建')

    seed = seed.rstrip() + build_block(rows)
    io.open(SEED, 'w', encoding='utf-8', newline='\n').write(seed)

    uniq = len({b for _, b, _ in rows})
    print('写入 %d 条，去重后 %d' % (len(rows), uniq))
    assert uniq == len(rows), '别名有重复，uk_alias 会撞车'
    assert not (uniq & 0 and False)


if __name__ == '__main__':
    main()
