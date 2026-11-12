#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
mermaid flowchart 子集的金标产地：`tests/data/mermaid/idx.bin`。

★为什么这里必须站着**第二个实现**：本仓没有 mermaid 裁判（mmdc / puppeteer /
@mermaid-js 全未安装，实测记在账本 T-DOC-MERMAID-JUDGE），于是「BS 侧解析得对不对」
只剩两种可能的证据 —— ①本实现自己打印一遍自己比（**自我实现**，等于没有判据），
②按文法**独立**再写一遍（本文件）。走 ②：本 Python 件从 mermaid 的公开文法写，
**不读 BS 的任何输出**，它产三样东西：

  · `canon` —— 规范形文本（本文件自己的 canonicalize 产的，不是 BS 产的）；
  · `nn/nb/ns` —— 结构计数（语句位上 node / edge / subgraph 三类 MAP 的**全树**个数，
    ★边里内联的 from/to **不**算 node —— 与 BS 侧「走 stmt 链按 #name 数」同一口径）；
  · `wantcode` —— 拒档夹具的期望负码（下表每行**人填**，参考实现只负责复核）。

★落盘前三道自证（die 而不是静默）：
  1) `canonicalize(parse(canon)) == canon` —— 规范形是**不动点**；否则门禁的「幂等」
     那格判的是我这里的笔误，而不是 BS 的实现；
  2) `structure(parse(src)) == structure(parse(canon))` —— 规范形**不减语义**
     （这条最贵：它把「链式合并写法丢了信息」拦在**产地**，不靠门禁的红字）；
  3) 拒档夹具的 src **不能**被参考实现解析成功，且读出的码要等于表里登记的那一个 ——
     一条其实解析得动的「拒档」会把 BS 逼成假红，一个读歪的码会把「拒得起」
     悄悄换成「拒了别的」。

容器：小端；`'MMIX' + n` 头，n 条 48 字节定长记录，其后是文本区（src|canon 交替，
★存**原文字节**，不做 NUL 假定 —— 拒档夹具里有 600 字符长的 id）。

@usage: python3 tests/tools/make_mermaid_fixtures.py
@related: tests/cases/mermaid.bs, L4-domain/codec/document/mermaid.bs
"""
import os
import re
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT_DIR = os.path.join(ROOT, 'tests', 'data', 'mermaid')
IDX = os.path.join(OUT_DIR, 'idx.bin')

NAME_LEN = 24
HDR = struct.Struct('<4sI')
RECR = struct.Struct('<%dsIIIIiIII' % NAME_LEN)   # name,so,sl,co,cl,code,nn,nb,ns

SHAPES = {'rect': ('[', ']'), 'round': ('(', ')'), 'diamond': ('{', '}'),
          'circle': ('((', '))')}
LINES = {'arrow': '-->', 'plain': '---', 'dotted': '-.->', 'thick': '==>'}
# 中缀标签的包裹写法。★与 BS 的 m_enc_arrow 各写一遍是有意的：两份账撞车才算判据，
#   写成一份就退化成自我实现。
INFIX = {'arrow': (' -- ', ' --> '), 'plain': (' -- ', ' --- '),
         'dotted': (' -. ', ' .-> '), 'thick': (' == ', ' ==> ')}
DIRS = ('TD', 'TB', 'LR', 'RL', 'BT')
DECL_WORDS = ('classDef', 'class', 'style', 'click', 'linkStyle', 'direction')
# 拒码（与 mermaid.bs 的常量表逐一对应）
E_ARG, E_HEAD, E_STMT, E_EDGE, E_SHAPE, E_SUBG, E_DECL, E_LEN = (
    -113, -114, -115, -116, -117, -118, -119, -120)

ID_RE = re.compile(r'[0-9A-Za-z_.\-]+')


def die(msg):
    sys.stderr.write('!! 金标产地自检失败：%s\n' % msg)
    sys.exit(2)


class Refuse(Exception):
    def __init__(self, code):
        Exception.__init__(self)
        self.code = code


class Node(object):
    def __init__(self, nid, shape=None, label=None, quoted=False):
        self.id, self.shape, self.label, self.quoted = nid, shape, label, quoted


class Edge(object):
    def __init__(self, frm, to, style, label=None, lform='none'):
        self.frm, self.to, self.style = frm, to, style
        self.label, self.lform = label, lform


class Sub(object):
    def __init__(self, sid, title=None):
        self.sid, self.title, self.stmts = sid, title, []


def skip_ws(s, i):
    while i < len(s) and s[i] == ' ':
        i += 1
    return i


def parse_id_at(s, i):
    m = ID_RE.match(s, i)
    if not m:
        return None, i
    txt = m.group(0)
    cut = len(txt)
    for k in range(1, len(txt)):
        # `-` / `.` 属于 id，除非它正构成一个箭头起手
        if txt[k] in '-.' and txt[k:k + 2] in ('--', '-.', '=='):
            cut = k
            break
    if not txt[:cut]:
        return None, i
    return txt[:cut], i + cut


def parse_node_ref(s, i):
    i = skip_ws(s, i)
    nid, i = parse_id_at(s, i)
    if nid is None:
        raise Refuse(E_STMT)
    if i >= len(s) or s[i] not in '[({':
        return Node(nid), i
    c = s[i]
    nxt = s[i + 1] if i + 1 < len(s) else ''
    if c == '(' and nxt == '(':
        shape = 'circle'
        inner = i + 2
    elif c == '[' and nxt in ('[', '(', '>', '/', '\\'):
        raise Refuse(E_SHAPE)
    elif c == '{' and nxt == '{':
        raise Refuse(E_SHAPE)
    else:
        shape = {'[': 'rect', '(': 'round', '{': 'diamond'}[c]
        inner = i + 1
    open_c, close_c = SHAPES[shape]
    e = s.find(close_c, inner)
    if e < 0:
        raise Refuse(E_SHAPE)
    if s.startswith(close_c, e + 1):
        raise Refuse(E_SHAPE)
    raw = s[inner:e]
    quoted = len(raw) >= 2 and raw[0] == '"' and raw[-1] == '"'
    label = raw[1:-1] if quoted else raw
    return Node(nid, shape, label, quoted), e + len(close_c)


def read_arrow(s, i):
    """回 (style, label, lform, 新位置)；此处不是箭头回 None；残缺箭头抛 Refuse。"""
    j = skip_ws(s, i)
    if j >= len(s) or s[j] not in '-=':
        return None
    if s.startswith('-->', j):
        return fin_arrow(s, j + 3, 'arrow', None, 'none')
    if s.startswith('---', j):
        if s.startswith('--->', j):
            raise Refuse(E_EDGE)
        return fin_arrow(s, j + 3, 'plain', None, 'none')
    if s.startswith('-.-', j):
        if s.startswith('-.->', j):
            return fin_arrow(s, j + 4, 'dotted', None, 'none')
        raise Refuse(E_EDGE)
    if s.startswith('-.', j):
        k = s.find('.->', j + 2)
        if k < 0:
            raise Refuse(E_EDGE)
        return fin_arrow(s, k + 3, 'dotted', mid(s, j + 2, k), 'infix')
    if s.startswith('--', j):
        g, d = s.find('-->', j + 2), s.find('---', j + 2)
        cand = [x for x in (g, d) if x >= 0]
        if not cand:
            raise Refuse(E_EDGE)
        k = min(cand)
        return fin_arrow(s, k + 3, 'arrow' if k == g else 'plain',
                         mid(s, j + 2, k), 'infix')
    if s.startswith('==>', j):
        return fin_arrow(s, j + 3, 'thick', None, 'none')
    if s.startswith('==', j):
        k = s.find('==>', j + 2)
        if k < 0:
            raise Refuse(E_EDGE)
        return fin_arrow(s, k + 3, 'thick', mid(s, j + 2, k), 'infix')
    return None


def mid(s, i, j):
    t = s[i:j].strip()
    return t or None


def fin_arrow(s, k, style, label, lform):
    """箭头之后可跟 `|标签|`（竖线写法）。"""
    k = skip_ws(s, k)
    if k < len(s) and s[k] == '|':
        e = s.find('|', k + 1)
        if e < 0:
            raise Refuse(E_EDGE)
        t = mid(s, k + 1, e)
        return style, t, ('pipe' if t else 'none'), e + 1
    return style, label, lform, k


def parse_chain(s, target):
    node, i = parse_node_ref(s, 0)
    ar = read_arrow(s, i)
    if ar is None:
        if skip_ws(s, i) < len(s):
            raise Refuse(E_STMT)
        target.append(node)
        return
    cur = node
    while ar is not None:
        style, label, lform, k = ar
        try:
            dst, j = parse_node_ref(s, k)
        except Refuse as r:
            # ★这一族与 BS 侧同一条判断：箭头已经吃掉了，后面没节点就不是「这行不是语句」
            if r.code == E_STMT:
                raise Refuse(E_EDGE)
            raise
        target.append(Edge(cur, dst, style, label, lform))
        cur = dst
        ar = read_arrow(s, j)
        if ar is None and skip_ws(s, j) < len(s):
            raise Refuse(E_STMT)


def parse_statement(line, out, state):
    s = line.strip()
    if s.endswith(';'):
        s = s[:-1].strip()
    if not s:
        return
    if s.startswith('%%'):
        if s.startswith('%%{'):
            raise Refuse(E_DECL)
        return
    words = s.split(None, 1)
    head = words[0]
    rest = words[1].strip() if len(words) > 1 else ''
    if head in ('flowchart', 'graph'):
        if state['header'] is not None:
            raise Refuse(E_HEAD)
        if not rest:
            if head == 'graph':
                state['header'] = (head, None)
                return
            raise Refuse(E_HEAD)
        toks = rest.split()
        if len(toks) != 1 or toks[0] not in DIRS:
            raise Refuse(E_HEAD)
        state['header'] = (head, toks[0])
        return
    if state['header'] is None:
        raise Refuse(E_HEAD)
    if head in DECL_WORDS:
        raise Refuse(E_DECL)
    target = state['sub'].stmts if state['sub'] is not None else out
    if head == 'subgraph':
        if state['sub'] is not None:
            raise Refuse(E_SUBG)
        if not rest:
            raise Refuse(E_SUBG)
        m = ID_RE.match(rest)
        sid = m.group(0) if m else None
        title = None
        if sid is None:
            raise Refuse(E_STMT)
        if True:
            tail = rest[len(sid):].strip()
            if tail.startswith('[') and tail.endswith(']'):
                title = tail[1:-1]
                tail = ''
            elif tail and not tail.startswith('['):
                title = tail
                tail = ''
            if tail:
                raise Refuse(E_STMT)
        target.append(Sub(sid, title))
        state['sub'] = target[-1]
        return
    if head == 'end':
        if state['sub'] is None:
            raise Refuse(E_STMT)
        state['sub'] = None
        return
    parse_chain(s, target)


def parse(text):
    state = {'header': None, 'sub': None}
    out = []
    for line in text.split('\n'):
        parse_statement(line.rstrip('\r'), out, state)
    if state['header'] is None:
        raise Refuse(E_HEAD)
    if state['sub'] is not None:
        raise Refuse(E_SUBG)
    return (state['header'], out)


# ----------------------------------------------------------------
# 二、规范形打印（★与 BS 的 mermaid_encode 各写一遍，撞车才算判据）
# ----------------------------------------------------------------

def node_txt(n):
    if n.shape is None:
        return n.id
    open_c, close_c = SHAPES[n.shape]
    lab = ('"%s"' % n.label) if n.quoted else (n.label or '')
    return n.id + open_c + lab + close_c


def edge_txt(e):
    if e.lform == 'infix':
        a, b = INFIX[e.style]
        return node_txt(e.frm) + a + e.label + b + node_txt(e.to)
    if e.lform == 'pipe':
        return (node_txt(e.frm) + ' ' + LINES[e.style] + ' |' + (e.label or '') +
                '| ' + node_txt(e.to))
    return node_txt(e.frm) + ' ' + LINES[e.style] + ' ' + node_txt(e.to)


def canonicalize(model):
    (kw, direction), stmts = model
    lines = [kw if direction is None else '%s %s' % (kw, direction)]

    def emit(seq, ind):
        for st in seq:
            p = '    ' * ind
            if isinstance(st, Sub):
                h = 'subgraph ' + (st.sid or '')
                if st.title is not None:
                    h += ('[' + st.title + ']') if st.sid else (' ' + st.title)
                lines.append(p + h)
                emit(st.stmts, ind + 1)
                lines.append(p + 'end')
            elif isinstance(st, Edge):
                lines.append(p + edge_txt(st))
            else:
                lines.append(p + node_txt(st))
    emit(stmts, 1)
    return '\n'.join(lines) + '\n'


def structure(model):
    """结构指纹：字段顺序不参与判决（MAP 的键序在 IR 里本就不该有语义）。"""
    (kw, direction), stmts = model

    def conv(seq):
        r = []
        for st in seq:
            if isinstance(st, Sub):
                r.append(('sub', st.sid, st.title, conv(st.stmts)))
            elif isinstance(st, Edge):
                r.append(('edge', conv([st.frm])[0], conv([st.to])[0], st.style,
                          st.label, st.lform))
            else:
                r.append(('node', st.id, st.shape, st.label, st.quoted))
        return r
    return (kw, direction, conv(stmts))


def counts(model):
    acc = [0, 0, 0]

    def visit(seq):
        for st in seq:
            if isinstance(st, Sub):
                acc[2] += 1
                visit(st.stmts)
            elif isinstance(st, Edge):
                acc[1] += 1
            else:
                acc[0] += 1
    visit(model[1])
    return tuple(acc)


# ----------------------------------------------------------------
# 三、夹具表
# ----------------------------------------------------------------
POS = [
    ('basic', 'flowchart TD\n'
              'A[Start] --> B(Do)\n'
              'B -->|ok| C{Decide}\n'
              'C -.-> D((End))\n'),
    ('decls', 'flowchart TD\n'
              'A\n'
              'B[有名字]\n'
              'C{又一层}\n'
              'A --> B\n'
              'B --> C\n'),
    ('shapes4', 'flowchart TD\n'
                'R[方]\n'
                'Ro(圆角)\n'
                'D{菱}\n'
                'Ci((圈))\n'
                'R --> Ro --> D --> Ci\n'),
    ('chain', 'flowchart LR\n'
              'A --> B --> C --> D\n'),
    ('infix', 'flowchart TD\n'
              'A -- 开始 --> B --- C -. x .-> D == y ==> E\n'),
    ('quoted', 'flowchart TD\n'
               'A["带 空格"] --> B[纯文本]\n'
               "C['单引不是引号'] --> D[]\n"),
    ('sub', 'flowchart TB\n'
            'A --> B\n'
            'subgraph s1 [内部]\n'
            '  C ==> D\n'
            '  D -.-> E\n'
            'end\n'
            'B --> C\n'),
    ('subbare', 'flowchart TD\n'
                'subgraph Bare\n'
                '  A\n'
                'end\n'),
    ('graphbare', 'graph\n'
                  'A --> B\n'),
    ('graphdir', 'graph LR\n'
                 'A[x] --- B\n'),
    ('comment', '%% 整行注释\n'
                '\n'
                'flowchart RL ;\n'
                '  A --> B ;\n'
                '%% 尾部注释\n'),
    ('crlf', 'flowchart TD\r\nA[一行] --> B(两行)\r\n'),
    ('pipeall', 'flowchart BT\n'
                'A -->|一| B ---|二| C -.->|三| D ==>|四| E\n'),
    ('chainmix', 'flowchart TD\n'
                 'A[a] -->|x| B --> b2 --> C\n'
                 'C -- 中 --> D --> E\n'),
]

# (name, src, 期望负码, 这一条在钉什么)
NEG = [
    ('r_head', 'A --> B\n', E_HEAD, '缺 flowchart|graph 头'),
    ('r_nodir', 'flowchart\nA --> B\n', E_HEAD, 'flowchart 不带方向'),
    ('r_two', 'flowchart TD\nflowchart LR\nA --> B\n', E_HEAD, '二次头部'),
    ('r_dir', 'flowchart ZZ\nA --> B\n', E_HEAD, '方向不在词表'),
    ('r_dirlen', 'flowchart TDL\nA --> B\n', E_HEAD, '方向词过长'),
    ('r_cyl', 'flowchart TD\nA[(cyl)]\n', E_SHAPE, '圆柱括号不在子集'),
    ('r_proc', 'flowchart TD\nA[[pre]]\n', E_SHAPE, '双方括号不在子集'),
    ('r_hex', 'flowchart TD\nA{{hex}}\n', E_SHAPE, '双大括号不在子集'),
    ('r_flag', 'flowchart TD\nA[>flag]\n', E_SHAPE, '旗形不在子集'),
    ('r_para', 'flowchart TD\nA[/par/]\n', E_SHAPE, '平行四边形不在子集'),
    ('r_unclosed', 'flowchart TD\nA[未闭合\n', E_SHAPE, '括号不闭合'),
    ('r_dangling', 'flowchart TD\nA -->\n', E_EDGE, '箭头后面没有节点'),
    ('r_three', 'flowchart TD\nA ---> B\n', E_EDGE, '三横线加尖'),
    ('r_openpipe', 'flowchart TD\nA -->|x B\n', E_EDGE, '竖线标签不闭合'),
    ('r_badlink', 'flowchart TD\nA --x B\n', E_EDGE, '残缺连线'),
    ('r_junk', 'flowchart TD\nA --> B C\n', E_STMT, '链尾残留'),
    ('r_junk2', 'flowchart TD\nA B\n', E_STMT, '两个裸 id 挤在一行'),
    ('r_loneend', 'flowchart TD\nend\n', E_STMT, '孤立 end'),
    ('r_nestsub', 'flowchart TD\nsubgraph x\nsubgraph y\nend\nend\n',
     E_SUBG, '嵌套 subgraph'),
    ('r_unclosedsub', 'flowchart TD\nsubgraph x\nA --> B\n', E_SUBG,
     'subgraph 未闭合'),
    ('r_emptysub', 'flowchart TD\nsubgraph\nend\n', E_SUBG, '空标题 subgraph'),
    ('r_classdef', 'flowchart TD\nclassDef hot fill:red\n', E_DECL, 'classDef 明拒'),
    ('r_class', 'flowchart TD\nclass A hot\n', E_DECL, 'class 明拒'),
    ('r_style', 'flowchart TD\nstyle A fill:red\n', E_DECL, 'style 明拒'),
    ('r_click', 'flowchart TD\nclick A href\n', E_DECL, 'click 明拒'),
    ('r_linkstyle', 'flowchart TD\nlinkStyle 0 stroke:red\n', E_DECL,
     'linkStyle 明拒'),
    ('r_direction', 'flowchart TD\ndirection LR\n', E_DECL, 'direction 明拒'),
    ('r_init', 'flowchart TD\n%%{init: {"x": 1}}%%\n', E_DECL, '%%{init}%% 明拒'),
    ('r_subutf', 'flowchart TD\nsubgraph 内部\nend\n', E_STMT,
     '非 ASCII 的 subgraph 标题不在本期词法'),
]

# ★这一族**不是文法缺陷**，是实现上界（id 512 / 标签 1024）：参考解析器**必须**
#   解析得动（否则「越界」判的是别的东西），所以产地自检的方向与上面相反 ——
#   它只保证「这是合法 mermaid、只是超出本实现的界」，界本身由门禁的 BS 侧判。
NEG_BOUND = [
    ('r_longid', 'flowchart TD\n%s --> B\n' % ('I' * 600), E_LEN, 'id 越界'),
    ('r_longlabel', 'flowchart TD\nA[%s]\n' % ('x' * 1100), E_LEN, '标签越界'),
]


def build():
    recs = []
    for name, src in POS:
        try:
            model = parse(src)
        except Refuse as r:
            die('%s：正档竟被参考解析器拒绝（%d）' % (name, r.code))
        canon = canonicalize(model)
        again = canonicalize(parse(canon))
        if again != canon:
            die('%s：规范形不是不动点\n  第一遍 %r\n  第二遍 %r' % (name, canon, again))
        if structure(parse(src)) != structure(parse(canon)):
            die('%s：规范形与原文结构不等' % name)
        nn, nb, ns = counts(model)
        if nn + nb + ns == 0:
            die('%s：一张正档里三个计数全为 0，等于没钉' % name)
        recs.append((name, src, canon, 0, nn, nb, ns))
    for name, src, code, why in NEG:
        try:
            parse(src)
        except Refuse as r:
            if r.code != code:
                die('%s：参考件读出 %d，表里登记 %d（%s）' % (name, r.code, code, why))
        else:
            die('%s：这条「拒档」夹具其实解析得动 —— 会把 BS 逼成假红' % name)
        recs.append((name, src, '', code, 0, 0, 0))
    for name, src, code, why in NEG_BOUND:
        try:
            parse(src)
        except Refuse as r:
            die('%s：这是**实现上界**的拒档，参考件却按文法拒了（%d）：%s'
                % (name, r.code, why))
        recs.append((name, src, '', code, 0, 0, 0))
    if len(set(r[0] for r in recs)) != len(recs):
        die('夹具名重复')
    codes = set(r[3] for r in recs if r[3] != 0)
    if len(codes) < 7:
        die('拒码只覆盖到 %r —— 八枚里至少七枚要当场见到' % sorted(codes))
    index = []
    parts = []
    off = 0
    for name, src, canon, code, nn, nb, ns in recs:
        sb = src.encode('utf-8')
        cb = canon.encode('utf-8')
        index.append((name, off, len(sb), off + len(sb), len(cb), code, nn, nb, ns))
        parts.append(sb)
        parts.append(cb)
        off += len(sb) + len(cb)
    out = bytearray(HDR.pack(b'MMIX', len(index)))
    for row in index:
        nm = row[0].encode('utf-8')
        if len(nm) >= NAME_LEN:
            die('名字过长 %s' % row[0])
        out += RECR.pack(nm.ljust(NAME_LEN, b'\0'), *row[1:])
    return bytes(out) + b''.join(parts), recs


def main():
    data, recs = build()
    if not os.path.isdir(OUT_DIR):
        os.makedirs(OUT_DIR)
    with open(IDX, 'wb') as f:
        f.write(data)
    pos = [r for r in recs if r[3] == 0]
    print('  idx.bin          %8d B  %d 条夹具（正档 %d、拒档 %d）'
          % (len(data), len(recs), len(pos), len(recs) - len(pos)))
    print('  正档 node/edge/sub 合计 = %d / %d / %d'
          % (sum(r[4] for r in pos), sum(r[5] for r in pos), sum(r[6] for r in pos)))
    print('  拒码覆盖 %d 枚：%s' % (len(set(r[3] for r in recs if r[3])),
                                  sorted(set(r[3] for r in recs if r[3]))))
    return 0


if __name__ == '__main__':
    sys.exit(main())
