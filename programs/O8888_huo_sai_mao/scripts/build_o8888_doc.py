#!/usr/bin/env python3
"""
Build O8888 (<huo-sai-mao+A/+B>) annotated HTML (A5 mobile portrait),
Markdown notes, and A5 PDF mirroring the O1026 layout.

Reads the verbatim NC files directly so 100% of the original machine code
is preserved character-for-character.
"""

from __future__ import annotations

import html
import re
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
PATH_A = ROOT_DIR / "nc/O8888_PATH1_huo-sai-mao+A.nc"
PATH_B = ROOT_DIR / "nc/O8888_PATH2_huo-sai-mao+B.nc"
OUT_HTML = ROOT_DIR / "docs/GT26_O8888_实机测试版程序中文详注版.html"
OUT_MD = ROOT_DIR / "docs/GT26_O8888_实机测试版程序中文详注与工艺学习笔记.md"


def load_lines(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8")
    lines = text.split("\n")
    # Ends with single \n -> last entry is "" rendered as "↵"
    return lines


def is_wait_line(line: str) -> bool:
    code = re.sub(r"\([^)]*\)", "", line)
    return bool(re.search(r"\bM9\d{3}\b", code))


TOKEN_HIGHLIGHT_RE = re.compile(
    r"(\([^)]*\))"                         # 1: parenthesized comment (incl. # TOOL)
    r"|(/)"                                # 2: block skip /
    r"|(#\d+)"                             # 3: macro var
    r"|(\bM9\d{3}\b)"                      # 4: wait code M9xxx
    r"|(\bG\d+(?:\.\d+)?\b)"               # 5: G code
    r"|(\bM\d+\b)"                         # 6: M code
    r"|(\bT\d+\b)"                         # 7: T code
)


def highlight_nc(line: str) -> str:
    if line == "":
        return '<span class="eof-sym">↵</span>'

    parts: list[str] = []
    pos = 0
    for m in TOKEN_HIGHLIGHT_RE.finditer(line):
        if m.start() > pos:
            parts.append(html.escape(line[pos : m.start()]))
        tok = html.escape(m.group(0))
        if m.group(1) is not None:
            cls = "tok-tooltag" if m.group(1).startswith("(#") else "tok-cmt"
        elif m.group(2) is not None:
            cls = "tok-skip"
        elif m.group(3) is not None:
            cls = "tok-var"
        elif m.group(4) is not None:
            cls = "tok-wait"
        elif m.group(5) is not None:
            cls = "tok-g"
        elif m.group(6) is not None:
            cls = "tok-m"
        else:
            cls = "tok-t"
        parts.append(f'<span class="{cls}">{tok}</span>')
        pos = m.end()
    if pos < len(line):
        parts.append(html.escape(line[pos:]))
    return "".join(parts)


# ---------------------------------------------------------------------------
# Section definitions: (id, tag, title, summary, start_line_1idx, end_line_1idx)
# ---------------------------------------------------------------------------

SECTIONS_A = [
    (
        "A0",
        "框架",
        "初始化、B II 轴按序回零与静止送料骨架（G800–G803 / G28 B90 / M9000–M9005）",
        "定义棒径 Ø7.0、件长 10.0、副轴拾取 5.0、正端余量 E0.1、背端余量 F0.5、动力导套 G803 A2、切断刀 T110；回参考点含 B II 轴 G28 B90；执行 G910 B1 首切、料尾检测与 G912 B0 C1 静止送料（主轴不转防导套擦伤）。",
        1,
        70,
    ),
    (
        "A1",
        "预倒角",
        "T111 · 棒头外缘预倒角去毛刺",
        "调用 55° 精车刀 T111（S3500），不先平端面而直接切 X6.5→X7.0 Z-0.3 预倒棒头毛刺（0.1 mm 正端余量留待 A6/A8 修整），随后 / M611 确认关闭高压油阀。",
        71,
        84,
    ),
    (
        "A2",
        "点钻",
        "T241 · 正面中心点钻定心兼孔口倒角",
        "G94 每分进给模式，S2500，从 Z2.0 慢进至 Z-1.25（F30. mm/min）打定心窝，防后续 Ø3.25 钻头偏心颤振并兼顾孔口轻微去刺。",
        85,
        96,
    ),
    (
        "A3",
        "盲孔钻",
        "T242 · Φ3.25 啄钻正面盲孔至 Z-6.",
        "S3000，开 / M901 M2 专用切削油，G83.6 Z-6. Q1500 F105.（步距 1.5 mm）。按 118° 钻尖高 0.975 mm 换算，有效直孔深 5.025 mm，L/D=1.55。⚠ G83.6 后漏写 G80 即执行 G0 Z2.0。",
        97,
        110,
    ),
    (
        "A4",
        "粗外圆",
        "T111 · 粗车前半段 Ø6.0 外圆并留尾端粗根",
        "开 / M47 / M610（YV70 高压油），S3500 仅粗车 Ø6.0 至 Z-6. 并斜拉至 X7. Z-6.2/Z-6.5，故意保留后半段 Ø7.0 母材粗根锚在导套内以维持刚性。",
        111,
        130,
    ),
    (
        "A5",
        "排槽断屑",
        "T211 · 1.0 mm 外槽刀双层排槽 + 阶梯锥底开粗",
        "核心绝招！1.0 mm 槽刀按 0.6 mm 步距（搭接 0.4 mm 防飞环）在 Z-0.5~Z-5.9 分两层 10 刀径向直扎：第 1 层统一扎至 X5.8；第 2 层在 Z-2.3~-4.1 微锥递减（5.648→5.644），Z-4.7~-5.9 按 5.44→5.13→4.82 阶梯预挖斜槽，为 0.675 mm 薄壁缩颈卸荷防振刀。",
        131,
        208,
    ),
    (
        "A6",
        "半精/精坯",
        "T111 · 车削螺纹前坯 Ø5.5 与 Ø4.6 薄壁缩颈",
        "S3500、F0.02 低进给修出 M5.5×0.5 螺纹坯 Ø5.5（Z-0.61~-3.518）、斜肩至 Ø4.6（Z-5.15~-6.0，此处最薄壁仅 0.675 mm），斜扩至 X7.0 Z-6.354/Z-6.654，尾端仍保留粗根。",
        209,
        235,
    ),
    (
        "A7",
        "外螺纹①",
        "T114 · G21 显式 11 刀精车 M5.5×0.5 外螺纹",
        "60° 外螺纹刀 S1000 G97，G21 从 X5.4 恒步距 0.05 mm 递减至 X4.9（共 11 刀），终点 Z-5.6 落入 Ø4.6 缩颈空刀区防撞肩。",
        236,
        263,
    ),
    (
        "A8",
        "修顶留尾",
        "T111 · 反向挑前倒角 + 削牙顶 X5.35 + 精车尾端 Ø6.99",
        "三明治去毛刺第 2 步！先自 Z-0.62 反向外挑前倒角（X5.5 Z-0.62→X0.216 Z2.1），再顺修倒角并削平牙顶至 X5.35 刮除翻边；直到此刻才首次精车后半段夹持外圆 Ø6.99 至 Z-10.654。",
        264,
        295,
    ),
    (
        "A9",
        "外螺纹②",
        "T114 · 三明治去毛刺收官：G21 X4.95 浅半扣春刀清槽",
        "回切 T114 保持原螺距 F0.5、Z-5.6，仅在比底径 X4.9 浅 0.025 mm（半径）的 X4.95 轻走 1 刀，剔除倒角/削顶推回牙槽的毛刺且不伤牙底。",
        296,
        312,
    ),
    (
        "A10",
        "切断",
        "T110 · 副轴夹持切断与循环收尾",
        "M9200 切断准备（G911 定位、S2000），M9201–M9202 等 +B 夹紧后 F0.01 切至 X0、M9203 后 F0.03 过心至 X-1 防连筋；M121 计节拍，显式 M611/M9/停轴，M99 P1 循环。",
        313,
        345,
    ),
]

SECTIONS_B = [
    (
        "B0",
        "框架",
        "T-MI 10 把刀具目录 (# TOOL #)、扭矩滞后预设与基准初始化（M9000–M9005）",
        "内嵌 T-MI 自动导出的 T510–T611 刀具几何/磨耗快照（含 PF61 A386792 深钻互斥提示）；设 Z4 扭矩限制值 M22 与伺服滞后值 M3000，按序回零并执行 G919 残件管理，激活背加工坐标系 G55。",
        1,
        34,
    ),
    (
        "B1",
        "铣槽倒角",
        "T570 · Φ1.0 立铣刀 16 层往复铣通心一字槽 + G12.1 极坐标四口 45° 倒角",
        "借尚未车掉的 0.5 mm 背端余量缓冲切入冲击，S5500 G94 从 Z+0.3 至 Z-1.2 每层 0.1 mm 往复 16 层铣通心槽（X±10.128, F170）；随后开启 G12.1 极坐标插补，在棒外安全空域下刀，四象限精确 45° 倒掉槽口与 Ø7.0 外圆相贯的 4 处锐边。",
        35,
        113,
    ),
    (
        "B2",
        "精平剃刺",
        "T550 · 背端面 Z0 镜面精平 + C0.35 倒角与 Ø7.0 顺车剃毛刺",
        "先铣后车工艺精髓！S3000 G95 由中心 X0. 贴面（F0.01 消中心凸点锁总长 10.0），向外平端面、倒角 C0.35 并顺车 Ø7.0 至 Z-4.5，一次性剃净铣槽翻边毛刺。⚠ 未从 G17 显式切回 G18。",
        114,
        132,
    ),
    (
        "B3",
        "顶杆排料",
        "T500 · M84 机械顶杆排料、/ M902 M2 吹油与 N808 调机书签",
        "G55 下移至 T500 Z4.，松 S4（M11）后 M84 顶杆伸出保持至 M9200 才执行 M85 缩回，防止零件/切屑回吸；排料后专设 N808 书签供首件空副轴调机一键跳过排料进入接料。",
        133,
        153,
    ),
    (
        "B4",
        "拾取断刀",
        "T400 · G915/M418/M702/G924 副轴同步拾取与 W2 断刀检测",
        "G915 计算实时拾取零点，T400 M404 S2000 与主轴 M418 相位同步，开 Z4 扭矩/滞后双监控后 G924 A2000 夹持；切断后 G1 G94 W2 F2000 检查切断刀破损，关监控回零并 M99 P1 循环。",
        154,
        182,
    ),
]


def build_notes_a(lines: list[str]) -> list[tuple[str, bool]]:
    """Return (note, is_caution) for every 1-indexed line in +A."""
    exact_map: dict[int, tuple[str, bool]] = {
        1: ("程序传输开始符", False),
        2: ("主程序号 O8888（通道 1 / +A 侧，活塞帽）", False),
        3: ("标题：保存工件变量", False),
        4: ("棒径 Ø7.0｜件长 10.0｜拾取 5.0｜余量 5.0｜正余 0.1｜背余 0.5", False),
        5: ("说明 A：棒料直径", False),
        6: ("说明 B：成品长度", False),
        7: ("说明 C：副轴拾取长度", False),
        8: ("说明 D：送料余量", False),
        9: ("说明 F：背加工端面余量（注：原程序省略说明 E 行）", False),
        10: ("说明 H：无导套主轴夹头长度（有导套可省）", False),
        11: ("说明 I：管料内径", False),
        12: ("说明 J：单次夹紧加工件数", False),
        13: ("说明 K：单件送料次数", False),
        14: ("— 分隔空行 —", False),
        15: ("标题：保存切断变量", False),
        16: ("切断刀 T110 D0｜刀宽 2.0｜刀角 20°｜G97 恒速 1500 rpm｜进给 F0.015", False),
        17: ("说明 A：切断刀号与刀补号", False),
        18: ("说明 B：切断刀片宽度", False),
        19: ("说明 C：切断刀刃角度", False),
        20: ("说明 D：速度模式（97=G97 rpm / 96=G96 m/min）", False),
        21: ("说明 E：按 D 模式设定的切断转速", False),
        22: ("说明 F：切断初始进给", False),
        23: ("说明 I：G96 时最高限速", False),
        24: ("说明 J：ACB 断屑步距（选配）", False),
        25: ("说明 K：ACB 断屑停顿（选配）", False),
        26: ("说明 M：ACB 断屑退刀（选配）", False),
        27: ("— 分隔空行 —", False),
        28: ("标题：保存夹头与送料延时", False),
        29: ("S1开0.5s｜S1关0.5s｜S4开0.5s｜S4关0s｜送料停1s｜夹紧前0.1s", False),
        30: ("说明 A：主轴 S1 松夹头后延时", False),
        31: ("说明 B：主轴 S1 夹紧后延时", False),
        32: ("说明 C：副轴 S4 松夹头后延时", False),
        33: ("说明 D：副轴 S4 夹紧后延时（⚠ 实机设 0，留意夹紧响应）", True),
        34: ("说明 E：送料机停止推进后延时", False),
        35: ("说明 F：送料中 S1 夹紧前延时", False),
        36: ("— 分隔空行 —", False),
        37: ("标题：保存机床配置变量", False),
        38: ("A2：动力导套模式｜B0：常规棒料送料机", False),
        39: ("说明 A：2=动力导套，3=无导套，3.1=2型无导套", False),
        40: ("说明 B：0=任意送料机，20=手动，100=无", False),
        41: ("说明 C：1=顶杆弹出器，2=长件无缸装置", False),
        42: ("— 分隔空行 —", False),
        43: ("等待码 M9000（与 +B 初始化同步）", False),
        44: ("标题：系统初始化", False),
        45: ("夹紧主轴 S1 夹头", False),
        46: ("送料机推进棒料", False),
        47: ("跳段可选：开启主切削油（+B 首段无 M8，开此液共用）", True),
        48: ("延时 1 秒稳定油压与推料", False),
        49: ("G900 初始化并计算 G54/G55 零点", False),
        50: ("等待码 M9001（初始化完成）", False),
        51: ("等待码 M9002（回基准同步）", False),
        52: ("标题：轴回参考点", False),
        53: ("X1 轴回参考点", False),
        54: ("B II 轴回 +90° 参考点（选配 B II 轴防撞位）", False),
        55: ("Y1 轴回参考点（按 Z4→X1/B→Y1 防撞顺序）", False),
        56: ("标题：初始切断（修齐棒端）", False),
        57: ("G910 执行首件齐头切断（B1：完成后停主轴）", False),
        58: ("等待码 M9003（进入循环）", False),
        59: ("标题：主循环起点", False),
        60: ("N1 段 M120 开启单件循环计时/计数", False),
        61: ("标题：料尾检测", False),
        62: ("G913 棒料末端位置管理", False),
        63: ("G930 有料/无料状态切换", False),
        64: ("等待码 M9004（送料同步）", False),
        65: ("标题：送新棒料", False),
        66: ("确认主轴 S1 停止", False),
        67: ("G912 送料（B0 C1：主轴静止送料防导套擦伤表面）", False),
        68: ("Z1 增量退回 0.2 mm 避让", False),
        69: ("切断刀 T110 退至 Ø27 安全径", False),
        70: ("等待码 M9005（进入正式加工，+A/+B 全并行起跑）", False),
        71: ("标题：正式加工开始", False),
        72: ("X1 回参考点", False),
        73: ("调用 T111（55° 端面/外圆精车刀，R0.2）", False),
        74: ("设为每转进给 mm/rev", False),
        75: ("设为 Z-X 车削平面", False),
        76: ("主轴正转 3500 rpm（P1）", False),
        77: ("Z1 定位至端面前 Z0.5", False),
        78: ("Y1 归中心 0", False),
        79: ("接近棒料外缘 Ø6.5", False),
        80: ("棒头外缘预倒角至 Ø7.0 Z-0.3（F0.05，保留端面刚性）", False),
        81: ("X1 回参考点", False),
        82: ("跳段可选：确认关闭 M610（YV70）高压油阀", False),
        85: ("主轴正转 2500 rpm（P1）", False),
        86: ("调用 T241（正面中心点钻）", False),
        87: ("切为每分进给 G94（mm/min）", False),
        88: ("Y1 归 0", False),
        89: ("接近端面前 Z2.0", False),
        90: ("X1 对正主轴中心 X0", False),
        91: ("慢进 Z-1.25 点定心窝兼轻微倒口（F30. mm/min）", False),
        92: ("退至安全位 Z2.0", False),
        93: ("X1 回参考点", False),
        94: ("取消刀号并设选停 M1", False),
        97: ("主轴正转 3000 rpm（P1）", False),
        98: ("调用 T242（Φ3.25 钻头，盲孔钻削）", False),
        99: ("确认每分进给 G94（mm/min）", False),
        100: ("Y1 归 0", False),
        101: ("接近端面前 Z2.0", False),
        102: ("X1 对中心 X0", False),
        103: ("跳段可选：开 T242 专用油（可选插口1 输出2 M901 M2）", False),
        104: ("啄钻至钻尖 Z-6.（Q=1.5mm，F105；直孔深 5.025mm，L/D=1.55）", False),
        105: ("快退 Z2.0 ⚠ 此段漏写 G80（靠 G0 隐式覆盖，建议补 G80）", True),
        106: ("X1 回参考点", False),
        107: ("取消刀号并设选停 M1", False),
        108: ("跳段可选：关 T242 专用油（M901 M2 M0）", False),
        111: ("取消刀尖半径补偿 G40（安全习惯）", False),
        112: ("X1 回参考点", False),
        113: ("调用 T111（55° 右偏外圆车刀，R0.2）", False),
        114: ("55° 右偏精/粗车刀说明", False),
        115: ("切回每转进给 G95（mm/rev）", False),
        116: ("确认恒转速 G97", False),
        117: ("主轴正转 3500 rpm（P1）", False),
        118: ("Y1 归 0", False),
        119: ("Z1 定位至端面前 Z1.0", False),
        120: ("跳段可选：开 120–340 bar 高压泵 M47", False),
        121: ("跳段可选：开 YV70 高压油阀 M610", False),
        122: ("切入粗车外圆径 Ø6.0", False),
        123: ("粗车前半段 Ø6.0 至 Z-6.（F0.05，后半段留根！）", False),
        124: ("斜拉至 Ø7. Z-6.2 留过渡肩", False),
        125: ("顺走至 Z-6.5 退清", False),
        126: ("X1 回参考点", False),
        127: ("跳段可选：关 YV70 高压油阀 M611", False),
        128: ("取消刀号并设选停 M1", False),
        131: ("取消刀尖半径补偿 G40", False),
        132: ("X1 回参考点", False),
        133: ("调用 T211（1.0 mm 外槽刀，双层排槽开粗）", False),
        134: ("槽刀规格说明（宽 1.0 mm）", False),
        135: ("确认每转进给 G95", False),
        136: ("确认恒转速 G97", False),
        137: ("主轴正转 3500 rpm（P1）", False),
        138: ("Y1 归 0", False),
        139: ("定位排槽首刀 Z-0.5", False),
        140: ("跳段可选：开 T211 专用油（可选插口1 输出1 M901 M1）", False),
        141: ("接近安全径 Ø8.", False),
        142: ("重复定位 Ø8.（原程序保留）", True),
        163: ("径向抬至 Ø7. 准备斜退过渡", False),
        164: ("第1→2层斜移过渡清壁至 Ø8. Z-4.621", False),
        165: ("退至 Ø8. 准备第 2 层（阶梯/微锥开粗）", False),
        196: ("X1 回参考点", False),
        197: ("跳段可选：关 T211 专用油（M901 M1 M0）", False),
        198: ("取消刀号并设选停 M1", False),
        201: ("取消刀尖半径补偿 G40", False),
        202: ("X1 回参考点", False),
        203: ("调用 T111（55° 外圆精车刀，R0.2）", False),
        204: ("刀型说明（55° R0.2）", False),
        205: ("确认每转进给 G95", False),
        206: ("确认恒转速 G97", False),
        207: ("主轴正转 3500 rpm（P1）", False),
        208: ("Y1 归 0", False),
        209: ("Z1 移至安全位 Z2.1（注：与原空行排版对齐）", False),
        210: ("跳段可选：开高压泵 M47", False),
        211: ("跳段可选：开 YV70 高压油阀 M610", False),
        212: ("径向接近 Ø9.", False),
        213: ("确认 Z2.1", False),
        214: ("下至端面切入起点 Ø0.216", False),
        215: ("斜进车倒角至螺纹前坯 Ø5.5 Z-0.61（F0.02）", False),
        216: ("精车螺纹前坯 Ø5.5 至 Z-3.518", False),
        217: ("斜车至 Ø4.6 Z-5.15（薄壁缩颈最薄处仅 0.675mm！）", False),
        218: ("拉平缩颈底 Ø4.6 至 Z-6.", False),
        219: ("径向抬至台阶 Ø6.366", False),
        220: ("倒尾肩角至 Ø7.0 Z-6.354", False),
        221: ("顺车过渡段至 Z-6.654（后半段仍留粗根）", False),
        222: ("快退至安全径 Ø9.272", False),
        223: ("X1 回参考点", False),
        224: ("跳段可选：关 YV70 高压油阀 M611", False),
        225: ("取消刀号并设选停 M1", False),
        228: ("取消刀尖半径补偿 G40", False),
        229: ("X1 回参考点", False),
        230: ("调用 T114（60° 外螺纹刀，M5.5×0.5）", False),
        231: ("确认每转进给 G95", False),
        232: ("显式确认 Z-X 车削平面 G18", False),
        233: ("恒转速 G97 正转 1000 rpm（P1，车牙禁 G96！）", False),
        234: ("跳段可选：开高压泵 M47", False),
        235: ("跳段可选：开 YV70 高压油阀 M610", False),
        236: ("Y1 归 0", False),
        237: ("定位起刀端面外 Z1.（加减速空刀距 2×螺距）", False),
        238: ("退刀安全径 Ø10.", False),
        239: ("G21 第1刀：X5.4 至 Z-5.6（螺距 F0.5，落缩颈槽）", False),
        250: ("快退安全径 Ø10.0", False),
        251: ("跳段可选：关 YV70 高压油阀 M611", False),
        252: ("X1 回参考点", False),
        253: ("选择性停止 M1", False),
        256: ("取消刀尖半径补偿 G40", False),
        257: ("X1 回参考点", False),
        258: ("调用 T111（55° 外圆刀：三明治去毛刺第2步+清尾）", False),
        259: ("刀型说明（55° R0.2）", False),
        260: ("确认每转进给 G95", False),
        261: ("确认恒转速 G97", False),
        262: ("主轴正转 3500 rpm（P1）", False),
        263: ("Y1 归 0", False),
        264: ("定位 Z2.1", False),
        265: ("跳段可选：开高压泵 M47", False),
        266: ("跳段可选：开 YV70 高压油阀 M610", False),
        267: ("移至倒角根部 Z-0.62", False),
        268: ("退至 Ø9.", False),
        269: ("接近 Ø6.", False),
        270: ("切入牙口根径 Ø5.5（F0.02）", False),
        271: ("反向外挑前倒角至 Ø0.216 Z2.1（反刮毛刺！）", False),
        272: ("顺修前倒角至 Ø5.5 Z-0.6（F0.02）", False),
        273: ("抬至 Ø6.", False),
        274: ("移至端面 Z0.", False),
        275: ("下至削平牙顶径 Ø5.35", False),
        276: ("沿牙顶轻刮至 Z-3.518（剃除车牙翻边）", False),
        277: ("斜修缩颈至 Ø4.6 Z-5.13", False),
        278: ("平修缩颈底至 Z-6.", False),
        279: ("抬至 Ø6.366", False),
        280: ("修尾肩角至 Ø6.99 Z-6.354", False),
        281: ("首次精车后半段 Ø6.99 夹持外圆至 Z-10.654！", False),
        282: ("快退 Ø9.272", False),
        283: ("X1 回参考点", False),
        284: ("跳段可选：关 YV70 高压油阀 M611", False),
        285: ("取消刀号并设选停 M1", False),
        288: ("取消刀尖半径补偿 G40", False),
        289: ("X1 回参考点", False),
        290: ("调用 T114（三明治去毛刺第3步：春刀清槽）", False),
        291: ("确认每转进给 G95", False),
        292: ("确认 G18 平面", False),
        293: ("恒转速 G97 正转 1000 rpm（P1）", False),
        294: ("跳段可选：开高压泵 M47", False),
        295: ("跳段可选：开 YV70 高压油阀 M610", False),
        296: ("Y1 归 0", False),
        297: ("定位起刀外 Z1.", False),
        298: ("退刀安全径 Ø10.", False),
        299: ("G21 浅半扣春刀 X4.95（比底径浅 0.025mm 半径清槽）", False),
        300: ("快退 Ø10.0", False),
        301: ("跳段可选：关 YV70 高压油阀 M611", False),
        302: ("X1 回参考点", False),
        303: ("选择性停止 M1", False),
        305: ("等待码 M9200（与 +B 排料完/缩顶杆同步，开始切断准备）", False),
        306: ("标题：切断准备", False),
        307: ("取消恒线速 G97", False),
        308: ("调切断刀 T110 Y0，主轴正转 2000 rpm（P1）", False),
        309: ("G911 切断前 Z1 定位（此后保持 Z1 不动待拾取）", False),
        310: ("切断刀接近棒外安全径 Ø10.0", False),
        311: ("等待码 M9201（通知 +B 副轴接近）", False),
        312: ("等待码 M9202（等 +B G924 夹紧工件）", False),
        313: ("确认每转进给 G95", False),
        314: ("切断刀进一步接近 Ø7.5", False),
        315: ("跳段可选：开高压泵 M47", False),
        316: ("跳段可选：开 YV70 高压油阀 M610", False),
        317: ("进给切断至中心 X0（F0.01/rev 低进给保光面）", False),
        318: ("等待码 M9203（通知 +B 已切断）", False),
        319: ("过心切断至 X-1（F0.03，防中心连筋）", False),
        320: ("取消恒线速 G97", False),
        321: ("标题：循环结束", False),
        322: ("M121 结束单件循环计时", False),
        323: ("等待码 M9204（全轴停机同步）", False),
        324: ("显式关闭 YV70 高压油阀 M611（无跳段符，必关）", False),
        325: ("关冷却液总阀 M9", False),
        326: ("停主轴 S1", False),
        327: ("停 S11 交叉动力头", False),
        328: ("停 S21 刀台 2 动力头", False),
        329: ("等待码 M9205（循环末停同步）", False),
        330: ("循环末端停止 M0（开单周期时停）", False),
        331: ("跳段可选：重新开冷却液准备下件", False),
        332: ("延时 1 秒稳压", False),
        333: ("等待码 M9206（重返起点同步）", False),
        334: ("跳回程序段 N1 连续循环", False),
        335: ("程序结束符 M2", False),
        336: ("程序传输结束符", False),
    }

    # Check actual line numbers from lines[] to assign dynamic notes safely!
    # Wait: let's build notes directly by matching line patterns with state machine
    # so there is ZERO chance of an off-by-one annotation mismatch!
    notes: list[tuple[str, bool]] = []
    groove_layer = 0
    groove_pass = 0
    thread_pass = 0
    seen_t111 = 0
    seen_t114 = 0
    in_g21 = False
    after_g836 = False
    for idx, raw in enumerate(lines, start=1):
        s = raw.strip()
        if idx == len(lines) and s == "":
            notes.append(("文件末尾换行", False))
            continue
        if s == "%":
            notes.append(("程序传输开始符" if idx == 1 else "程序传输结束符", False))
            continue
        if s.startswith("O8888"):
            notes.append(("主程序号 O8888（通道 1 / +A 侧，活塞帽）", False))
            continue
        if s == "(*** ***) ;":
            notes.append(("— 分隔空行 —", False))
            continue
        if s == "() ;":
            notes.append(("— 分隔空行 —", False))
            continue
        if idx in exact_map and idx <= 70:
            notes.append(exact_map[idx])
            continue

        # Dynamic state tracking for A1–A10
        if "T111 D0" in s:
            seen_t111 += 1
        if "T114 D0" in s:
            seen_t114 += 1
        if "G83.6" in s:
            after_g836 = True
            notes.append(("啄钻至钻尖 Z-6.（Q=1.5mm，F105；直孔深 5.025mm，L/D=1.55）", False))
            continue
        if after_g836 and s.startswith("G0 Z2.0"):
            after_g836 = False
            notes.append(("快退 Z2.0 ⚠ 漏写 G80（靠 G0 隐式覆盖取消，建议补 G80）", True))
            continue
        if "G21 X5.4 Z-5.6 F0.5" in s:
            in_g21 = True
            thread_pass = 1
            notes.append(("G21 第1刀：X5.4 至 Z-5.6（螺距 F0.5，落缩颈槽）", False))
            continue
        if in_g21 and re.match(r"^X[\d.]+\s*;", s):
            thread_pass += 1
            val = re.search(r"X([\d.]+)", s).group(1)
            extra = "（到位终径，距 Ø4.85 留 0.025 半径余量）" if val == "4.9" else "（-0.05 mm）"
            notes.append((f"G21 第{thread_pass}刀：X{val} {extra}", False))
            continue
        if in_g21 and s.startswith("G0 X10.0"):
            in_g21 = False
            notes.append(("快退安全径 Ø10.0", False))
            continue

        # Grooving A5 tracking
        if "T211 D0" in s:
            groove_layer = 1
            groove_pass = 0
            notes.append(("调用 T211（1.0 mm 外槽刀，双层排槽开粗）", False))
            continue
        if groove_layer > 0:
            if s == "G0 X8. ;":
                if groove_layer == 1 and groove_pass == 0:
                    notes.append(("接近安全径 Ø8.", False))
                    continue
                elif groove_layer == 1 and notes and "接近安全径" in notes[-1][0]:
                    notes.append(("重复定位 Ø8.（原程序保留）", True))
                    continue
                elif groove_layer == 1 and groove_pass == 10:
                    groove_layer = 2
                    groove_pass = 0
                    notes.append(("抬至 Ø8. 准备第 2 层（微锥+阶梯斜槽）", False))
                    continue
                else:
                    notes.append(("快退 Ø8. 断屑", False))
                    continue
            if s == "G0 X7. ;":
                notes.append(("微退 Ø7. 准备斜移过渡", False))
                continue
            if "G1 X8. Z-4.621" in s:
                notes.append(("第1→2层斜移过渡清壁至 Ø8. Z-4.621", False))
                continue
            if re.match(r"^(?:G0 )?Z-[\d.]+\s*;", s) and groove_layer in (1, 2):
                zval = re.search(r"Z(-[\d.]+)", s).group(1)
                groove_pass += 1
                notes.append((f"第{groove_layer}层·第{groove_pass}刀：定位 {zval}（步距 0.6 mm）", False))
                continue
            if re.match(r"^G1 X[\d.]+(?: F[\d.]+)?\s*;", s):
                xval = re.search(r"X([\d.]+)", s).group(1)
                if groove_layer == 1 and groove_pass == 0:
                    groove_pass = 1
                    notes.append((f"第1层·第1刀：扎至 X{xval}（F0.08/rev）", False))
                else:
                    hint = ""
                    if groove_layer == 2 and xval in ("5.44", "5.13", "4.82"):
                        hint = "（阶梯预挖缩颈斜肩！）"
                    elif groove_layer == 2 and xval in ("5.648", "5.646", "5.644"):
                        hint = "（微锥递减）"
                    notes.append((f"第{groove_layer}层·第{groove_pass}刀：扎至 X{xval}{hint}", False))
                continue
            if s == "G28 U0 ;":
                groove_layer = 0
                notes.append(("X1 回参考点", False))
                continue

        # Fallback precise dictionary by exact block text / section context
        if s == "(*** MACHINING ***) ;":
            notes.append(("标题：正式加工开始", False))
        elif s == "(*** CUT-OFF PREPARATION ***) ;":
            notes.append(("标题：切断准备", False))
        elif s == "(*** END LOOP ***) ;":
            notes.append(("标题：循环结束", False))
        elif s == "M9200 ;":
            notes.append(("等待码 M9200（等 +B 排料完/缩顶杆，进入切断准备）", False))
        elif s == "M9201 ;":
            notes.append(("等待码 M9201（通知 +B 副轴接近）", False))
        elif s == "M9202 ;":
            notes.append(("等待码 M9202（等 +B G924 夹紧工件）", False))
        elif s == "M9203 ;":
            notes.append(("等待码 M9203（通知 +B 已切断至中心）", False))
        elif s == "M9204 ;":
            notes.append(("等待码 M9204（全轴停机同步）", False))
        elif s == "M9205 ;":
            notes.append(("等待码 M9205（循环末停同步）", False))
        elif s == "M9206 ;":
            notes.append(("等待码 M9206（重返起点同步）", False))
        elif s == "G28 U0 ;":
            notes.append(("X1 回参考点", False))
        elif s == "G40 ;":
            notes.append(("取消刀尖半径补偿 G40（安全习惯）", False))
        elif s == "G95 ;":
            notes.append(("确认每转进给 G95（mm/rev）", False))
        elif s == "G94 ;":
            notes.append(("切为每分进给 G94（mm/min）", False))
        elif s == "G97 ;":
            notes.append(("确认恒转速模式 G97（rpm）", False))
        elif s == "G18 ;":
            notes.append(("设为 Z-X 车削平面 G18", False))
        elif s == "G0 Y0 ;" or s == "G0 Y0. ;":
            notes.append(("Y1 归中心 0", False))
        elif s == "T0 M1 ;":
            notes.append(("取消刀号并设选停 M1", False))
        elif s == "M1 ;":
            notes.append(("选择性停止 M1", False))
        elif s == "/ M47 ;":
            notes.append(("跳段可选：开 120–340 bar 高压泵 M47", False))
        elif s == "/ M610 ;":
            notes.append(("跳段可选：开 YV70 高压油阀 M610", False))
        elif s == "/ M611 ;":
            notes.append(("跳段可选：关 YV70 高压油阀 M611", False))
        elif s == "M611 ;":
            notes.append(("显式关 YV70 高压油阀 M611（无跳段符，必关）", False))
        elif s == "/ M901 M1 M1 ;":
            notes.append(("跳段可选：开 T211 专用油（可选插口1 输出1）", False))
        elif s == "/ M901 M1 M0 ;":
            notes.append(("跳段可选：关 T211 专用油（M901 M1 M0）", False))
        elif s == "/ M901 M2 M1 ;":
            notes.append(("跳段可选：开 T242 专用油（可选插口1 输出2）", False))
        elif s == "/ M901 M2 M0 ;":
            notes.append(("跳段可选：关 T242 专用油（M901 M2 M0）", False))
        elif s == "M9 ;":
            notes.append(("关冷却液总阀 M9", False))
        elif s == "M105 ;":
            notes.append(("停主轴 S1", False))
        elif s == "M1105 ;":
            notes.append(("停 S11 交叉动力头", False))
        elif s == "M2105 ;":
            notes.append(("停 S21 刀台 2 动力头", False))
        elif s == "M121 ;":
            notes.append(("M121 结束单件循环计时", False))
        elif s == "M0 (STOP A END OF CYCLE) ;":
            notes.append(("循环末端停止 M0（如开单周期）", False))
        elif s == "/ M8 ;":
            notes.append(("跳段可选：重新开冷却液准备下件", False))
        elif s == "G4 X1 ;":
            notes.append(("延时 1 秒稳压", False))
        elif s == "M99 P1 ;":
            notes.append(("跳回程序段 N1 连续循环", False))
        elif s == "M2 ;":
            notes.append(("程序结束符 M2", False))
        elif "T111 D0 (FACE- TURNING_55_R0.2)" in s:
            notes.append(("调用 T111（55° 端面/外圆精车刀，R0.2）", False))
        elif "T111 D0 ;" == s:
            role = {
                2: "调用 T111（粗车前半段 Ø6.0 留尾根）",
                3: "调用 T111（精车 Ø5.5 螺纹坯与 Ø4.6 缩颈）",
                4: "调用 T111（三明治第2步：反向倒角+削牙顶+清尾）",
            }.get(seen_t111, "调用 T111（55° 外圆精车刀）")
            notes.append((role, False))
        elif s == "(OD TURN 55-RIGHT-R0.2 ) ;":
            notes.append(("说明：55° 右偏外圆车刀（R0.2）", False))
        elif s == "(cao-dao-1.0MM ) ;":
            notes.append(("说明：1.0 mm 外槽刀", False))
        elif "T241 D0 (dian_zuan)" in s:
            notes.append(("调用 T241（正面中心点钻）", False))
        elif "T242 D0 (ZUAN-3.25)" in s:
            notes.append(("调用 T242（Φ3.25 盲孔钻头）", False))
        elif "T114 D0 (luo_wen_dao-60)" in s:
            role = "调用 T114（60° 外螺纹刀，M5.5×0.5）" if seen_t114 == 1 else "调用 T114（三明治第3步：浅半扣春刀清槽）"
            notes.append((role, False))
        elif s == "M103 S3500 P1 ;":
            notes.append(("主轴正转 3500 rpm（P1）", False))
        elif s == "M103 S2500 P1 ;":
            notes.append(("主轴正转 2500 rpm（P1）", False))
        elif s == "M103 S3000 P1 ;":
            notes.append(("主轴正转 3000 rpm（P1）", False))
        elif s == "M103 G97 S1000 P1 ;":
            notes.append(("恒转速 G97 正转 1000 rpm（P1，车牙禁 G96！）", False))
        elif s == "G0 Z0.5 ;":
            notes.append(("Z1 定位至端面前 Z0.5", False))
        elif s == "G0 X6.5 ;":
            notes.append(("接近棒料外缘 Ø6.5", False))
        elif s == "G1 X7.0 Z-0.3 F0.05 ;":
            notes.append(("棒头外缘预倒角至 Ø7.0 Z-0.3（F0.05，保留端面刚性）", False))
        elif s == "G0 Z2.0 ;":
            notes.append(("接近/退至端面前安全位 Z2.0", False))
        elif s == "G0 X0 ;":
            notes.append(("X1 对正主轴中心 X0", False))
        elif s == "G1 Z-1.25 F30. ;":
            notes.append(("慢进 Z-1.25 点定心窝兼孔口倒角（F30. mm/min）", False))
        elif s == "Z1.0 ;":
            notes.append(("Z1 定位至端面前 Z1.0", False))
        elif s == "G0 X6.0 ;":
            notes.append(("切入粗车外圆径 Ø6.0", False))
        elif s == "G1 Z-6. F0.05 ;":
            notes.append(("粗车前半段 Ø6.0 至 Z-6.（后半段留粗根！）", False))
        elif s == "G1 X7. Z-6.2 ;":
            notes.append(("斜拉至 Ø7. Z-6.2 留过渡肩", False))
        elif s == "G1 Z-6.5 ;":
            notes.append(("顺走至 Z-6.5 退清", False))
        elif s == "Z2.1 ;":
            notes.append(("Z1 移至安全位 Z2.1", False))
        elif s == "G0 X9. ;":
            notes.append(("径向接近/退至安全径 Ø9.", False))
        elif s == "G0 Z2.1 ;":
            notes.append(("确认端面前 Z2.1", False))
        elif s == "G0 X0.216 ;":
            notes.append(("下至端面切入起点 Ø0.216（含 R0.2 刀尖补偿）", False))
        elif s == "G1 X5.5 Z-0.61 F0.02 ;":
            notes.append(("斜车前倒角至螺纹前坯 Ø5.5 Z-0.61（F0.02）", False))
        elif s == "G1 Z-3.518 ;":
            notes.append(("车螺纹前坯 Ø5.5 至 Z-3.518", False))
        elif s == "G1 X4.6 Z-5.15 ;":
            notes.append(("斜车至 Ø4.6 Z-5.15（薄壁缩颈最薄 0.675mm！）", False))
        elif s == "G1 Z-6. ;":
            notes.append(("拉平缩颈底 Ø4.6 至 Z-6.", False))
        elif s == "G1 X6.366 ;":
            notes.append(("径向抬至尾肩起点 Ø6.366", False))
        elif s == "G1 X7.0 Z-6.354 ;":
            notes.append(("倒尾肩角至 Ø7.0 Z-6.354", False))
        elif s == "G1 Z-6.654 ;":
            notes.append(("顺车过渡段至 Z-6.654（仍留尾端粗根）", False))
        elif s == "G0 X9.272 ;":
            notes.append(("快退至安全径 Ø9.272", False))
        elif s == "G0 Z1. ;":
            notes.append(("定位起刀端面外 Z1.（2×螺距加减速空刀距）", False))
        elif s == "G0 X10. ;":
            notes.append(("退刀安全径 Ø10.", False))
        elif s == "G0 Z-0.62 ;":
            notes.append(("移至前倒角根部 Z-0.62（准备反向挑毛刺）", False))
        elif s == "G0 X6. ;":
            notes.append(("接近 Ø6.", False))
        elif s == "G1 X5.5 F0.02 ;":
            notes.append(("贴入牙口根径 Ø5.5（F0.02）", False))
        elif s == "G1 X0.216 Z2.1 ;":
            notes.append(("反向外挑前倒角至 Ø0.216 Z2.1（反刮毛刺！）", False))
        elif s == "G1 X5.5 Z-0.6 F0.02 ;":
            notes.append(("顺修前倒角至 Ø5.5 Z-0.6（F0.02）", False))
        elif s == "G1 X6. ;":
            notes.append(("径向抬至 Ø6.", False))
        elif s == "G1 Z0. ;":
            notes.append(("移至端面 Z0.", False))
        elif s == "G1 X5.35 ;":
            notes.append(("下至削平牙顶径 Ø5.35", False))
        elif s == "G1 X5.35 Z-3.518 ;":
            notes.append(("沿牙顶轻刮至 Z-3.518（削平翻边去毛刺）", False))
        elif s == "G1 X4.6 Z-5.13 ;":
            notes.append(("斜修缩颈至 Ø4.6 Z-5.13", False))
        elif s == "G1 X6.99 Z-6.354 ;":
            notes.append(("精修尾肩角至 Ø6.99 Z-6.354", False))
        elif s == "G1 Z-10.654 ;":
            notes.append(("首次精车后半段 Ø6.99 夹持外圆至 Z-10.654！", False))
        elif s == "G21 X4.95 Z-5.6 F0.5 ;":
            notes.append(("G21 浅半扣春刀 X4.95（比底径浅 0.025mm 半径清槽）", False))
        elif s == "G0 X10.0 ;":
            notes.append(("快退/接近安全径 Ø10.0", False))
        elif s == "G0 Y0 T110 D0 M103 S2000 P1 ;":
            notes.append(("调切断刀 T110 Y0，主轴正转 2000 rpm（P1）", False))
        elif s == "G911 ;":
            notes.append(("G911 切断前 Z1 定位（此后保持 Z1 不动待拾取）", False))
        elif s == "G0 X7.5 ;":
            notes.append(("切断刀接近棒外 Ø7.5", False))
        elif s == "G1 X0 F0.01 ;":
            notes.append(("进给切断至中心 X0（F0.01/rev 低进给保光面）", False))
        elif s == "G1 X-1 F0.03 (END OF CUTOFF) ;":
            notes.append(("过心切断至 X-1（F0.03，防中心连筋）", False))
        elif s == "G97 (CONSTANT CUT-OFF CANCELLATION) ;":
            notes.append(("取消恒线速 G97", False))
        else:
            notes.append((f"原代码段：{s}", False))

    assert len(notes) == len(lines), f"+A notes {len(notes)} != {len(lines)}"
    return notes


def build_notes_b(lines: list[str]) -> list[tuple[str, bool]]:
    """Return (note, is_caution) for every 1-indexed line in +B."""
    notes: list[tuple[str, bool]] = []
    slot_z = "0.3"
    in_polar = False
    quad_idx = 0
    seen_t550_x0 = 0
    after_g17 = False

    for idx, raw in enumerate(lines, start=1):
        s = raw.strip()
        if idx == len(lines) and s == "":
            notes.append(("文件末尾换行", False))
            continue
        if s == "%":
            notes.append(("程序传输开始符" if idx == 1 else "程序传输结束符", False))
            continue
        if s.startswith("O8888"):
            notes.append(("主程序号 O8888（通道 2 / +B 背轴侧，活塞帽）", False))
            continue
        if s == "(*** ***) ;":
            notes.append(("— 分隔空行 —", False))
            continue
        if s.startswith("(# TOOL :"):
            t = re.search(r"(T\d+)", s).group(1)
            a = re.search(r"A(\d+)", s).group(1)
            g = re.search(r"(G\d+)", s).group(1)
            p = re.search(r"P(\d+)", s).group(1)
            holder_desc = {
                "390226": "ESX16 固定座",
                "398558": "Ø22 固定座",
                "398537": "S51 下部旋转钻座",
                "386792": "PF61 深钻双座",
            }.get(a, a)
            if t == "T550":
                notes.append((f"T-MI 目录：{t}({g}/P{p}) {holder_desc}｜WX-0.18 WZ-0.09 实机磨耗", False))
            elif t in ("T610", "T611"):
                notes.append((f"T-MI 目录：{t}({g}/P{p}) {holder_desc} ⚠ 与 T510/520/550/580 互斥", True))
            else:
                notes.append((f"T-MI 目录：{t}({g}/P{p}) {holder_desc}（当前程序未调用/预留）" if t not in ("T570",) else f"T-MI 目录：{t}({g}/P{p}) {holder_desc}（I570 旋转刀，本程序主铣）", False))
            continue

        # B0
        if s == "M9000 ;":
            notes.append(("等待码 M9000（与 +A 初始化同步）", False))
        elif s == "(*** INITIALISATION ***) ;":
            notes.append(("标题：系统初始化", False))
        elif s == "M10 ;":
            notes.append(("夹紧副主轴 S4 夹头", False))
        elif s == "G900 ;":
            notes.append(("G900 初始化并计算 G55", False))
        elif s.startswith("M702 M2 M22"):
            notes.append(("设 Z4 轴扭矩限制参数值 22（拾取保护）", False))
        elif s.startswith("M702 M3 M3000"):
            notes.append(("设 Z4 轴伺服滞后误差阈值 3000", False))
        elif s == "M9001 ;":
            notes.append(("等待码 M9001（初始化完成）", False))
        elif s == "(*** AXIS REF ***) ;":
            notes.append(("标题：副主轴回参考点", False))
        elif s == "G28 W0 (REF Z4) ;":
            notes.append(("Z4 回参考点（W0，全机最先回零轴）", False))
        elif s == "G28 U0 V0 (REF X4 Y4) ;":
            notes.append(("X4/Y4 回参考点（U0 V0）", False))
        elif s == "M9002 ;":
            notes.append(("等待码 M9002（回基准同步）", False))
        elif s == "G919 ;":
            notes.append(("G919 开机/复位时副轴残件推出或保持", False))
        elif s == "M9003 ;":
            notes.append(("等待码 M9003（进入循环）", False))
        elif s == "(*** START LOOP ***) ;":
            notes.append(("标题：循环起点", False))
        elif s == "N1 M120 ;":
            notes.append(("N1 段 M120 开启循环计时/计数", False))
        elif s == "M9004 ;":
            notes.append(("等待码 M9004（与 +A 送料同步）", False))
        elif s == "G55 ;":
            notes.append(("激活/确认背加工工件坐标系 G55", False))
        elif s == "M405 ;":
            notes.append(("停副主轴 S4", False))
        elif s == "M9005 ;":
            notes.append(("等待码 M9005（进入背加工，与 +A 全并行）", False))
        elif s == "(*** MACHINING ***) ;":
            notes.append(("标题：背加工开始", False))
        # B1
        elif s == "T570 D0 (xi_dao_1.0) ;":
            notes.append(("调用 T570（Φ1.0 立铣刀，装 S51 座 A398537）", False))
        elif s == "M405 (STOP MAIN) ;":
            notes.append(("确认停副轴 S4", False))
        elif s == "M415 (C AXIS ON) ;":
            notes.append(("副轴 S4 切入 C 轴分度轮廓模式", False))
        elif s == "G0 C.0 ;":
            notes.append(("C4 定位 0.0°（槽线沿 X4 轴）", False))
        elif s == "G17 ;":
            after_g17 = True
            notes.append(("切为 X-Y 钻铣平面 G17（⚠ 结束时未显式恢复 G18）", True))
        elif s == "G94 ;":
            notes.append(("每分进给 G94（mm/min）", False))
        elif s == "M5103 S5500 P51 ;":
            notes.append(("启 S51 动力头正转 5500 rpm（P51）", False))
        elif s == "G0 Y0. X10.128 ;":
            notes.append(("定位槽外安全起点 X10.128（半径 5.064 > Ø7 半径 3.5 + R0.5）", False))
        elif s == "Z0.3 ;":
            slot_z = "0.3"
            notes.append(("切入预留余量上方 Z0.3（缓冲切入冲击！）", False))
        elif s == "G1 X-10.128 F170. ;":
            notes.append(("第1层(Z0.3)：负向通心铣槽至 X-10.128（F170）⚠ 无显式 M8", True))
        elif re.match(r"^G1 Z(-?[\d.]+)\s*;$", s) and not in_polar:
            slot_z = re.search(r"Z(-?[\d.]+)", s).group(1)
            notes.append((f"Z 向切深 -0.1 mm → Z{slot_z}", False))
        elif s in ("G1 X10.128 ;", "G1 X-10.128 ;") and not in_polar:
            dir_s = "正向" if "X10.128" in s else "负向"
            extra = "（第16层槽底到位！）" if slot_z == "-1.2" else ""
            notes.append((f"Z{slot_z} {dir_s}往复铣槽{extra}", False))
        elif s == "G0 Z2.0 ;":
            notes.append(("抬刀至端面前安全位 Z2.0", False))
        elif s == "G0 X-8.498 ;":
            notes.append(("移至棒外安全半径 x=-4.249（极坐标前置点）", False))
        elif s == "G12.1 ;":
            in_polar = True
            quad_idx = 0
            notes.append(("开启极坐标插补模式 G12.1（X=直径，C=半径毫米）", False))
        elif s == "G13.1 ;":
            in_polar = False
            notes.append(("取消极坐标插补模式 G13.1", False))
        elif in_polar:
            if "C0.885" in s or "C-0.885" in s:
                quad_idx += 1
                quad_names = {1: "象限①(-X,+C)", 2: "象限②(-X,-C)", 3: "象限③(+X,+C)", 4: "象限④(+X,-C)"}
                caution = "F4000" in s and "F4000." not in s
                tail = " ⚠ 漏小数点（本机参数为毫米制时宜补点）" if caution else ""
                notes.append((f"{quad_names.get(quad_idx, '槽口')} 定位起刀点（r=4.34＞4.0 棒外空域）{tail}", caution))
            elif s == "G1 Z2. ;":
                notes.append(("先下至安全面 Z2.", False))
            elif s == "G1 Z-1.2 F800. ;":
                notes.append(("在棒外安全空域直下至槽底 Z-1.2（F800）", False))
            elif "C0.1 F100." in s or "C-0.1 F100." in s:
                notes.append(("精确 45.00° 线性斜切倒掉槽口外圆锐边（|Δx|=|Δy|=0.785）", False))
            elif s in ("G1 X-6.872 ;", "G1 X6.872 ;"):
                notes.append(("沿槽口平推 0.028 mm（单边）收清交线毛刺", False))
            elif s == "G1 Z5. F500. ;":
                notes.append(("抬刀 Z5.（F500.；后 3 处为 F800.）", True))
            elif s == "G1 Z5. F800. ;":
                notes.append(("抬刀至安全高 Z5.（F800.）", False))
            else:
                notes.append((f"极坐标插补段：{s}", False))
        elif s == "M416 ;":
            notes.append(("取消 S4 C 轴轮廓模式", False))
        elif s == "M5105 ;":
            notes.append(("停 S51 动力头", False))
        elif s == "G28 W0 ;":
            notes.append(("Z4 回参考点", False))
        elif s == "T0 M1 ;":
            notes.append(("取消刀号并设选停 M1", False))
        # B2
        elif s == "T550 D0 (FINISH TURNING) ;":
            notes.append(("调用 T550（背端面/外圆精车刀，第 1 役剃毛刺！）", False))
        elif s == "M403 S3000 P4 ;":
            notes.append(("副轴 S4 正转 3000 rpm（P4）", False))
        elif s == "G95 ;":
            notes.append(("切回每转进给 G95（⚠ 未显式补 G18，建议补写）", after_g17))
        elif s == "G0 X0. Y0 ;":
            notes.append(("对中心 X0. Y0", False))
        elif s == "Z2.1 ;":
            notes.append(("接近端面前 Z2.1", False))
        elif s == "G0 X0. Z2.1 ;":
            notes.append(("重复定位 X0. Z2.1（原程序保留）", False))
        elif s == "G0 X0. ;":
            seen_t550_x0 += 1
            notes.append(("确保贴中心起点 X0.", False))
        elif s == "G1 Z0. F0.01 ;":
            notes.append(("慢贴中心 Z0.（F0.01 消中心凸点，锁总长 10.0 mm）", False))
        elif s == "G1 X6.5 ;":
            notes.append(("由中心向外平端面至 Ø6.5（剃掉槽口翻边毛刺！）", False))
        elif s == "G1 X7.0 Z-0.35 ;":
            notes.append(("倒背端外角 C0.35 至 Ø7.0 Z-0.35", False))
        elif s == "G1 Z-4.5 ;":
            notes.append(("顺车背外圆 Ø7.0 至 Z-4.5（剃净槽口外壁毛刺）", False))
        elif s == "G0 X15.29 ;":
            notes.append(("径向快退至安全径 Ø15.29", False))
        elif s == "G0 Z2. ;":
            notes.append(("轴向退至 Z2.", False))
        elif s == "G28 W0.0 ;":
            notes.append(("Z4 回参考点", False))
        # B3
        elif s == "G55 (Z4 ZERO OFFSET FOR BACKWORK MACHINING) ;":
            notes.append(("确认 G55 背加工偏置坐标", False))
        elif s == "G0 X0 T500 ;":
            notes.append(("选虚拟排料位 T500（X0）", False))
        elif s == "Z4. ;":
            notes.append(("Z4 移至排料位 Z4.", False))
        elif s == "M11 (OPEN THE COLLET S4) ;":
            notes.append(("松开副主轴 S4 夹头", False))
        elif s == "G4 X0.5 ;":
            notes.append(("延时 0.5 秒等待夹头全开", False))
        elif s == "M84 ;":
            notes.append(("M84 机械顶杆伸出弹出成品（保持伸出防回吸！）", False))
        elif s == "G4 X1.0 ;":
            notes.append(("延时 1.0 秒确保零件彻底落入接料盘", False))
        elif s == "/ M902 M2 M1 ;":
            notes.append(("跳段可选：开背轴吹油（可选插口2 输出2）", False))
        elif s == "/ M902 M2 M0 ;":
            notes.append(("跳段可选：关背轴吹油（M902 M2 M0）", False))
        elif s == "N808 ;":
            notes.append(("N808 调机书签：首件空副轴可跳至此直奔接料", True))
        elif s == "M11 ;":
            notes.append(("确认副轴夹头开启准备拾取", False))
        elif s == "M9200 ;":
            notes.append(("等待码 M9200（与 +A 切断准备同步）", False))
        elif s == "M85 ;":
            notes.append(("M85 缩回机械顶杆（在确认接料前才缩回）", False))
        elif s == "G28 U0 (REF X4) ;":
            notes.append(("X4 回参考点（REF X4）", False))
        elif s == "M9201 ;":
            notes.append(("等待码 M9201（与 +A 拾取定位同步）", False))
        # B4
        elif s == "(*** PART PICKOFF ***) ;":
            notes.append(("标题：副主轴拾取", False))
        elif s == "G915 (SHIFTING FOR WORK IN OPERATION) ;":
            notes.append(("G915 计算并激活副主轴实时拾取零点", False))
        elif s == "G97 ;":
            notes.append(("取消恒线速 G97", False))
        elif s == "G0 X0 Z2.0 T400 M404 S2000 P4 (APPROACH BACK SPINDLE) ;":
            notes.append(("T400 接近 Z2.0 X0，副轴反转 2000 rpm（P4）", False))
        elif s == "M418 (SYNCHRO PHASE) ;":
            notes.append(("M418 主副轴相位同步（转速一致+相位对齐）", False))
        elif s == "M702 M4 M1 (TORQUE LIMIT Z4) ;":
            notes.append(("开启 Z4 轴扭矩限制监控", False))
        elif s == "M702 M5 M1 ;":
            notes.append(("开启 Z4 轴伺服滞后误差监控", False))
        elif s == "(ENABLE SERVO-LAG CHECK Z4) ;":
            notes.append(("说明：启用 Z4 伺服滞后检查（对应上一行）", False))
        elif s == "G924 A2000 ;":
            notes.append(("G924 A2000 慢进拾取（2000 mm/min）并夹紧工件", False))
        elif s == "M9202 ;":
            notes.append(("等待码 M9202（通知 +A 开始切断）", False))
        elif s == "M9203 ;":
            notes.append(("等待码 M9203（等 +A 切断至中心）", False))
        elif s == "G1 G94 W2 F2000 (CHECK BREAKAGE CUTOFF TOOL) ;":
            notes.append(("W2 增量拉动检查切断刀是否破损/粘连", False))
        elif s == "M702 M5 M0 (Z4 DISABLE SERVO-LAG CHECK) ;":
            notes.append(("关闭 Z4 伺服滞后误差监控", False))
        elif s == "M702 M4 M0 (Z4 TORQUE LIMIT CANCELLATION) ;":
            notes.append(("关闭 Z4 扭矩限制监控", False))
        elif s == "G95 (FOR LOOP START) ;":
            notes.append(("恢复每转进给 G95 供下一循环使用", False))
        elif s == "G28 W0 (RETRACT BACK SPINDLE) ;":
            notes.append(("Z4 带件回参考点", False))
        elif s == "(*** END LOOP ***) ;":
            notes.append(("标题：循环结束", False))
        elif s == "M121 ;":
            notes.append(("M121 结束单件循环计时", False))
        elif s == "M9204 ;":
            notes.append(("等待码 M9204（停机同步）", False))
        elif s == "M9205 ;":
            notes.append(("等待码 M9205（循环末停同步）", False))
        elif s == "M0 (STOP A END OF CYCLE) ;":
            notes.append(("循环末端停止 M0（开单周期时停）", False))
        elif s == "M9206 ;":
            notes.append(("等待码 M9206（重返起点同步）", False))
        elif s == "M99 P1 ;":
            notes.append(("跳回程序段 N1 连续循环", False))
        elif s == "M2 ;":
            notes.append(("程序结束符 M2", False))
        else:
            notes.append((f"原代码段：{s}", False))

    assert len(notes) == len(lines), f"+B notes {len(notes)} != {len(lines)}"
    return notes


def render_section_html(
    sec_list: list[tuple[str, str, str, str, int, int]],
    lines: list[str],
    notes: list[tuple[str, bool]],
) -> str:
    blocks: list[str] = []
    for sid, tag, title, summary, l_start, l_end in sec_list:
        cnt = l_end - l_start + 1
        rows: list[str] = []
        for lno in range(l_start, l_end + 1):
            raw = lines[lno - 1]
            note, caution = notes[lno - 1]
            row_cls = []
            if is_wait_line(raw):
                row_cls.append("row-wait")
            if caution:
                row_cls.append("row-warn")
            cls_attr = f' class="{" ".join(row_cls)}"' if row_cls else ""
            code_html = highlight_nc(raw)
            note_html = html.escape(note)
            if raw == "":
                note_html = f'<span class="eof-note">{note_html}</span>'
            rows.append(
                f"<tr{cls_attr}>"
                f'<td class="col-ln">{lno}</td>'
                f'<td class="col-code"><code>{code_html}</code></td>'
                f'<td class="col-note">{note_html}</td>'
                f"</tr>"
            )
        blocks.append(
            f'<section class="op-block">'
            f'<div class="op-head">'
            f'<div class="op-head-top">'
            f'<span class="op-id">{html.escape(sid)}</span>'
            f'<span class="op-title">{html.escape(title)}</span>'
            f'<span class="op-tag">{html.escape(tag)}</span>'
            f"</div>"
            f'<div class="op-meta">行号 L{l_start}–L{l_end} · 共 {cnt} 行</div>'
            f'<div class="op-summary">{html.escape(summary)}</div>'
            f"</div>"
            f'<table class="code-tbl"><tbody>{"".join(rows)}</tbody></table>'
            f"</section>"
        )
    return "\n".join(blocks)


def recompute_sections_a(lines: list[str]) -> list[tuple[str, str, str, str, int, int]]:
    """Anchor exact 1-indexed boundaries directly from the NC lines."""
    def find_idx(substr: str, start: int = 0) -> int:
        for i in range(start, len(lines)):
            if substr in lines[i]:
                return i + 1
        raise ValueError(f"Marker not found: {substr}")

    a1 = find_idx("(*** MACHINING ***)")
    a2 = find_idx("T241 D0") - 1  # M103 S2500
    a3 = find_idx("T242 D0") - 1  # M103 S3000
    a4 = find_idx("T111 D0 ;") - 2  # G40
    a5 = find_idx("T211 D0 ;") - 2  # G40
    a6 = find_idx("T111 D0 ;", a5 + 5) - 2
    a7 = find_idx("T114 D0", a6 + 5) - 2
    a8 = find_idx("T111 D0 ;", a7 + 5) - 2
    a9 = find_idx("T114 D0", a8 + 5) - 2
    a10 = find_idx("M9200 ;")
    end = len(lines)

    meta = [
        ("A0", "框架", "初始化、B II 轴按序回零与静止送料骨架（G800–G803 / G28 B90 / M9000–M9005）",
         "定义棒径 Ø7.0、件长 10.0、副轴拾取 5.0、正余 E0.1、背余 F0.5、动力导套 G803 A2、切断刀 T110；回参考点含 B II 轴 G28 B90；执行 G910 B1 首切、料尾检测与 G912 B0 C1 静止送料（主轴不转防导套擦伤）。", 1, a1 - 1),
        ("A1", "预倒角", "T111 · 棒头外缘预倒角去毛刺",
         "调用 55° 精车刀 T111（S3500），不先平端面而直接切 X6.5→X7.0 Z-0.3 预倒棒头毛刺（0.1 mm 正端余量留待 A6/A8 修整），随后 / M611 确认关闭高压油阀。", a1, a2 - 3),
        ("A2", "点钻", "T241 · 正面中心点钻定心兼孔口倒角",
         "G94 每分进给模式，S2500，从 Z2.0 慢进至 Z-1.25（F30. mm/min）打定心窝，防后续 Ø3.25 钻头偏心颤振并兼顾孔口轻微去刺。", a2 - 2, a3 - 3),
        ("A3", "盲孔钻", "T242 · Φ3.25 啄钻正面盲孔至 Z-6.",
         "S3000，开 / M901 M2 专用切削油，G83.6 Z-6. Q1500 F105.（步距 1.5 mm）。按 118° 钻尖高 0.975 mm 换算，有效直孔深 5.025 mm，L/D=1.55。⚠ G83.6 后漏写 G80 即执行 G0 Z2.0。", a3 - 2, a4 - 3),
        ("A4", "粗外圆", "T111 · 粗车前半段 Ø6.0 外圆并留尾端粗根",
         "开 / M47 / M610（YV70 高压油），S3500 仅粗车 Ø6.0 至 Z-6. 并斜拉至 X7. Z-6.2/Z-6.5，故意保留后半段 Ø7.0 母材粗根锚在导套内以维持刚性。", a4 - 2, a5 - 3),
        ("A5", "排槽断屑", "T211 · 1.0 mm 外槽刀双层排槽 + 阶梯锥底开粗",
         "核心绝招！1.0 mm 槽刀按 0.6 mm 步距（搭接 0.4 mm 防飞环）在 Z-0.5~Z-5.9 分两层 10 刀径向直扎：第 1 层统一扎至 X5.8；第 2 层在 Z-2.3~-4.1 微锥递减（5.648→5.644），Z-4.7~-5.9 按 5.44→5.13→4.82 阶梯预挖斜槽，为 0.675 mm 薄壁缩颈卸荷防振刀。", a5 - 2, a6 - 3),
        ("A6", "半精/精坯", "T111 · 车削螺纹前坯 Ø5.5 与 Ø4.6 薄壁缩颈",
         "S3500、F0.02 低进给修出 M5.5×0.5 螺纹坯 Ø5.5（Z-0.61~-3.518）、斜肩至 Ø4.6（Z-5.15~-6.0，此处最薄壁仅 0.675 mm），斜扩至 X7.0 Z-6.354/Z-6.654，尾端仍保留粗根。", a6 - 2, a7 - 3),
        ("A7", "外螺纹①", "T114 · G21 显式 11 刀精车 M5.5×0.5 外螺纹",
         "60° 外螺纹刀 S1000 G97，G21 从 X5.4 恒步距 0.05 mm 递减至 X4.9（共 11 刀），终点 Z-5.6 落入 Ø4.6 缩颈空刀区防撞肩。", a7 - 2, a8 - 3),
        ("A8", "修顶留尾", "T111 · 反向挑前倒角 + 削牙顶 X5.35 + 精车尾端 Ø6.99",
         "三明治去毛刺第 2 步！先自 Z-0.62 反向外挑前倒角（X5.5 Z-0.62→X0.216 Z2.1），再顺修倒角并削平牙顶至 X5.35 刮除翻边；直到此刻才首次精车后半段夹持外圆 Ø6.99 至 Z-10.654。", a8 - 2, a9 - 3),
        ("A9", "外螺纹②", "T114 · 三明治去毛刺收官：G21 X4.95 浅半扣春刀清槽",
         "回切 T114 保持原螺距 F0.5、Z-5.6，仅在比底径 X4.9 浅 0.025 mm（半径）的 X4.95 轻走 1 刀，剔除倒角/削顶推回牙槽的毛刺且不伤牙底。", a9 - 2, a10 - 2),
        ("A10", "切断", "T110 · 副轴夹持切断与循环收尾",
         "M9200 切断准备（G911 定位、S2000），M9201–M9202 等 +B 夹紧后 F0.01 切至 X0、M9203 后 F0.03 过心至 X-1 防连筋；M121 计节拍，显式 M611/M9/停轴，M99 P1 循环。", a10 - 1, end),
    ]
    # Make strictly contiguous and cover 1..end with zero gaps/overlaps
    fixed = []
    cur = 1
    for i, (sid, tag, title, summary, _, s_end) in enumerate(meta):
        if i == len(meta) - 1:
            fixed.append((sid, tag, title, summary, cur, end))
        else:
            # Split cleanly right before next tool block's (*** ***) marker if present
            nxt_marker = meta[i + 1][4]
            fixed.append((sid, tag, title, summary, cur, nxt_marker - 1))
            cur = nxt_marker
    # Actually anchor splits at the first line of each logical section (no orphan separator at top)
    actual_starts = [
        1,
        find_idx("(*** MACHINING ***)"),
        find_idx("M103 S2500 P1 ;"),
        find_idx("M103 S3000 P1 ;"),
        find_idx("G40 ;", find_idx("T242 D0")),
        find_idx("G40 ;", find_idx("T111 D0 ;")),
        find_idx("G40 ;", find_idx("T211 D0 ;")),
        find_idx("G40 ;", find_idx("G0 X9.272 ;")),
        find_idx("G40 ;", find_idx("T114 D0")),
        find_idx("G40 ;", find_idx("G1 Z-10.654 ;")),
        find_idx("M9200 ;"),
    ]
    out = []
    for i, (sid, tag, title, summary, _, _) in enumerate(meta):
        st = actual_starts[i]
        en = (actual_starts[i + 1] - 1) if i + 1 < len(meta) else end
        out.append((sid, tag, title, summary, st, en))
    return out


def recompute_sections_b(lines: list[str]) -> list[tuple[str, str, str, str, int, int]]:
    def find_idx(substr: str, start: int = 0) -> int:
        for i in range(start, len(lines)):
            if substr in lines[i]:
                return i + 1
        raise ValueError(f"Marker not found: {substr}")

    b1 = find_idx("T570 D0 (xi_dao_1.0)") - 2  # G55
    b2 = find_idx("T550 D0 (FINISH TURNING)") - 2  # G55
    b3 = find_idx("G0 X0 T500") - 4  # G28 W0
    b4 = find_idx("(*** PART PICKOFF ***)")
    end = len(lines)

    return [
        ("B0", "框架", "T-MI 10 把刀具目录 (# TOOL #)、扭矩滞后预设与基准初始化（M9000–M9005）",
         "内嵌 T-MI 自动导出的 T510–T611 刀具几何/磨耗快照（含 PF61 A386792 深钻互斥提示）；设 Z4 扭矩限制值 M22 与伺服滞后值 M3000，按序回零并执行 G919 残件管理，激活背加工坐标系 G55。", 1, b1 - 1),
        ("B1", "铣槽倒角", "T570 · Φ1.0 立铣刀 16 层往复铣通心一字槽 + G12.1 极坐标四口 45° 倒角",
         "借尚未车掉的 0.5 mm 背端余量缓冲切入冲击，S5500 G94 从 Z+0.3 至 Z-1.2 每层 0.1 mm 往复 16 层铣通心槽（X±10.128, F170）；随后开启 G12.1 极坐标插补，在棒外安全空域下刀，四象限精确 45° 倒掉槽口与 Ø7.0 外圆相贯的 4 处锐边。", b1, b2 - 1),
        ("B2", "精平剃刺", "T550 · 背端面 Z0 镜面精平 + C0.35 倒角与 Ø7.0 顺车剃毛刺",
         "先铣后车工艺精髓！S3000 G95 由中心 X0. 贴面（F0.01 消中心凸点锁总长 10.0），向外平端面、倒角 C0.35 并顺车 Ø7.0 至 Z-4.5，一次性剃净铣槽翻边毛刺。⚠ 未从 G17 显式切回 G18。", b2, b3 - 1),
        ("B3", "顶杆排料", "T500 · M84 机械顶杆排料、/ M902 M2 吹油与 N808 调机书签",
         "G55 下移至 T500 Z4.，松 S4（M11）后 M84 顶杆伸出保持至 M9200 才执行 M85 缩回，防止零件/切屑回吸；排料后专设 N808 书签供首件空副轴调机一键跳过排料进入接料。", b3, b4 - 1),
        ("B4", "拾取断刀", "T400 · G915/M418/M702/G924 副轴同步拾取与 W2 断刀检测",
         "G915 计算实时拾取零点，T400 M404 S2000 与主轴 M418 相位同步，开 Z4 扭矩/滞后双监控后 G924 A2000 夹持；切断后 G1 G94 W2 F2000 检查切断刀破损，关监控回零并 M99 P1 循环。", b4, end),
    ]


CSS = r"""
@page {
  size: A5 portrait;
  margin: 12mm 7.5mm 11mm 7.5mm;
  @top-left {
    content: "Tornos GT26 · O8888 实机测试版程序中文详注版";
    font-family: -apple-system, "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif;
    font-size: 6.5pt;
    color: #475569;
    border-bottom: 0.4pt solid #cbd5e1;
    padding-bottom: 1.5mm;
    margin-bottom: 2.5mm;
    white-space: nowrap;
    vertical-align: bottom;
  }
  @top-center {
    content: "";
    border-bottom: 0.4pt solid #cbd5e1;
    padding-bottom: 1.5mm;
    margin-bottom: 2.5mm;
    vertical-align: bottom;
  }
  @top-right {
    content: "A5 手机竖版";
    font-family: -apple-system, "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif;
    font-size: 6.5pt;
    color: #475569;
    border-bottom: 0.4pt solid #cbd5e1;
    padding-bottom: 1.5mm;
    margin-bottom: 2.5mm;
    white-space: nowrap;
    vertical-align: bottom;
  }
  @bottom-left {
    content: "";
    font-family: -apple-system, "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif;
    font-size: 6.5pt;
    color: #64748b;
    border-top: 0.4pt solid #cbd5e1;
    padding-top: 1.5mm;
    margin-top: 2.5mm;
    white-space: nowrap;
    vertical-align: top;
  }
  @bottom-center {
    content: "";
    border-top: 0.4pt solid #cbd5e1;
    padding-top: 1.5mm;
    margin-top: 2.5mm;
    vertical-align: top;
  }
  @bottom-right {
    content: "第 " counter(page) " / " counter(pages) " 页";
    font-family: -apple-system, "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif;
    font-size: 6.5pt;
    color: #475569;
    border-top: 0.4pt solid #cbd5e1;
    padding-top: 1.5mm;
    margin-top: 2.5mm;
    white-space: nowrap;
    vertical-align: top;
  }
}

* { box-sizing: border-box; }
body {
  margin: 0;
  padding: 0;
  font-family: -apple-system, "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif;
  font-size: 6.8pt;
  line-height: 1.35;
  color: #1e293b;
  background: #ffffff;
  -webkit-print-color-adjust: exact;
  print-color-adjust: exact;
}

.hero {
  background: linear-gradient(125deg, #0f172a 0%, #0f4c5c 55%, #115e59 100%);
  color: #ffffff;
  border-radius: 5px;
  padding: 8px 11px 9px;
  margin-bottom: 7px;
}
.hero-sub {
  font-size: 5.8pt;
  letter-spacing: 0.6px;
  color: #99f6e4;
  margin-bottom: 2px;
}
.hero-title {
  font-size: 12.2pt;
  font-weight: 700;
  margin: 0 0 3px;
  letter-spacing: 0.2px;
}
.hero-meta {
  font-size: 6.1pt;
  color: #e2e8f0;
}

.sec-h2 {
  font-size: 7.8pt;
  font-weight: 700;
  color: #0f172a;
  margin: 7px 0 3.5px;
  padding-left: 5px;
  border-left: 2.5px solid #0f766e;
}

.kv-tbl, .std-tbl {
  width: 100%;
  border-collapse: collapse;
  font-size: 6.0pt;
  margin-bottom: 4px;
}
.kv-tbl td {
  border: 0.4pt solid #cbd5e1;
  padding: 2.5px 4.5px;
  vertical-align: middle;
}
.kv-tbl td.k {
  background: #f1f5f9;
  color: #334155;
  font-weight: 600;
  width: 17%;
  white-space: nowrap;
}
.kv-tbl td.v {
  color: #0f172a;
  width: 33%;
}

.std-tbl th {
  background: #e2e8f0;
  color: #0f172a;
  font-weight: 700;
  text-align: left;
  border: 0.4pt solid #cbd5e1;
  padding: 2.5px 4px;
  font-size: 5.8pt;
}
.std-tbl td {
  border: 0.4pt solid #cbd5e1;
  padding: 2.2px 4px;
  vertical-align: top;
  line-height: 1.3;
}
.std-tbl tr:nth-child(even) td {
  background: #f8fafc;
}

.card-list {
  border: 0.4pt solid #cbd5e1;
  border-radius: 4px;
  padding: 4px 7px;
  background: #f8fafc;
  font-size: 6.0pt;
  line-height: 1.38;
  margin-bottom: 5px;
}
.card-list ol {
  margin: 0;
  padding-left: 14px;
}
.card-list li {
  margin-bottom: 2.4px;
}
.card-list li:last-child { margin-bottom: 0; }

.warn-box {
  border: 0.6pt solid #eab308;
  border-left: 2.8px solid #ca8a04;
  border-radius: 3px;
  background: #fefce8;
  padding: 4px 7px;
  font-size: 5.95pt;
  line-height: 1.36;
  margin-bottom: 5px;
}
.warn-box-title {
  font-weight: 700;
  color: #854d0e;
  margin-bottom: 2px;
}
.warn-box ol {
  margin: 0;
  padding-left: 14px;
  color: #422006;
}
.warn-box li { margin-bottom: 1.8px; }
.warn-box li:last-child { margin-bottom: 0; }

.legend-box {
  border: 0.4pt solid #cbd5e1;
  border-radius: 3px;
  background: #f8fafc;
  padding: 3.5px 6px;
  font-size: 5.8pt;
  line-height: 1.35;
  margin-bottom: 4px;
}

.page-break { page-break-before: always; break-before: page; }

.part-banner {
  background: linear-gradient(125deg, #0f172a 0%, #0f4c5c 100%);
  color: #ffffff;
  border-radius: 4px;
  padding: 5.5px 9px;
  margin-bottom: 6px;
}
.part-banner-title {
  font-size: 9.8pt;
  font-weight: 700;
  margin: 0 0 1.5px;
}
.part-banner-sub {
  font-size: 5.8pt;
  color: #cbd5e1;
}

.op-block {
  margin-bottom: 6px;
}
.op-head {
  border: 0.4pt solid #94a3b8;
  border-bottom: none;
  border-radius: 3px 3px 0 0;
  background: #eef2ff;
  padding: 3px 5.5px;
  break-after: avoid;
  page-break-after: avoid;
}
.op-head-top {
  display: flex;
  align-items: center;
  gap: 4px;
}
.op-id {
  background: #1e3a8a;
  color: #ffffff;
  font-weight: 700;
  font-size: 6.0pt;
  padding: 0.5px 3.5px;
  border-radius: 2px;
  flex-shrink: 0;
}
.op-title {
  font-weight: 700;
  font-size: 6.5pt;
  color: #0f172a;
  flex: 1;
}
.op-tag {
  background: #ffffff;
  border: 0.4pt solid #64748b;
  color: #334155;
  font-size: 5.2pt;
  padding: 0.5px 3.5px;
  border-radius: 8px;
  white-space: nowrap;
  flex-shrink: 0;
}
.op-meta {
  font-size: 5.3pt;
  color: #475569;
  margin-top: 1px;
}
.op-summary {
  font-size: 5.5pt;
  color: #1e293b;
  margin-top: 1.5px;
  line-height: 1.28;
}

.code-tbl {
  width: 100%;
  border-collapse: collapse;
  table-layout: fixed;
  font-size: 5.5pt;
  border: 0.4pt solid #94a3b8;
}
.code-tbl tr {
  break-inside: avoid;
  page-break-inside: avoid;
}
.code-tbl td {
  border-top: 0.3pt solid #e2e8f0;
  padding: 1.2px 2.8px;
  vertical-align: top;
  line-height: 1.24;
}
.code-tbl td.col-ln {
  width: 6%;
  text-align: right;
  color: #94a3b8;
  font-family: ui-monospace, "SF Mono", Menlo, monospace;
  font-size: 5.0pt;
  padding-right: 3px;
  background: #f8fafc;
  border-right: 0.3pt solid #e2e8f0;
  user-select: none;
}
.code-tbl td.col-code {
  width: 51%;
  font-family: ui-monospace, "SF Mono", Menlo, monospace;
  font-size: 5.15pt;
  white-space: pre-wrap;
  word-break: break-all;
  border-right: 0.3pt solid #e2e8f0;
}
.code-tbl td.col-code code {
  font-family: inherit;
  font-size: inherit;
}
.code-tbl td.col-note {
  width: 43%;
  font-size: 5.3pt;
  color: #334155;
  word-break: break-word;
}

tr.row-wait td { background: #fef2f2 !important; }
tr.row-warn td { background: #fef9c3 !important; }
tr.row-wait.row-warn td { background: #ffedd5 !important; }

.tok-g { color: #1d4ed8; font-weight: 700; }
.tok-m { color: #7e22ce; font-weight: 700; }
.tok-wait { color: #b91c1c; font-weight: 700; }
.tok-t { color: #c2410c; font-weight: 700; }
.tok-skip { color: #d97706; font-weight: 700; }
.tok-var { color: #be123c; font-weight: 700; }
.tok-cmt { color: #64748b; font-style: italic; }
.tok-tooltag { color: #475569; font-style: italic; font-size: 4.5pt; }
.eof-sym, .eof-note { color: #94a3b8; }

.pill-warn { background: #fef9c3; padding: 0 2px; border-radius: 2px; }
.pill-wait { background: #fef2f2; padding: 0 2px; border-radius: 2px; color: #b91c1c; font-weight: 700; }
.geo-strip {
  border: 0.4pt solid #99f6e4;
  background: #f0fdfa;
  border-radius: 3px;
  padding: 3px 6px;
  font-size: 5.65pt;
  color: #134e4a;
  margin-bottom: 5px;
  line-height: 1.32;
}
.mono { font-family: ui-monospace, "SF Mono", Menlo, monospace; }
.avoid-break { break-inside: avoid; page-break-inside: avoid; }
"""


def build_html(
    lines_a: list[str],
    notes_a: list[tuple[str, bool]],
    sec_a: list[tuple[str, str, str, str, int, int]],
    lines_b: list[str],
    notes_b: list[tuple[str, bool]],
    sec_b: list[tuple[str, str, str, str, int, int]],
) -> str:
    n_a = len(lines_a)
    n_b = len(lines_b)
    body_a = render_section_html(sec_a, lines_a, notes_a)
    body_b = render_section_html(sec_b, lines_b, notes_b)

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>GT26 · O8888（活塞帽）实机测试版程序中文详注版</title>
<style>{CSS}</style>
</head>
<body>

<!-- ==================== OVERVIEW PAGE 1 ==================== -->
<div class="hero">
  <div class="hero-sub">TORNOS SWISS GT 26 III · FANUC G代码系统 C · 双通道 +A / +B</div>
  <h1 class="hero-title">实机测试版程序 · 中文逐行详注版（O8888）</h1>
  <div class="hero-meta">手机竖屏排版（A5 竖版）｜100% 原始代码逐行保留（+A {n_a} 行 + +B {n_b} 行 = {n_a + n_b} 行）｜活塞帽 &lt;huo-sai-mao&gt;</div>
</div>

<div class="sec-h2">一、工件与装夹核心参数</div>
<table class="kv-tbl">
  <tr>
    <td class="k">零件代号</td><td class="v">&lt;huo-sai-mao&gt;（活塞帽）</td>
    <td class="k">适用机型</td><td class="v">Tornos Swiss GT 26 III（配 B II 轴）</td>
  </tr>
  <tr>
    <td class="k">棒料直径</td><td class="v">Ø7.0 mm（G800 A7.0）</td>
    <td class="k">成品总长</td><td class="v">10.0 mm（G800 B10.0）</td>
  </tr>
  <tr>
    <td class="k">导套模式</td><td class="v">动力导套 G803 A2</td>
    <td class="k">送料模式</td><td class="v">G912 B0 C1（主轴静止送料防擦伤）</td>
  </tr>
  <tr>
    <td class="k">拾取与余量</td><td class="v">拾取 C5.0｜正余 E0.1｜背余 F0.5</td>
    <td class="k">切断刀具</td><td class="v">T110（宽 2.0 mm / 刀角 20°）</td>
  </tr>
  <tr>
    <td class="k">排料方式</td><td class="v">M84/M85 机械顶杆 + / M902 M2 吹油</td>
    <td class="k">控制参考</td><td class="v">G28 B90｜G12.1 极坐标选件</td>
  </tr>
  <tr>
    <td class="k">通道 1</td><td class="v">O8888 (+A) · {n_a} 行（A0–A10）</td>
    <td class="k">通道 2</td><td class="v">O8888 (+B) · {n_b} 行（B0–B4）</td>
  </tr>
</table>
<div class="geo-strip">
  <strong>零件几何画像（由刀轨反推）：</strong>前端 Ø3.25×6.0 盲孔（118° 钻尖高 0.975 mm，直孔深 5.025 mm）｜外螺纹 M5.5×0.5（削平牙顶 Ø5.35，理论小径 Ø4.85）｜中段 Ø4.6 缩颈空刀区（<strong>最薄壁仅 0.675 mm</strong>）｜后端 Ø6.99/Ø7.0 夹持外圆｜背端 1.0×1.2 通心一字槽（含四口 45.00° 极坐标倒角）。
</div>

<div class="sec-h2">二、完整刀表、T-MI 刀座基准与冷却阀路速查</div>
<table class="std-tbl">
  <thead>
    <tr>
      <th style="width:7%">通道</th>
      <th style="width:11%">刀号</th>
      <th style="width:27%">刀具规格 / 刀座基准</th>
      <th style="width:37%">主要用途（未调用位注明预留）</th>
      <th style="width:18%">冷却 / 驱动</th>
    </tr>
  </thead>
  <tbody>
    <tr><td>+A</td><td class="mono"><strong>T110</strong></td><td>切断刀 2.0 mm（20°）</td><td>首件齐头 / 终件过心切断至 X-1</td><td>/ M47 / M610–611</td></tr>
    <tr><td>+A</td><td class="mono"><strong>T111</strong></td><td>55° 右偏精车刀 R0.2</td><td>四役：预倒角/粗Ø6/精Ø5.5&amp;Ø4.6/反倒角+清尾</td><td>/ M47 / M610–611</td></tr>
    <tr><td>+A</td><td class="mono"><strong>T241</strong></td><td>正面中心点钻</td><td>定心窝兼轻微倒口 Z-1.25（G94 F30.）</td><td>共用 / M8</td></tr>
    <tr><td>+A</td><td class="mono"><strong>T242</strong></td><td>Φ3.25 钻头</td><td>啄钻盲孔至 Z-6.（Q1.5 / F105.）</td><td>/ M901 M2</td></tr>
    <tr><td>+A</td><td class="mono"><strong>T211</strong></td><td>1.0 mm 外槽刀</td><td>双层 10 刀排槽 + 阶梯预挖斜肩（步距 0.6）</td><td>/ M901 M1</td></tr>
    <tr><td>+A</td><td class="mono"><strong>T114</strong></td><td>60° 外螺纹刀</td><td>G21 11 刀车 M5.5×0.5 + X4.95 浅春刀清槽</td><td>/ M47 / M610–611</td></tr>
    <tr><td>+B</td><td class="mono"><strong>T570</strong></td><td>Φ1.0 立铣刀｜<strong>A398537</strong></td><td>S51 旋转座：16 层铣一字槽 + G12.1 四口 45° 倒角</td><td>S51 P51</td></tr>
    <tr><td>+B</td><td class="mono"><strong>T550</strong></td><td>背精车刀｜<strong>A398558</strong></td><td>Ø22 固定座：WX-0.18/WZ-0.09；精平Z0/剃刺</td><td>主轴 S4 正转</td></tr>
    <tr><td>+B</td><td class="mono"><strong>T500/400</strong></td><td>排料 / 拾取虚拟位</td><td>M84/M85 机械顶杆排料 + G924 同步拾取断刀检测</td><td>/ M902 M2</td></tr>
    <tr><td>+B</td><td class="mono">T510–540</td><td>预留｜A390226 (ESX16)</td><td># TOOL 目录已声明（PF51–54），本程序未调用</td><td>—</td></tr>
    <tr><td>+B</td><td class="mono">T560/580</td><td>预留｜A398558 / A398537</td><td># TOOL 目录已声明（PF56 / PF58），未调用</td><td>—</td></tr>
    <tr><td>+B</td><td class="mono">T610/611</td><td>预留｜A386792 (PF61)</td><td>⚠ 深钻双座，实机严禁与 T510/520/550/580 同装</td><td>—</td></tr>
  </tbody>
</table>

<!-- ==================== OVERVIEW PAGE 2 ==================== -->
<div class="page-break"></div>

<div class="sec-h2" style="margin-top:0">三、双通道 M9xxx 同步等待时序对照</div>
<table class="std-tbl">
  <thead>
    <tr>
      <th style="width:20%">等待码序列</th>
      <th style="width:40%">+A 通道 1（主刀台侧）</th>
      <th style="width:40%">+B 通道 2（背刀台侧）</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td class="mono"><strong>M9000–M9005</strong></td>
      <td>初始化 → G28 U0/<strong>B90</strong>/V0 → G910 B1 → 料尾 → G912 B0 C1 静止送料</td>
      <td>G900/M702 → G28 W0/U0V0 → G919 → N1 → G55 准备背加工</td>
    </tr>
    <tr>
      <td class="mono"><strong>M9005→M9200</strong></td>
      <td><strong>全并行无中间等待！</strong>A1–A9：倒角→点钻→Ø3.25盲孔→排槽→车坯→两遍车牙→清尾</td>
      <td><strong>全并行隐藏时间！</strong>B1–B3：16层铣一字槽→G12.1四口倒角→精平剃毛刺→M84顶出待命</td>
    </tr>
    <tr>
      <td class="mono"><strong>M9200–M9202</strong></td>
      <td>T110 切断准备（S2000）→ G911 定位 → X10.0 等副轴夹稳</td>
      <td>M85 缩顶杆 → G915 拾取零点 → M418 相位同步 → M702 双监控 → G924 A2000</td>
    </tr>
    <tr>
      <td class="mono"><strong>M9203–M9206</strong></td>
      <td>X0 F0.01 → X-1 F0.03 过心 → M611/M9 停轴 → M99 P1 循环</td>
      <td>G1 G94 W2 断刀检测 → 关 M702 → G28 W0 → M99 P1 循环</td>
    </tr>
  </tbody>
</table>

<div class="sec-h2">四、现场 5 大实战工艺亮点</div>
<div class="card-list">
  <ol>
    <li><strong>薄壁空心缩颈“分段留根 + 1.0 mm 排槽阶梯预成形”（A4→A6）：</strong>前端钻 Ø3.25 盲孔后，Ø4.6 缩颈单边壁厚仅 <strong>0.675 mm</strong>。先只粗车前半段 Ø6.0，保留后半段 Ø7.0 母材粗根；再用 1.0 mm 槽刀按 0.6 mm 步距（搭接 0.4 mm 防飞环）双层 10 刀直扎，第 2 层微锥递减并在 Z-4.7~-5.9 按 5.44→5.13→4.82 阶梯挖斜肩，消除 55° 刀扎深槽振刀。</li>
    <li><strong>外螺纹“11 刀恒步距车牙 → 反向挑倒角+削牙顶 → 浅半扣春刀”三明治去毛刺 + 尾端最后落刀（A7→A9）：</strong>T114 按 0.05 mm 递减车至 X4.9；T111 从 Z-0.62 <strong>反向外挑前倒角</strong>、顺修削牙顶至 X5.35 剃翻边，并至此才首次车削后半段 Ø6.99 夹持外圆；最后 T114 以 <strong>X4.95（浅 0.025 mm）</strong> 轻春刀清槽不伤牙底。</li>
    <li><strong>背轴 Ø1.0 微铣刀“借余量 16 层开槽 + G12.1 极坐标四口 45° 精确倒角”（B1）：</strong>利用背端 0.5 mm 切断余量缓冲切入，从 Z+0.3 至 Z-1.2 每层 0.1 mm 往复 16 层铣通心槽；随即同刀开 G12.1 在棒外安全空域（r=4.34＞4.0）下刀，四象限按 |Δx|=|Δy|=0.785 mm 走精确 45.00° 倒掉相贯锐边。</li>
    <li><strong>背轴“先铣槽倒角、后由中心向外精车一刀剃毛刺”（B1→B2）：</strong>刻意把 T570 放在 T550 之前，铣槽翻边毛刺被 T550 从 X0. 贴面（F0.01 锁总长 10.0 mm）向外平端面、C0.35 倒角与顺车 Ø7.0 至 Z-4.5 一次性剃净。</li>
    <li><strong>主背零等待全并行 + 顶杆保持防回吸与 N808 调机书签（B3–B4）：</strong>背加工全程隐藏；M84 顶出后保持顶杆伸出停在 M9200，等接料前才 M85 缩回并吹油防切屑回落；设 <code>N808</code> 书签供空副轴调机一键跳过排料。</li>
  </ol>
</div>

<div class="sec-h2">五、本程序必学的 6 个 Tornos GT26 核心要点</div>
<table class="std-tbl">
  <tbody>
    <tr><td style="width:17%"><strong>1. G系统C防火墙</strong></td><td><code>G90/G91</code> 为绝对/增量，<code>G94/G95</code> 为每分/每转进给，<code>G21</code> 为单刀螺纹循环，两通道均以 <code>-Z</code> 向工件内进给（编程 §8.3.1，纸面 8-261，prog:262）。</td></tr>
    <tr><td><strong>2. B II 轴回零</strong></td><td>带 B II 轴选配时回零顺序为 <strong>Z4 → X1/Z1/X4/Y4/(B1) → Y1</strong>；B II 行程 -45°~+90°，<code>G28 B90</code> 停于 +90° 防撞位（操作 §2.15，op:43；技术 §3.1，tech:127）。</td></tr>
    <tr><td><strong>3. # TOOL 与互斥</strong></td><td>解析 T-MI 导出的 <code>G/P/A/I/WX/WZ/TTD</code>；<strong>技术 §2.4.15（tech:55）明示 PF61 (A386792) 深钻 T610/T611 严禁与 T510/T520/T550/T580 同装。</strong></td></tr>
    <tr><td><strong>4. G12.1 换算</strong></td><td>GT26 极坐标插补用 <strong>X 直径 + C 半径毫米</strong>（x=X/2, y=C），规范闭环：<code>M415→G17→G94→G12.1…G13.1→M416</code>（编程 §8.3.1，prog:262）。</td></tr>
    <tr><td><strong>5. 高压阀 vs 等待</strong></td><td><code>M47/M610–611</code> 为 120–340 bar 高压阀 YV70，<code>M901/M902</code> 为可选插口输出；<strong>等待码仅为 M9000–M9xxx，严禁将 M600–M617 误作等待码</strong>（prog:267–268）。</td></tr>
    <tr><td><strong>6. 双监控拾取链</strong></td><td>拾取前必配 <code>M702 M4 M1</code>（扭矩）+ <code>M702 M5 M1</code>（滞后）+ <code>G924</code>；切断后用 <code>G1 G94 W2 F2000</code> 查断刀并及时 M0 取消（prog:59, 65, 267）。</td></tr>
  </tbody>
</table>

<div class="warn-box">
  <div class="warn-box-title">⚠ 静态审计检出的 4 处调机留意项（audit_gt26_program.py 实跑核验）</div>
  <ol>
    <li><strong>G83.6 漏写 G80（+A L105）：</strong>T242 啄钻后未显式写 <code>G80</code> 即执行 <code>G0 Z2.0</code>（审计报 <code>[ERROR][G4]</code>）。实机靠 G0 隐式取消，规范建议在 G83.6 下一行补 <code>G80 ;</code>。</li>
    <li><strong>+B T550 未显式恢复 G18（+B L118 / 结尾）：</strong>T570 铣槽切为 <code>G17</code> 后，精车 T550 及通道结尾未恢复 <code>G18</code>（审计报 <code>[WARNING][G4]</code>）；若需添加 G2/G3 圆弧或中途跳段务必补写 <code>G18</code>。</li>
    <li><strong>+B 无显式 M8 单独试跑防干切：</strong>+B 全程无 <code>M8</code>（审计报 <code>[WARNING][G5]</code>），依赖 +A 初始化的 <code>/ M8</code> 共用供油；单独试跑 +B 必须先确认已出油！</li>
    <li><strong>细节规范提示：</strong><code>+A G802 D0</code>（S4 夹紧后 0 延时）、<code>+B</code> 第 3 象限 <code>F4000</code> 漏小数点、首象限退刀 <code>F500.</code>（余三象限 <code>F800.</code>）、以及 <code>+A</code> 排槽重复 <code>G0 X8.</code>。</li>
  </ol>
</div>

<div class="legend-box">
  <strong>语法配色与阅读图例：</strong>
  <span class="tok-g">G代码（运动/循环/模态）</span> ·
  <span class="tok-m">M代码（主轴/冷却/辅助）</span> ·
  <span class="pill-wait">M9xxx</span>（双通道同步等待码） ·
  <span class="tok-t">T刀号</span> ·
  <span class="tok-skip">/</span>（跳段开关） ·
  <span class="tok-cmt">(英文原注释 / # TOOL)</span><br>
  注：<span class="pill-warn">淡黄底色</span> 为调机留意行，<span class="pill-wait">淡红底色</span> 为同步等待码行，代码 100% 逐字源自实机翻页视频。
</div>

<!-- ==================== PART 1: +A ==================== -->
<div class="page-break"></div>
<div class="part-banner">
  <div class="part-banner-title">第一部分：通道 1（+A · 主刀台侧）</div>
  <div class="part-banner-sub">原始文件：O8888_PATH1_huo-sai-mao+A.nc｜共 {n_a} 行（100% 原始代码逐行保留）｜工序 A0–A10</div>
</div>
{body_a}

<!-- ==================== PART 2: +B ==================== -->
<div class="page-break"></div>
<div class="part-banner">
  <div class="part-banner-title">第二部分：通道 2（+B · 背刀台侧）</div>
  <div class="part-banner-sub">原始文件：O8888_PATH2_huo-sai-mao+B.nc｜共 {n_b} 行（100% 原始代码逐行保留）｜工序 B0–B4</div>
</div>
{body_b}

</body>
</html>
"""


def build_markdown(
    lines_a: list[str],
    notes_a: list[tuple[str, bool]],
    sec_a: list[tuple[str, str, str, str, int, int]],
    lines_b: list[str],
    notes_b: list[tuple[str, bool]],
    sec_b: list[tuple[str, str, str, str, int, int]],
) -> str:
    out: list[str] = [
        "# Tornos Swiss GT 26 III · 实机测试版程序 `O8888 (<huo-sai-mao+A/+B>)` 中文逐行详注与工艺学习笔记",
        "",
        f"> **说明**：实机测试版程序，100% 原始代码逐行保留（`+A` {len(lines_a)} 行 + `+B` {len(lines_b)} 行 = {len(lines_a) + len(lines_b)} 行，含末尾换行）。",
        "",
        "## 一、工件与装夹核心参数",
        "",
        "| 参数 | 数值 / 指令 | 参数 | 数值 / 指令 |",
        "|---|---|---|---|",
        "| 零件代号 | `<huo-sai-mao>`（活塞帽） | 适用机型 | Tornos Swiss GT 26 III（配 B II 轴） |",
        "| 棒料直径 | Ø7.0 mm（`G800 A7.0`） | 成品总长 | 10.0 mm（`G800 B10.0`） |",
        "| 导套模式 | 动力导套 `G803 A2` | 送料模式 | `G912 B0 C1`（静止送料防擦伤） |",
        "| 拾取与余量 | `C5.0`｜正余 `E0.1`｜背余 `F0.5` | 切断刀具 | `T110`（宽 2.0 mm / 刀角 20°） |",
        "| 排料方式 | `M84/M85` 顶杆 + `/ M902 M2` 吹油 | B II 回零 | `G28 B90`（+90° 参考点） |",
        "",
        "## 二、完整刀表与 T-MI 刀座基准",
        "",
        "| 通道 | 刀号 | 刀具规格 / 刀座基准 | 主要用途 | 冷却 / 驱动 |",
        "|---|---|---|---|---|",
        "| +A | `T110` | 切断刀 2.0 mm（20°） | 首件齐头 / 终件过心切断至 `X-1` | `/ M47` `/ M610–611` |",
        "| +A | `T111` | 55° 右偏精车刀 R0.2 | 四役：预倒角 / 粗Ø6 / 精Ø5.5&Ø4.6 / 反倒角+清尾 | `/ M47` `/ M610–611` |",
        "| +A | `T241` | 正面中心点钻 | 定心窝兼轻微倒口 `Z-1.25` | 共用 `/ M8` |",
        "| +A | `T242` | Φ3.25 钻头 | 啄钻盲孔至 `Z-6.`（`Q1.5` / `F105.`） | `/ M901 M2` |",
        "| +A | `T211` | 1.0 mm 外槽刀 | 双层 10 刀排槽 + 阶梯预挖斜肩（步距 0.6） | `/ M901 M1` |",
        "| +A | `T114` | 60° 外螺纹刀 | `G21` 11 刀车 M5.5×0.5 + `X4.95` 春刀清槽 | `/ M47` `/ M610–611` |",
        "| +B | `T570` | Φ1.0 立铣刀 / `A398537` | S51 旋转座：16 层铣一字槽 + `G12.1` 四口 45° 倒角 | S51 P51 |",
        "| +B | `T550` | 背精车刀 / `A398558` | Ø22 固定座：`WX-0.18/WZ-0.09`；精平Z0/剃刺 | 副轴 S4 正转 |",
        "| +B | `T500/400` | 排料 / 拾取虚拟位 | `M84/M85` 顶杆排料 + `G924` 同步拾取断刀检测 | `/ M902 M2` |",
        "| +B | `T510–540` | 预留 / `A390226` (ESX16) | `# TOOL` 目录已声明，本程序未调用 | — |",
        "| +B | `T560/580` | 预留 / `A398558` / `A398537` | `# TOOL` 目录已声明，本程序未调用 | — |",
        "| +B | `T610/611` | 预留 / `A386792` (PF61) | ⚠ 深钻双座，严禁与 `T510/520/550/580` 同装 | — |",
        "",
        "## 三、现场 5 大实战工艺亮点",
        "",
        "1. **薄壁空心缩颈“分段留根 + 1.0 mm 排槽阶梯预成形”（A4→A6）**：Ø3.25 盲孔与 Ø4.6 缩颈间最薄壁仅 **0.675 mm**；先留后半段 Ø7.0 粗根，再用 1.0 mm 槽刀按 0.6 mm 步距双层 10 刀直扎并阶梯预挖斜肩，避免 55° 刀扎深槽振刀。",
        "2. **外螺纹“11 刀恒步距车牙 → 反向挑倒角+削牙顶 → 浅半扣春刀”三明治去毛刺 + 尾端最后落刀（A7→A9）**：`T114` 递减 0.05 mm 车至 `X4.9`，`T111` 反向外挑倒角、削平牙顶至 `X5.35` 并首次精车 `Ø6.99` 尾段，最后 `T114` `X4.95`（浅 0.025 mm）轻春刀清槽。",
        "3. **背轴 Ø1.0 微铣刀“借余量 16 层开槽 + `G12.1` 极坐标四口 45° 精确倒角”（B1）**：利用 `0.5 mm` 背余缓冲切入，`Z+0.3→Z-1.2` 每层 0.1 mm；棒外安全空域（r=4.34＞4.0）下刀，四象限 `|Δx|=|Δy|=0.785 mm` 精确倒 45°。",
        "4. **背轴“先铣槽倒角、后由中心向外精车一刀剃毛刺”（B1→B2）**：`T550` 从 `X0.` 贴面（`F0.01` 锁总长 10.0）向外平端面、倒角 `C0.35` 并顺车 `Ø7.0` 至 `Z-4.5`，一次性剃净铣槽翻边。",
        "5. **主背零等待全并行 + 顶杆保持防回吸与 `N808` 调机书签（B3–B4）**：`M9005→M9200` 间无等待码全并行；`M84` 保持伸出至 `M9200` 后再 `M85` 缩回防回吸；`N808` 供空副轴跳段直奔接料。",
        "",
        "## 四、本程序必学的 6 个 Tornos GT26 核心要点",
        "",
        "1. **G 代码系统 C 防火墙**：`G90/G91` 绝对/增量、`G94/G95` 进给、`G21` 螺纹循环，双通道同为 `-Z` 进给（`编程 §8.3.1，纸面 8-261，prog:262`）。",
        "2. **B II 轴按序回零 `G28 B90`**：顺序 `Z4 → X1/Z1/X4/Y4/(B1) → Y1`，B II 轴行程 `-45°~+90°`（`操作 §2.15，op:43`；`技术 §3.1，tech:127`）。",
        "3. **`# TOOL` 目录与 PF61 互斥红线**：`T610/T611 (A386792)` 严禁与 `T510/T520/T550/T580` 同装（`技术 §2.4.15，tech:55`）。",
        "4. **`G12.1/G13.1` 极坐标换算**：`x = X/2, y = C`，规范启停 `M415→G17→G94→G12.1…G13.1→M416`（`编程 §8.3.1，prog:262`）。",
        "5. **高压阀 vs 等待码边界**：`M47/M610–611` 为 YV70 高压阀，`M901/M902` 为可选插口；等待码仅为 `M9000–M9xxx`（`编程 §8.3.2，prog:267–268`）。",
        "6. **双监控安全拾取链**：`M702 M4/M5 M1` + `G924 A2000` + `G1 G94 W2 F2000` 断刀检测 + `M0` 取消（`编程 §5.15/5.19/8.3.2，prog:59, 65, 267`）。",
        "",
        "## 五、静态审计检出的 4 处调机留意项",
        "",
        "- **G83.6 漏写 G80（+A L105）**：`audit_gt26_program.py` 报 `[ERROR][G4]`，建议在 `G83.6` 后补 `G80 ;`。",
        "- **+B T550 未显式恢复 G18（+B L118 / 结尾）**：审计报 `[WARNING][G4]`，建议切回车削时显式补写 `G18`。",
        "- **+B 无显式 M8**：审计报 `[WARNING][G5]`，单独试跑 +B 必须先确认共用冷却油已开。",
        "- **细节规范**：`+A G802 D0`（S4 夹紧 0 延时）、`+B F4000` 漏小数点、首象限退刀 `F500.`（余三象限 `F800.`）、`+A` 排槽重复 `G0 X8.`。",
        "",
        "---",
        "",
        f"## 六、通道 1（+A · 主刀台侧，共 {len(lines_a)} 行）",
        "",
    ]

    for sid, tag, title, summary, l_start, l_end in sec_a:
        out.append(f"### {sid} · {title}（`{tag}`，L{l_start}–L{l_end}）")
        out.append(f"> {summary}")
        out.append("")
        out.append("| 行 | 原始代码 | 中文详注 |")
        out.append("|---:|---|---|")
        for lno in range(l_start, l_end + 1):
            code = lines_a[lno - 1] if lines_a[lno - 1] != "" else "↵"
            note, warn = notes_a[lno - 1]
            prefix = "⚠ " if warn else ""
            out.append(f"| {lno} | `{code}` | {prefix}{note} |")
        out.append("")

    out.extend([
        "---",
        "",
        f"## 七、通道 2（+B · 背刀台侧，共 {len(lines_b)} 行）",
        "",
    ])

    for sid, tag, title, summary, l_start, l_end in sec_b:
        out.append(f"### {sid} · {title}（`{tag}`，L{l_start}–L{l_end}）")
        out.append(f"> {summary}")
        out.append("")
        out.append("| 行 | 原始代码 | 中文详注 |")
        out.append("|---:|---|---|")
        for lno in range(l_start, l_end + 1):
            code = lines_b[lno - 1] if lines_b[lno - 1] != "" else "↵"
            note, warn = notes_b[lno - 1]
            prefix = "⚠ " if warn else ""
            out.append(f"| {lno} | `{code}` | {prefix}{note} |")
        out.append("")

    return "\n".join(out)


def main() -> None:
    lines_a = load_lines(PATH_A)
    lines_b = load_lines(PATH_B)
    assert len(lines_a) == 345, f"Expected 345 lines in +A, got {len(lines_a)}"
    assert len(lines_b) == 182, f"Expected 182 lines in +B, got {len(lines_b)}"

    sec_a = recompute_sections_a(lines_a)
    sec_b = recompute_sections_b(lines_b)
    notes_a = build_notes_a(lines_a)
    notes_b = build_notes_b(lines_b)

    # Sanity check: section spans cover 1..N contiguously
    assert sec_a[0][4] == 1 and sec_a[-1][5] == len(lines_a)
    for i in range(len(sec_a) - 1):
        assert sec_a[i][5] + 1 == sec_a[i + 1][4], f"+A gap at {sec_a[i][0]}"
    assert sec_b[0][4] == 1 and sec_b[-1][5] == len(lines_b)
    for i in range(len(sec_b) - 1):
        assert sec_b[i][5] + 1 == sec_b[i + 1][4], f"+B gap at {sec_b[i][0]}"

    OUT_HTML.write_text(build_html(lines_a, notes_a, sec_a, lines_b, notes_b, sec_b), encoding="utf-8")
    OUT_MD.write_text(build_markdown(lines_a, notes_a, sec_a, lines_b, notes_b, sec_b), encoding="utf-8")
    print(f"Wrote HTML: {OUT_HTML} ({OUT_HTML.stat().st_size} bytes)")
    print(f"Wrote MD:   {OUT_MD} ({OUT_MD.stat().st_size} bytes)")
    print("+A sections:", [(s[0], s[4], s[5]) for s in sec_a])
    print("+B sections:", [(s[0], s[4], s[5]) for s in sec_b])

    # Check if any notes fell through to generic fallback
    fb_a = [(i + 1, lines_a[i], n[0]) for i, n in enumerate(notes_a) if n[0].startswith("原代码段：")]
    fb_b = [(i + 1, lines_b[i], n[0]) for i, n in enumerate(notes_b) if n[0].startswith("原代码段：")]
    print(f"Fallbacks +A: {len(fb_a)} {fb_a[:10]}")
    print(f"Fallbacks +B: {len(fb_b)} {fb_b[:10]}")


if __name__ == "__main__":
    main()
