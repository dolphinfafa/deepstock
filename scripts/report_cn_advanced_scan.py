"""Local Windows OCR of the scanned C1 offering review. A conflicting reading is a lead only."""
from __future__ import annotations

import argparse
import base64
from collections import Counter
import json
from pathlib import Path
import subprocess

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_advanced_documents import FOLDER, claims, locations
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_prior_fields import amounts
from scripts.cn_public_reports import resolve
from scripts.report_cn_correction_evidence import MONEY, pin
from scripts.report_cn_interim_comparisons import norm
from scripts.report_cn_statement_evidence import require

PATH = "finalpage/2017-01-16/1203017866.PDF"
SOURCE = "f96916f45e4ace508090833b6610c0783fb1a0a1a14811371c6deb061270de08"
TEXT = "f9fdd8db6f6c9cc47ae346320a456739d37348089c247e668b0fb67779ccd3bf"
SCALES = (2.6, 3.1, 3.6, 4.1, 2.2, 2.85, 3.35, 3.85, 4.35, 4.65)
STRIPS = ((238, 88, 552, 131), (282, 117, 542, 132), (397, 114, 470, 131))
CLOSE = (4.5, 6.0, 8.0, 10.0)
COLUMNS = (292, 352, 413, 474)
EXPECTED = ("2016\u5e747\u4e009\u6708", "2015\u5e747\u4e009\u6708", "2016\u5e741\u4e009\u6708", "2015\u5e741\u4e009\u6708")
COMMAND = r"""$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null=[Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime]
$null=[Windows.Globalization.Language,Windows.Foundation,ContentType=WindowsRuntime]
$null=[Windows.Graphics.Imaging.SoftwareBitmap,Windows.Foundation,ContentType=WindowsRuntime]
$engine=[Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage([Windows.Globalization.Language]::new('zh-Hans-CN'))
if($null -eq $engine) {throw 'Missing local language'}
$waiter=[System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -like 'IAsyncOperation*' -and $_.GetGenericArguments().Length -eq 1 } | Select-Object -First 1
[Console]::OutputEncoding=[Text.Encoding]::UTF8
while($line=[Console]::ReadLine()){
    $d=$line.Split(' ')
    $buf=[System.Runtime.InteropServices.WindowsRuntime.WindowsRuntimeBufferExtensions]::AsBuffer([Convert]::FromBase64String($d[2]))
    $bitmap=[Windows.Graphics.Imaging.SoftwareBitmap]::new([Windows.Graphics.Imaging.BitmapPixelFormat]::Bgra8,[int]$d[0],[int]$d[1],[Windows.Graphics.Imaging.BitmapAlphaMode]::Ignore)
    try {
        $bitmap.CopyFromBuffer($buf)
        $task=$waiter.MakeGenericMethod([Windows.Media.Ocr.OcrResult]).Invoke($null,@($engine.RecognizeAsync($bitmap)))
        $ocr=$task.GetAwaiter().GetResult()
        $results=@()
        foreach($item in $ocr.Lines){
            $words=@()
            foreach($word in $item.Words){
                $b=$word.BoundingRect
                $words+=,@([int]$b.X,[int]$b.Y,[int]$b.Width,[int]$b.Height,[string]$word.Text)
            }
            $results+=,$words
        }
        [Console]::WriteLine((ConvertTo-Json -InputObject $results -Compress -Depth 8))
    } finally { $bitmap.Dispose() }
}"""


def recognize(doc, scale, box=None, *, page_number=6):
    import pypdfium2 as renderer
    require(type(page_number) is int and 1 <= page_number <= len(doc), "Invalid physical page")
    page = doc[page_number - 1]
    try:
        crop = (0, 0, 0, 0)
        if box:
            x0, y0, x1, y1 = box
            crop = (x0, page.get_height() - y1, page.get_width() - x1, y0)
        bitmap = page.render(scale=scale, crop=crop, force_bitmap_format=renderer.raw.FPDFBitmap_BGRA)
        try:
            w, h = bitmap.width, bitmap.height
            require(bitmap.stride == w * 4 and max(w, h) <= 4096, "Unsupported scan layout")
            payload = f"{w} {h} ".encode() + base64.b64encode(bytes(bitmap.buffer)) + b"\n"
        finally:
            bitmap.close()
    finally:
        page.close()
    # Fixed code only. Neither the document nor OCR tokens become shell arguments.
    run = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", COMMAND],
                         input=payload, capture_output=True, timeout=90)
    require(run.returncode == 0, "Local simplified Chinese reader unavailable")
    return json.loads(run.stdout.decode("utf-8-sig"))


def read(lines, scale, box):
    """Use fixed physical positions. Do not repair a glyph, punctuation, year, sign or amount."""
    x0, y0 = box[:2] if box else (0, 0)
    hits, headers, roles, captions = [], [], [], []
    for line in lines:
        text = norm("".join(word[-1] for word in line))
        x, y = round(line[0][0] / scale) + x0, round(line[0][1] / scale) + y0
        if 118 <= y <= 124:
            for j, left in enumerate(COLUMNS):
                if abs(x - left) <= 3 and text in EXPECTED:
                    require(text == EXPECTED[j], "Competing quarter or period label")
                    headers.append(j)
        if box:
            continue
        for left, top, label, key in ((241, 73, "\u5408\u5e76\u5229\u6da6\u8868", "statement"), (267, 89, "2016\u5e74\u7b2c3\u5b63\u5ea6", "period"),
                                      (475, 108, "\u5355\u4f4d:\u4eba\u6c11\u5e01\u5143", "cny")):
            if abs(x - left) <= 3 and abs(y - top) <= 3 and text == label:
                captions.append(key)
        if 500 <= y <= 506 and 65 <= x <= 71 and text == "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6":
            roles.append(y)
        if 500 <= y <= 506 and 410 <= x <= 416 and MONEY.fullmatch(text):
            values = amounts(text)
            require(len(values) == 1, "Unclear signed OCR amount")
            hits.append([x, y, values[0]])
    require(len(roles) <= 1 and len(hits) <= 1 and len(headers) == len(set(headers)), "Ambiguous scanned cells")
    pair = hits[0] if roles and hits and abs(roles[0] - hits[0][1]) <= 2 else None
    return dict(proof=pin(lines), scale=scale, box=list(box) if box else None, headers=sorted(headers),
                captions=sorted(captions), role=roles, matched=pair)


def assess(full, strips):
    require([(row["scale"], row["box"]) for row in full] == [(s, None) for s in SCALES]
            and [(row["scale"], tuple(row["box"])) for row in strips] == [(s, b) for b in STRIPS for s in CLOSE],
            "Changed resolution grid")
    headers = Counter(str(j) for row in strips for j in row["headers"])
    distinct = {s["scale"] for s in strips if 2 in s["headers"]}
    captions = Counter(k for row in full for k in row["captions"])
    values = Counter(r["matched"][2] for r in full if r["matched"])
    require(set(headers) == {"0", "1", "2", "3"} and len(distinct) >= 2
            and set(captions) == {"statement", "period", "cny"} and len(values) == 1 and sum(values.values()) >= 2,
            "Inconclusive or conflicting OCR")
    return dict(full=len(full), strips=len(strips), headers=headers, captions=captions,
                lines=sum(bool(r["role"]) for r in full), readable=sum(values.values()), value=next(iter(values)))


def measure(base, *, progress=False):
    import pypdfium2 as renderer
    entries = claims(base, "additional")
    stores = locations(base, "additional")
    file, version = resolve(PATH, stores)
    require(entries[PATH][:2] == ["20160930", "002848"] and version == SOURCE
            and str(renderer.PYPDFIUM_INFO) == "5.16.1", "Wrong scanned source")
    with renderer.PdfDocument(str(file)) as doc:
        require(len(doc) == 35, "Different review packet")
        full, strips = [], []
        for box in (None, *STRIPS):
            for scale in (CLOSE if box else SCALES):
                target = strips if box else full
                target.append(read(recognize(doc, scale, box), scale, box))
            if progress:
                print(json.dumps(dict(complete=len(full) + len(strips))), flush=True)
    require(resolve(PATH, stores) == (file, version), "Source changed during OCR")
    return dict(source=version, path=PATH, page=6, engine="zh-Hans-CN", command=pin(COMMAND), native=TEXT,
                full=full, strips=strips, result=assess(full, strips), holdout_locked=True, lead_only=True,
                outcomes_examined=False, input_changes=0, strategy_input_approved=False)


PROOF = "eaec1deab5d93ae277938d363f6dc09eebe6ba82e6a82eb247ac0e743d12c7c5"


def report(base, *, save=False, progress=False):
    packet = measure(base, progress=progress)
    require(pin(packet) == PROOF, "Different local OCR replay")
    if save:
        require(persist(base / FOLDER / "scan", packet) == PROOF, "Changed scan evidence")
    return dict(proof=PROOF, counts={k: v for k, v in packet["result"].items() if k != "value"},
                lead_only=True, input_changes=0, holdout_locked=True, strategy_input_approved=False,
                outcomes_examined=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
