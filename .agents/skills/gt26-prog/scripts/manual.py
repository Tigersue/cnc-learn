#!/usr/bin/env python3
"""Read and render bundled Tornos GT26 manual pages using doc:original_pdf_page."""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_source():
    meta = json.loads((ROOT / "references/source.json").read_text(encoding="utf-8"))
    lines = (ROOT / "references/manual-text.md").read_text(encoding="utf-8").splitlines()
    return meta, lines


def page_text(page, lines):
    return "\n".join(lines[page["start_line"] - 1 : page["end_line"]])


def resolve_ref(ref, pages_by_key, default_doc=None):
    ref_str = str(ref).strip()
    if ":" in ref_str:
        doc, pg_s = ref_str.split(":", 1)
        doc = doc.strip().lower()
        try:
            pg = int(pg_s.strip())
        except ValueError:
            raise ValueError(f"无效页码引用: {ref_str}（应如 op:11 或 prog:233）")
        if (doc, pg) not in pages_by_key:
            raise ValueError(f"本技能不包含 {doc}:{pg}；请查看 references/index.md。")
        return pages_by_key[(doc, pg)]

    try:
        pg = int(ref_str)
    except ValueError:
        raise ValueError(f"无效页码引用: {ref_str}（应如 op:11 或整数页号）")

    if default_doc:
        d = default_doc.strip().lower()
        if (d, pg) not in pages_by_key:
            raise ValueError(f"本技能不包含 {d}:{pg}；请查看 references/index.md。")
        return pages_by_key[(d, pg)]

    matches = [p for (d, pnum), p in pages_by_key.items() if pnum == pg]
    if not matches:
        raise ValueError(f"本技能没有原PDF第 {pg} 页；请查看 references/index.md。")
    if len(matches) > 1:
        opts = ", ".join(f"{m['doc']}:{m['original_pdf_page']}" for m in matches)
        raise ValueError(f"页号 {pg} 在多册手册中均存在，请指定手册前缀：{opts}")
    return matches[0]


def render_with_swift(pdf_path, excerpt_page, out_path, dpi, clip):
    swift_bin = shutil.which("swift")
    if not swift_bin:
        return False, "swift not found"
    x0, y0, x1, y1 = clip if clip else (0.0, 0.0, 1.0, 1.0)
    swift_code = r"""import Foundation
import PDFKit
import AppKit
import CoreGraphics

let args = CommandLine.arguments
let pdfPath = args[1]
let pageNum = Int(args[2])!
let outPath = args[3]
let dpi = Double(args[4])!
let x0 = Double(args[5])!
let y0 = Double(args[6])!
let x1 = Double(args[7])!
let y1 = Double(args[8])!

guard let doc = PDFDocument(url: URL(fileURLWithPath: pdfPath)),
      let page = doc.page(at: pageNum - 1) else {
    fputs("Failed to load PDF page\n", stderr)
    exit(2)
}

let box = page.bounds(for: .cropBox)
let scale = dpi / 72.0
let fullW = box.width * scale
let fullH = box.height * scale
let cropX = x0 * fullW
let cropW = max(1.0, (x1 - x0) * fullW)
let cropH = max(1.0, (y1 - y0) * fullH)
// CoreGraphics origin is bottom-left; clip y0..y1 is top-left normalized
let cropY = (1.0 - y1) * fullH

let pixelW = max(1, Int(round(cropW)))
let pixelH = max(1, Int(round(cropH)))
let cs = CGColorSpaceCreateDeviceRGB()
guard let ctx = CGContext(
    data: nil,
    width: pixelW,
    height: pixelH,
    bitsPerComponent: 8,
    bytesPerRow: 0,
    space: cs,
    bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue
) else {
    fputs("Failed to create CGContext\n", stderr)
    exit(3)
}

ctx.setFillColor(CGColor(red: 1, green: 1, blue: 1, alpha: 1))
ctx.fill(CGRect(x: 0, y: 0, width: pixelW, height: pixelH))
ctx.translateBy(x: -cropX, y: -cropY)
ctx.scaleBy(x: scale, y: scale)
ctx.translateBy(x: -box.origin.x, y: -box.origin.y)
page.draw(with: .cropBox, to: ctx)

guard let cgImg = ctx.makeImage() else {
    fputs("Failed to make CGImage\n", stderr)
    exit(4)
}
let rep = NSBitmapImageRep(cgImage: cgImg)
guard let pngData = rep.representation(using: .png, properties: [:]) else {
    fputs("Failed to encode PNG\n", stderr)
    exit(5)
}
try pngData.write(to: URL(fileURLWithPath: outPath))
"""
    cmd = [
        swift_bin,
        "-",
        str(pdf_path),
        str(excerpt_page),
        str(out_path),
        str(dpi),
        str(x0),
        str(y0),
        str(x1),
        str(y1),
    ]
    proc = subprocess.run(cmd, input=swift_code, text=True, capture_output=True)
    if proc.returncode != 0:
        return False, proc.stderr.strip() or f"swift exit {proc.returncode}"
    return True, "swift PDFKit"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    search = sub.add_parser("search", help="Literal search; add --regex for a regular expression")
    search.add_argument("pattern")
    search.add_argument("--regex", action="store_true")
    search.add_argument("--doc", choices=["op", "tech", "prog"], default=None)
    search.add_argument("--limit", type=int, default=12)

    show = sub.add_parser("show", help="Show pages by doc:page (e.g. op:11) or page number")
    show.add_argument("refs", nargs="+")
    show.add_argument("--doc", choices=["op", "tech", "prog"], default=None)

    render = sub.add_parser("render", help="Render an original PDF page from the local excerpt")
    render.add_argument("ref", help="doc:page (e.g. op:11, tech:72, prog:233) or page number")
    render.add_argument("--doc", choices=["op", "tech", "prog"], default=None)
    render.add_argument("--out", required=True, type=Path)
    render.add_argument("--dpi", type=int, default=180)
    render.add_argument(
        "--clip",
        nargs=4,
        type=float,
        metavar=("X0", "Y0", "X1", "Y1"),
        help="Optional normalized crop (top-left origin), coordinates from 0 to 1",
    )

    sub.add_parser("info", help="Print provenance and included page numbers")
    args = parser.parse_args()

    meta, lines = load_source()
    pages_list = meta["pages"]
    pages_by_key = {(p["doc"], p["original_pdf_page"]): p for p in pages_list}

    if args.command == "info":
        print(json.dumps({k: v for k, v in meta.items() if k != "pages"}, ensure_ascii=False, indent=2))
        by_doc = {}
        for p in pages_list:
            by_doc.setdefault(p["doc"], []).append(str(p["original_pdf_page"]))
        for d, nums in by_doc.items():
            print(f"Included [{d}] original PDF pages ({len(nums)}): {', '.join(nums)}")
        return

    if args.command == "search":
        if args.limit < 1:
            parser.error("--limit must be positive")
        try:
            pattern = re.compile(args.pattern if args.regex else re.escape(args.pattern), re.I)
        except re.error as e:
            parser.error(str(e))
        hits = 0
        for page in pages_list:
            if args.doc and page["doc"] != args.doc:
                continue
            content = page_text(page, lines)
            found = pattern.search(content)
            if not found:
                continue
            print(
                f"{page['doc']}:{page['original_pdf_page']} | {page['doc_title']} | "
                f"纸面 {page['printed_page'] or '无/未辨认'} | 节选页 {page['excerpt_page']} | {page['text_status']}"
            )
            print(content[max(0, found.start() - 100) : found.end() + 230].strip())
            print()
            hits += 1
            if hits >= args.limit:
                break
        if not hits:
            print("未找到文字匹配。图形/尺寸标注或截图文字可能未进文字层；请查 references/index.md 并 render 原页。")
        return

    if args.command == "show":
        resolved = []
        for r in args.refs:
            try:
                resolved.append(resolve_ref(r, pages_by_key, args.doc))
            except ValueError as e:
                parser.error(str(e))
        for page in resolved:
            print(page_text(page, lines))
            print()
        return

    # render
    try:
        target = resolve_ref(args.ref, pages_by_key, args.doc)
    except ValueError as e:
        parser.error(str(e))
    if not 36 <= args.dpi <= 600:
        parser.error("--dpi must be between 36 and 600")
    if args.out.suffix.lower() != ".png":
        parser.error("--out must be a PNG path")
    if args.clip:
        x0, y0, x1, y1 = args.clip
        if not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1):
            parser.error("--clip requires 0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    pdf = ROOT / meta["excerpt_path"]
    number = target["excerpt_page"]
    rendered_by = None

    try:
        import fitz  # type: ignore

        with fitz.open(pdf) as doc:
            page = doc[number - 1]
            crop = None
            if args.clip:
                x0, y0, x1, y1 = args.clip
                r = page.rect
                crop = fitz.Rect(
                    r.x0 + x0 * r.width,
                    r.y0 + y0 * r.height,
                    r.x0 + x1 * r.width,
                    r.y0 + y1 * r.height,
                )
            page.get_pixmap(dpi=args.dpi, clip=crop, alpha=False).save(args.out)
        rendered_by = "fitz"
    except ImportError:
        pass

    if rendered_by is None:
        try:
            import pypdfium2 as pdfium  # type: ignore

            doc = pdfium.PdfDocument(str(pdf))
            im = doc[number - 1].render(scale=args.dpi / 72.0).to_pil()
            if args.clip:
                x0, y0, x1, y1 = args.clip
                w, h = im.size
                im = im.crop((int(w * x0), int(h * y0), int(w * x1), int(h * y1)))
            im.save(args.out)
            rendered_by = "pypdfium2"
        except ImportError:
            pass

    if rendered_by is None and not args.clip:
        renderer = shutil.which("pdftoppm")
        if renderer:
            prefix = args.out.with_suffix("")
            subprocess.run(
                [renderer, "-f", str(number), "-l", str(number), "-singlefile", "-r", str(args.dpi), "-png", str(pdf), str(prefix)],
                check=True,
            )
            rendered_by = "pdftoppm"

    if rendered_by is None:
        ok, info = render_with_swift(pdf, number, args.out, args.dpi, args.clip)
        if ok:
            rendered_by = info
        else:
            parser.error(f"无法渲染原图（无 fitz/pypdfium2/pdftoppm，且 swift PDFKit 失败: {info}）；禁止臆测图面内容。")

    print(
        f"[{target['doc']}:{target['original_pdf_page']} {target['doc_title']}] "
        f"原PDF第 {target['original_pdf_page']} 页（节选第 {number} 页，{rendered_by}）已渲染到 {args.out.resolve()}"
    )


if __name__ == "__main__":
    main()
