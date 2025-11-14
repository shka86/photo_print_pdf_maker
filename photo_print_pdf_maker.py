import argparse
import base64
import os
import sys
from fractions import Fraction

import piexif
from PIL import Image

TEMPLATE_FILE = "template.html"
CSS_FILE = "style.css"
def format_datetime(val):
    """
    EXIF の DateTimeOriginal（ 'YYYY:MM:DD HH:MM:SS' or bytes ）を
    'YYYY.MM.DD HH:MM:SS' に変換する
    """
    if val is None or val == "?":
        return "?"

    # ★ ここで bytes → str に強制変換
    if isinstance(val, bytes):
        val = val.decode("utf-8", errors="ignore")

    try:
        date_part, time_part = val.split(" ")
        y, m, d = date_part.split(":")

        # ドット区切りへ
        date_fmt = f"{y}.{m}.{d}"

        return f"{date_fmt}　{time_part}"

    except Exception:
        return val

def format_exposure_time(val):
    """
    val がタプル形式 (num, den) または float の場合に
    美しい露光時間表示へ変換する。
    例:
      0.008 → '1/125'
      (1, 4) → '1/4'
      1 → '1s'
    """
    if val is None:
        return "?"

    # (num, den) 形式 → float に
    if isinstance(val, tuple) and len(val) == 2 and val[1] != 0:
        val = val[0] / val[1]

    # 数値でない場合はそのまま
    if not isinstance(val, (int, float)):
        return val

    # 1秒以上はそのまま「1s」などで表示
    if val >= 1:
        return f"{val}s"

    # 1秒未満 → 分母を 1〜2000 くらいで最適化
    frac = Fraction(val).limit_denominator(2000)

    # もしちょうど 1/n で表せない時は近似値
    if frac.numerator == 1:
        return f"1/{frac.denominator}"
    else:
        # 例：0.3 → 3/10 のようなケース
        return f"{frac.numerator}/{frac.denominator}"

def load_template():
    with open(TEMPLATE_FILE, "r", encoding="utf-8") as f:
        return f.read()


def image_to_datauri(path):
    with open(path, "rb") as f:
        data = base64.b64encode(f.read()).decode("ascii")
    ext = os.path.splitext(path)[1].lower()
    mime = "image/jpeg" if ext in [".jpg", ".jpeg"] else "image/png"
    return f"data:{mime};base64,{data}"


def read_exif(path):
    exif_raw = piexif.load(path)
    # print(exif_raw)
    zeroth = exif_raw.get("0th", {})
    exif = exif_raw.get("Exif", {})

    def safe(i, ifd):
        val = ifd.get(i)
        if val is None:
            return "?"
        if isinstance(val, bytes):
            return val.decode("utf-8", errors="ignore")
        if isinstance(val, tuple) and len(val) == 2:
            try:
                return val[0] / val[1]
            except:
                return val
        return val

    return {
        "Make": safe(piexif.ImageIFD.Make, zeroth),
        "Model": safe(piexif.ImageIFD.Model, zeroth),
        "Lens": safe(piexif.ExifIFD.LensModel, exif),
        "Exposure": format_exposure_time(exif.get(piexif.ExifIFD.ExposureTime)),
        "F": safe(piexif.ExifIFD.FNumber, exif),
        "ISO": safe(piexif.ExifIFD.ISOSpeedRatings, exif),
        "Focal": get_focal_length(exif),
        "Date": format_datetime(exif.get(piexif.ExifIFD.DateTimeOriginal)),

    }

def get_focal_length(exif):
    val = exif.get(piexif.ExifIFD.FocalLength)
    if val is None:
        return "?"
    # 分数（例: (50, 1)）の場合
    if isinstance(val, tuple) and len(val) == 2 and val[1] != 0:
        return val[0] / val[1]
    return val

# def generate_html(image_path, margin_mm=10, paper="L", out="output.html"):
def generate_html(image_path, margin_mm=10, paper="L", caption="", out="output.html"):

    # --------------------------------------------------
    # 1) 画像情報とレイアウト計算
    # --------------------------------------------------
    img = Image.open(image_path)
    w, h = img.size
    aspect = w / h
    if aspect >= 1:  # landscape
        muki = "landscape"
    if aspect < 1:  # vertical
        muki = "vertical"

    PAPER = {
        "L": (127, 89),
        "2L": (178, 127),
        "A4": (210, 297),
    }
    pw, ph = PAPER[paper]

    # 向き調整
    if aspect >= 1 and pw < ph:
        pw, ph = ph, pw
        muki = "landscape"
    if aspect < 1 and pw > ph:
        pw, ph = ph, pw
        muki = "vertical"

    avail_w = pw - 2 * margin_mm
    avail_h = ph - 2 * margin_mm

    photo_h = min(avail_h * 0.95, avail_w / aspect)
    photo_w = photo_h * aspect

    text_h = avail_h - photo_h
    short_side = min(photo_w, photo_h)
    # font_size = short_side * 0.035  # 用紙が大きいときに大きすぎるのも変なので固定する
    font_size = 2.8
    print(font_size)

    # --------------------------------------------------
    # 2) EXIF 文字列を生成
    # --------------------------------------------------
    # ex = read_exif(image_path)
    # exif_rows = "\n".join(
    #     f'<div class="exif-item"><strong>{k}:</strong> {v}</div>'
    #     for k, v in ex.items()
    # )
    ex = read_exif(image_path)

    # print(ex)

    exif_text1 = (
        # f"{ex['Make']} / "
        # f"{ex['Model']} / "
        # f"{ex['Lens']} / "
        f"{ex['Focal']}mm ・ f/{ex['F']} ・ {ex['Exposure']}s ・ ISO{ex['ISO']} "
    )
    exif_text2 = (
        f"{ex['Date']}"
    )

    if (args.paper == "L") and (muki == "vertical"):
        exif_rows1 = f'<div class="exif-item">{exif_text1}</div>'
        exif_rows2 = f'<div class="exif-item">{exif_text2}</div>'
    else:
        exif_rows1 = f'<div class="exif-item">{exif_text1}　　|　　{exif_text2}</div>'
        exif_rows2 = ""


    # --------------------------------------------------
    # 3) template.html を読み込んで置換
    # --------------------------------------------------
    tpl = load_template()
    html = (
        tpl.replace("{PAGE_WIDTH}", f"{pw}")
        .replace("{PAGE_HEIGHT}", f"{ph}")
        .replace("{MARGIN}", f"{margin_mm}")
        .replace("{PHOTO_W}", f"{photo_w}")
        .replace("{PHOTO_H}", f"{photo_h}")
        .replace("{TEXT_H}", f"{text_h}")
        .replace("{FONT_SIZE}", f"{font_size}")
        .replace("{FILENAME}", os.path.basename(image_path))
        .replace("{DATA_URI}", image_to_datauri(image_path))
        .replace("{EXIF_ROWS1}", exif_rows1)
        .replace("{EXIF_ROWS2}", exif_rows2)
        .replace("{CAPTION}", caption)
    )

    # --------------------------------------------------
    # 4) HTML 出力
    # --------------------------------------------------
    with open(out, "w", encoding="utf-8") as f:
        f.write(html)

    print("Generated:", out)



if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate photo layout HTML with EXIF.")
    parser.add_argument("filepath", help="Input image file")
    parser.add_argument("-m", "--margin", type=int, default=5, help="Margin in mm (default: 10mm)")
    parser.add_argument("-p", "--paper", default="L", choices=["L", "2L", "A4"], help="Paper size (default: L)")
    parser.add_argument("-c", "--caption", default="", help="Caption text (optional)")
    parser.add_argument("-o", "--out", default="output.html", help="Output HTML filename")
    args = parser.parse_args()

    generate_html(
        args.filepath,
        margin_mm=args.margin,
        paper=args.paper,
        caption=args.caption,
        out=args.out,
    )
