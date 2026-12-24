import argparse
import copy
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pypandoc
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.util import Emu

REPORT = Path(__file__).resolve().parent
ROOT = REPORT.parent
ANALYSIS = ROOT / "results" / "analysis"
FIGURES = REPORT / "figures"
MERMAID = re.compile(r"```mermaid\n(.*?)```", re.S)
SCENARIOS = {"s1_normal": "S1 Normal", "s2_yogun": "S2 Yoğun", "s3_bozulma": "S3 Bozulma"}
CHROME_PATHS = [
    Path("C:/Program Files/Google/Chrome/Application/chrome.exe"),
    Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"),
    Path("/usr/bin/google-chrome"),
    Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
]


def num(value, digits=1, sign=False):
    value = round(float(value), digits) + 0.0
    text = f"{value:+.{digits}f}" if sign and value else f"{value:.{digits}f}"
    return text.replace(".", ",").replace("-", "−")


def render_mermaid(source, target, build):
    if target.exists():
        return
    npx = shutil.which("npx")
    chrome = next((p for p in CHROME_PATHS if p.exists()), None)
    if not npx or not chrome:
        raise SystemExit(f"{target.name} yok. Diyagramı çizmek için Node.js (npx) ve Chrome gerekli")
    work = build / "mermaid"
    work.mkdir(parents=True, exist_ok=True)
    (work / "diagram.mmd").write_text(source, encoding="utf-8")
    (work / "puppeteer.json").write_text(f'{{"executablePath": "{chrome.as_posix()}"}}', encoding="utf-8")
    subprocess.run([npx, "-y", "@mermaid-js/mermaid-cli@11", "-i", "diagram.mmd", "-o", str(target),
                    "-p", "puppeteer.json", "-s", "2", "-b", "white"], cwd=work, check=True)


def section_text(path, build):
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    count = 0

    def replace(match):
        nonlocal count
        count += 1
        image = FIGURES / f"{path.stem}_diagram{count}.png"
        render_mermaid(match.group(1), image, build)
        return f"![]({image.relative_to(REPORT).as_posix()})\n"

    return MERMAID.sub(replace, text)


def build_report(build, title):
    sections = sorted(REPORT.glob("[0-9][0-9]_*.md"))
    if not sections:
        raise SystemExit("report/ altında bölüm dosyası yok")
    body = "\n\n".join(section_text(p, build) for p in sections)
    markdown = build / "rapor.md"
    markdown.write_text(f"---\ntitle: \"{title}\"\nlang: tr-TR\ntoc-title: İçindekiler\n---\n\n{body}\n", encoding="utf-8")
    docx = build / "rapor.docx"
    pypandoc.convert_file(str(markdown), "docx", format="markdown-implicit_figures", outputfile=str(docx),
                          extra_args=[f"--resource-path={REPORT}", "--toc", "--toc-depth=2"])
    keep_captions(docx)
    return [p.name for p in sections], docx


def keep_captions(path):
    document = Document(str(path))
    for paragraph in document.paragraphs:
        if paragraph._p.xpath(".//w:drawing"):
            paragraph.paragraph_format.keep_with_next = True
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for table in document.tables:
        header = table.rows[0]._tr.get_or_add_trPr()
        header.append(OxmlElement("w:tblHeader"))
        rows = [table.rows[0], *table.rows[-2:]]
        for row in rows:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    paragraph.paragraph_format.keep_with_next = True
    document.save(str(path))


def set_text(frame, text):
    paragraph = frame.paragraphs[0]
    for extra in frame.paragraphs[1:]:
        extra._p.getparent().remove(extra._p)
    runs = paragraph.runs
    if runs:
        runs[0].text = text
        for run in runs[1:]:
            run._r.getparent().remove(run._r)
    else:
        paragraph.text = text


def find_slide(prs, prefix):
    for index, slide in enumerate(prs.slides):
        title = slide.shapes.title
        if title is not None and title.text_frame.text.startswith(prefix):
            return index, slide
    return None, None


def fill_results(slide):
    summary = pd.read_csv(ANALYSIS / "metrics_summary.csv").set_index(["scenario", "control"])
    comparison = pd.read_csv(ANALYSIS / "comparison.csv").set_index(["scenario", "metric"])
    set_text(slide.shapes.title.text_frame, "Deney sonuçları")
    table = next(s for s in slide.shapes if s.has_table).table
    for row in range(1, len(table.rows)):
        name = table.cell(row, 0).text_frame.text.strip()
        scenario = next((k for k, v in SCENARIOS.items() if v == name), None)
        if scenario is None:
            continue
        for col, control in ((1, "fixed"), (2, "adaptive")):
            values = summary.loc[(scenario, control)]
            cell = f"{num(values['mean_time_loss_s_mean'])} ± {num(values['mean_time_loss_s_std'])}"
            set_text(table.cell(row, col).text_frame, cell)
        gain = comparison.loc[(scenario, "mean_time_loss_s"), "improvement_pct"]
        set_text(table.cell(row, 3).text_frame, f"%{num(gain, 1, sign=True)}")
    for shape in slide.shapes:
        if shape.has_text_frame and shape.text_frame.text.startswith("Seed 1–3"):
            set_text(shape.text_frame, "Seed 1–3 ortalaması ± standart sapma · artı değer adaptif kontrol lehine")
    if slide.has_notes_slide:
        best = comparison.xs("mean_waiting_s", level="metric")["improvement_pct"]
        slide.notes_slide.notes_text_frame.text = (
            "Zaman kaybı, sabit programa göre iyileşme yüzdesi. "
            f"S2'de bekleme %{num(best.get('s2_yogun', 0))} azaldı. "
            "S1'de eşik aşılmadığı için komut yok, iki yöntem birebir aynı. "
            "S3'te J2'nin C planı dengeli olduğu için fark çok küçük."
        )


def performance_numbers():
    latency = pd.read_csv(ANALYSIS / "latency_summary.csv").set_index("measure")
    stream = pd.read_csv(ANALYSIS / "stream_summary.csv")
    resources = pd.read_csv(ANALYSIS / "resources_summary.csv").set_index("service")
    e2e = latency.loc["e2e"]
    design = latency.loc["window", "mean_ms"] + latency.loc["spark_latency", "mean_ms"]
    expected = stream["windows_expected"].sum()
    return [
        (f"{num(e2e['mean_ms'] / 1000)} sn",
         f"Uçtan uca gecikme, p95 {num(e2e['p95_ms'] / 1000)} sn. "
         f"%{design / e2e['mean_ms'] * 100:.0f}'i pencere ve watermark beklemesi"),
        (f"%{num(stream['windows_written'].sum() / expected * 100, 0)}",
         f"Akış sürekliliği: {int(stream['missing_records'].sum())} eksik, "
         f"{int(stream['late_records'].sum())} geç kayıt, {num(stream['records_per_s'].mean())} kayıt/sn"),
        (f"{num(resources['mem_mean_mib'].sum() / 1024)} GB",
         f"Toplam bellek. En yüksek: Spark %{num(resources.loc['spark', 'cpu_mean'], 0)} CPU, "
         f"{num(resources.loc['spark', 'mem_mean_mib'] / 1024)} GB"),
    ], (f"{int(latency.loc['e2e', 'count'])} komut, {len(stream)} adaptif koşu · "
        f"Kafka → ClickHouse ortalama {num(latency.loc['kafka_to_clickhouse', 'mean_ms'] / 1000)} sn")


def add_performance_slide(prs, template, position):
    slide = prs.slides.add_slide(template.slide_layout)
    tree = slide.shapes._spTree
    for shape in list(slide.shapes):
        tree.remove(shape._element)
    for shape in template.shapes:
        if not shape.has_table:
            tree.append(copy.deepcopy(shape._element))
    stats, caption = performance_numbers()
    set_text(slide.shapes.title.text_frame, "Sistem performansı")
    boxes = [s for s in slide.shapes if s.has_text_frame and not s.is_placeholder and s.shape_type == MSO_SHAPE_TYPE.TEXT_BOX]
    pairs, footer = boxes[:6], boxes[6:]
    for (label, text), head, body in zip(stats, pairs[0::2], pairs[1::2]):
        set_text(head.text_frame, label)
        set_text(body.text_frame, text)
        body.text_frame.word_wrap = True
    for shape in footer:
        set_text(shape.text_frame, caption)
    slide.shapes.add_picture(str(FIGURES / "latency_breakdown.png"), Emu(609600), Emu(1651000), width=Emu(6858000))
    slide.notes_slide.notes_text_frame.text = (
        "Gecikmenin büyük kısmı tasarım gereği: pencere 10 sn, watermark 5 sn, tetikleme 2 sn. "
        "Karar ve uygulama 1 sn'nin altında. 2 kat hızda bu gecikme yarım sinyal çevriminden kısa. "
        "Kayıt hızı simülasyonun ürettiği yüktür, sistemin üst sınırı değildir."
    )
    ids = prs.slides._sldIdLst
    element = ids[-1]
    ids.remove(element)
    ids.insert(position, element)


def build_slides(build):
    prs = Presentation(REPORT / "sunum.pptx")
    index, results = find_slide(prs, "Deney sonuçları")
    if results is None:
        raise SystemExit("Sunumda 'Deney sonuçları' slaytı bulunamadı")
    fill_results(results)
    _, template = find_slide(prs, "Karar kuyruk")
    if template is not None and find_slide(prs, "Sistem performansı")[1] is None:
        add_performance_slide(prs, template, index + 1)
    out = build / "sunum.pptx"
    prs.save(out)
    return len(prs.slides), out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=REPORT / "build")
    parser.add_argument("--title", default="Gerçek Zamanlı Büyük Veri Tabanlı Adaptif Trafik Sinyal Kontrol Sistemi")
    args = parser.parse_args()
    if not (ANALYSIS / "comparison.csv").exists():
        print(f"{ANALYSIS} altında analiz çıktısı yok, önce analiz betikleri çalıştırılmalı", file=sys.stderr)
        return 1
    args.out.mkdir(parents=True, exist_ok=True)
    sections, docx = build_report(args.out, args.title)
    slides, pptx = build_slides(args.out)
    print(f"Rapor ({len(sections)} bölüm) -> {docx}")
    print(f"Sunum ({slides} slayt) -> {pptx}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
