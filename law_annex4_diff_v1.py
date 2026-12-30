"""시행령 별표 4 신구대비표 v1 — 앱의 '법령 개정' 알림과 '변경 내역'에 쓰는 자료를 만든다.

law_history_sources_v1에 모인 시행령 원문(공포·예정본 포함)의 별표 4를 시행일 순서로 견주어
글이 실제로 바뀐 조항만 law_auto_v1/annex4.json에 적는다. 번호만 밀린 조항은 바뀐 것으로 보지 않는다.
law_auto_apply_v1.py가 매일 끝에 부르며, 여기서 오류가 나도 설치기준 자동 반영에는 영향이 없다.
단독 실행: python3 law_annex4_diff_v1.py
"""
import difflib, json, os, re
import xml.etree.ElementTree as ET

LAW = '소방시설 설치 및 관리에 관한 법률 시행령'
SINCE = '20221201'  # 현행 체계(별표 4)가 시작된 날
LEVELS = (r'^(\d+)\.\s', r'^([가-하])\.\s', r'^(\d+)\)\s', r'^([가-하])\)\s')

norm = lambda s: re.sub(r'\s', '', s)


def annex4(path):
    root = ET.parse(path).getroot()
    text = ''
    for b in root.iter('별표단위'):
        if (b.findtext('별표번호') or '').lstrip('0') == '4' and (b.findtext('별표가지번호') or '00') in ('00', '') \
                and '소방시설의 종류' in (b.findtext('별표제목') or ''):
            text = b.findtext('별표내용') or ''
            break
    lines = [re.sub(r'\s+', ' ', l).strip() for l in text.split('\n')]
    prose = [' '.join((e.text or '').split()) for t in ('조문내용', '항내용', '호내용', '목내용') for e in root.iter(t)]
    return [l for l in lines if l], prose, (root.findtext('.//제개정구분') or '').strip()


class Words:
    """원문은 칸 너비에서 줄이 끊겨 낱말 중간도 잘린다. 줄 안쪽의 낱말을 근거로 띄어쓰기를 되살린다."""

    def __init__(self):
        self.one, self.two = set(), set()

    def learn(self, line, whole=False):
        w = line.split(' ')
        w = w if whole else w[1:-1]
        self.one.update(w)
        self.two.update(zip(w, w[1:]))

    def join(self, a, b):
        x, y = a.split(' ')[-1], b.split(' ')[0]
        stem = re.split(r'[(,.]', y)[0]
        if x + y in self.one or (x + stem) in self.one:
            return a + b
        if re.match(r'(?:청장|본부장|서장)', y):  # 국가유산|청장
            return a + b
        if (x, y) in self.two:
            return a + ' ' + b
        if any(w.startswith(x + y[:2]) for w in self.one):
            return a + b
        return a + (' ' if x in self.one else '') + b


def items(lines, words):
    out, head, note = [], {}, False
    for l in lines:
        if re.match(r'^비고', l):
            note, head = True, {}
            l = re.sub(r'^비고\s*', '', l)
            if not l:
                continue
        for lv, p in enumerate(LEVELS):
            m = re.match(p, l)
            if m:
                head = {k: v for k, v in head.items() if k < lv}
                body = l[m.end():]
                head[lv] = (m.group(1), len(out))
                ref = ('비고 ' if note else '') + ''.join(
                    ('제%s호', '%s목', '%s)', '%s)')[k] % head[k][0] for k in sorted(head))
                top = head.get(1, head.get(0))
                out.append({'ref': ref, 'top': None if note else (top[1] if top else None), 'cat': head.get(0, (0, 0))[1], 'text': body})
                break
        else:
            if out:
                out[-1]['text'] = words.join(out[-1]['text'], l)
    return out


def facility(it, all_items):
    if it['top'] is None:
        return '비고'
    for t in (all_items[it['top']]['text'], all_items[it['cat']]['text']):
        m = re.match(r'^(?:화재안전기준에 따라\s*)?([^,()]{2,24}?)(?:를|을|는|은)\s', t) or re.match(r'^([^,()\d]{2,24}?)\s*(?::|$)', t)
        if m and re.search(r'(?:설비|기구|등|경보기|감지기|시설|장치|유도표지)$', m.group(1)):
            return re.sub(r'^소화용수설비(?=.)', '', m.group(1))
    return all_items[it['cat']]['text'].split(' ')[0]


def mark(a, b):
    """바뀐 낱말을 [[ ]]로 감싼다."""
    x, y = a.split(' '), b.split(' ')
    oa, ob = [], []
    for op, i, j, k, l in difflib.SequenceMatcher(None, x, y, autojunk=False).get_opcodes():
        p, q = ' '.join(x[i:j]), ' '.join(y[k:l])
        if op == 'equal' or norm(p) == norm(q):
            oa.append(p); ob.append(q)
        else:
            if p: oa.append('[[' + p + ']]')
            if q: ob.append('[[' + q + ']]')
    return ' '.join(filter(None, oa)), ' '.join(filter(None, ob))


def compare(A, B):
    # 시설별로 견준다. 같은 문장이 다른 시설에도 있으면(예: 터널 500m) 바뀐 것을 놓치기 때문
    ka, kb = {(facility(i, A), norm(i['text'])) for i in A}, {(facility(i, B), norm(i['text'])) for i in B}
    old = [i for i in A if (facility(i, A), norm(i['text'])) not in kb]
    new = [i for i in B if (facility(i, B), norm(i['text'])) not in ka]
    pairs = []
    for i, o in enumerate(old):
        for j, n in enumerate(new):
            if facility(o, A) != facility(n, B):
                continue
            s = difflib.SequenceMatcher(None, norm(o['text']), norm(n['text']), autojunk=False).ratio()
            s += .25 if o['ref'] == n['ref'] else 0
            if s >= .55:
                pairs.append((s, i, j))
    left, right = {}, {}
    for s, i, j in sorted(pairs, reverse=True):
        if i not in left and j not in right:
            left[i], right[j] = j, i
    rows = []
    for j, n in enumerate(new):
        if j in right:
            a, b = mark(old[right[j]]['text'], n['text'])
            rows.append([facility(n, B), n['ref'], a, b])
        else:
            rows.append([facility(n, B), n['ref'], '', n['text']])
    for i, o in enumerate(old):
        if i not in left:
            rows.append([facility(o, A), o['ref'], o['text'], ''])
    order = {'변경': 0, '신설': 1, '삭제': 2}
    return sorted(rows, key=lambda r: order[kind(r)])


def kind(r):
    return '신설' if not r[2] else '삭제' if not r[3] else '변경'


def build(root='.'):
    src = os.path.join(root, 'law_history_sources_v1')
    vs = [v for v in json.load(open(os.path.join(src, 'index.json'), encoding='utf-8'))['versions']
          if v.get('name') == LAW and str(v.get('date', '')) >= SINCE and v.get('source')]
    vs.sort(key=lambda v: (v['date'], int(v.get('master') or 0)))
    raw, words = [], Words()
    for v in vs:
        lines, prose, how = annex4(os.path.join(src, v['source']))
        for l in lines: words.learn(l)
        for l in prose: words.learn(l, True)
        if len(lines) < 100:  # 별표를 못 읽은 판은 건너뛴다(통째로 삭제된 것처럼 보이는 일을 막음)
            print('건너뜀(별표 4 없음):', v['date'])
            continue
        raw.append((v['date'], lines, how))
    out, prev = [], None
    for date, lines, how in raw:
        cur = items(lines, words)
        if prev is not None:
            rows = compare(prev, cur)
            if rows:
                day = '%s-%s-%s' % (date[:4], date[4:6], date[6:])
                out.append({'day': day, 'how': how, 'rows': rows})
        prev = cur
    out.sort(key=lambda x: x['day'], reverse=True)
    return {'schemaVersion': 1, 'law': LAW, 'annex': '별표 4', 'versions': out}


def write(root='.'):
    data = json.dumps(build(root), ensure_ascii=False, indent=1) + '\n'
    path = os.path.join(root, 'law_auto_v1', 'annex4.json')
    if os.path.exists(path) and open(path, encoding='utf-8').read() == data:
        return False
    open(path, 'w', encoding='utf-8').write(data)
    return True


if __name__ == '__main__':
    print('변경됨' if write(os.environ.get('LAW_AUTO_ROOT', '.')) else '변경 없음')
