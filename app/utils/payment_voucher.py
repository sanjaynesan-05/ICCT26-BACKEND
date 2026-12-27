"""Generate ICCT27 payment voucher PDFs from the supplied mail assets."""

from datetime import date, datetime
from io import BytesIO
from pathlib import Path
from typing import Any, Dict

from PIL import Image
from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

from config.settings import settings


ASSET_DIR = Path(__file__).resolve().parents[2] / "mail assests"
NAVY = HexColor("#142C52")
GOLD = HexColor("#D9A51B")
GRAY = HexColor("#566273")
PALE = HexColor("#E6E9EE")
GREEN = HexColor("#0B9271")


def _register_fonts() -> tuple[str, str]:
    """Use an installed Unicode font when available, otherwise safe PDF fonts."""
    candidates = (
        (Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"), Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")),
        (Path("C:/Windows/Fonts/arial.ttf"), Path("C:/Windows/Fonts/arialbd.ttf")),
    )
    for regular, bold in candidates:
        if regular.is_file() and bold.is_file():
            if "VoucherUnicode" not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont("VoucherUnicode", str(regular)))
                pdfmetrics.registerFont(TTFont("VoucherUnicodeBold", str(bold)))
            return "VoucherUnicode", "VoucherUnicodeBold"
    return "Helvetica", "Helvetica-Bold"


def _approval_date_text(value: Any) -> str:
    if isinstance(value, datetime):
        return value.strftime("%d/%m/%Y")
    if isinstance(value, date):
        return value.strftime("%d/%m/%Y")
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value).strftime("%d/%m/%Y")
        except ValueError:
            return value[:10]
    return date.today().strftime("%d/%m/%Y")


def _transparent_signature(path: Path) -> ImageReader:
    """Remove the white paper background from a provided signature asset."""
    image = Image.open(path).convert("RGBA")
    gray = image.convert("RGB").convert("L")
    alpha = gray.point(lambda value: max(0, min(255, (248 - value) * 8)))
    image.putalpha(alpha)
    bounds = alpha.point(lambda value: 255 if value > 24 else 0).getbbox()
    if bounds:
        image = image.crop(bounds)
    image.thumbnail((720, 180), Image.Resampling.LANCZOS)
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    buffer.seek(0)
    return ImageReader(buffer)


def _logo_reader(path: Path) -> ImageReader:
    image = Image.open(path).convert("RGBA")
    image.thumbnail((180, 180), Image.Resampling.LANCZOS)
    buffer = BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    buffer.seek(0)
    return ImageReader(buffer)


def _draw_fitted(c: canvas.Canvas, value: str, x: float, y: float, max_width: float, font: str, size: float) -> None:
    text = str(value or "")
    while size > 7 and pdfmetrics.stringWidth(text, font, size) > max_width:
        size -= 0.5
    c.setFont(font, size)
    c.drawString(x, y, text)


def _amount_in_words(value: int) -> str:
    ones = ("Zero", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten", "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen", "Seventeen", "Eighteen", "Nineteen")
    tens = ("", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety")

    def under_thousand(number: int) -> str:
        parts = []
        if number >= 100:
            parts.extend((ones[number // 100], "Hundred"))
            number %= 100
        if number >= 20:
            parts.append(tens[number // 10])
            if number % 10:
                parts.append(ones[number % 10])
        elif number:
            parts.append(ones[number])
        return " ".join(parts)

    amount = max(0, int(value))
    if amount == 0:
        return "Zero"
    parts = []
    for scale, label in ((1_000_000, "Million"), (1_000, "Thousand"), (1, "")):
        group, amount = divmod(amount, scale)
        if group:
            parts.append(under_thousand(group))
            if label:
                parts.append(label)
    return " ".join(parts)


def generate_payment_voucher_pdf(team: Dict[str, Any], voucher_number: str, amount: int, approval_date: Any) -> bytes:
    """Render one voucher using only files in the repository's `mail assests` folder."""
    required = [
        "churchlogo.png",
        "adonailogo.png",
        "presbyter.png",
        "secretary.png",
        "treasurer.png",
        "youthConvenor.png",
    ]
    missing = [name for name in required if not (ASSET_DIR / name).is_file()]
    if missing:
        raise FileNotFoundError(f"Payment voucher asset(s) missing: {', '.join(missing)}")

    regular, bold = _register_fonts()
    page_width, page_height = landscape(A4)
    output = BytesIO()
    c = canvas.Canvas(output, pagesize=(page_width, page_height), pageCompression=1)
    c.setTitle(f"ICCT27 Payment Voucher - {voucher_number}")

    c.setFillColor(white)
    c.rect(0, 0, page_width, page_height, fill=1, stroke=0)
    c.setStrokeColor(NAVY)
    c.setLineWidth(0.8)
    c.roundRect(24, 24, page_width - 48, page_height - 48, 8, fill=0, stroke=1)
    c.setStrokeColor(GOLD)
    c.setLineWidth(1.5)
    c.line(32, page_height - 32, page_width - 32, page_height - 32)

    c.drawImage(_logo_reader(ASSET_DIR / "churchlogo.png"), 40, page_height - 92, width=52, height=52, preserveAspectRatio=True, anchor="c", mask="auto")
    c.drawImage(_logo_reader(ASSET_DIR / "adonailogo.png"), page_width - 92, page_height - 92, width=52, height=52, preserveAspectRatio=True, anchor="c", mask="auto")
    c.setFillColor(NAVY)
    c.setFont(bold, 16)
    c.drawCentredString(page_width / 2, page_height - 53, "CSI St. Peter's Church")
    c.setFillColor(GRAY)
    c.setFont(bold, 11)
    c.drawCentredString(page_width / 2, page_height - 70, "Youth Fellowship")
    c.setFont(regular, 7.5)
    c.drawCentredString(page_width / 2, page_height - 83, "Rathinapuri, Coimbatore - 641027")
    c.setStrokeColor(PALE)
    c.setLineWidth(1)
    c.line(40, page_height - 101, page_width - 40, page_height - 101)

    c.setFillColor(NAVY)
    c.setFont(bold, 10.5)
    c.drawString(42, page_height - 124, "ICCT '27 — Inter Church Cricket Tournament")
    c.setFillColor(HexColor("#17191D"))
    c.setFont(bold, 13)
    c.drawCentredString(page_width / 2, page_height - 124, "PAYMENT VOUCHER")
    c.setFillColor(GRAY)
    c.setFont(regular, 9)
    c.drawRightString(page_width - 42, page_height - 119, "Voucher No:")
    c.setFillColor(HexColor("#6C3BC6"))
    c.setFont(bold, 9.5)
    c.drawRightString(page_width - 42, page_height - 133, voucher_number)
    c.setFillColor(GRAY)
    c.setFont(regular, 9)
    c.drawRightString(page_width - 42, page_height - 148, f"Date: {_approval_date_text(approval_date)}")
    c.setStrokeColor(PALE)
    c.line(40, page_height - 160, page_width - 40, page_height - 160)

    c.saveState()
    c.translate(page_width / 2, page_height / 2)
    c.rotate(18)
    c.setFillColor(HexColor("#F7F8FA"))
    c.setFont(bold, 38)
    c.drawCentredString(0, 0, "ICCT27 • OFFICIAL VOUCHER")
    c.restoreState()

    fields = (
        ("Team ID", team.get("team_id", "")),
        ("Team Name", team.get("team_name", "")),
        ("Church Name", team.get("church_name", "")),
    )
    for index, (label, value) in enumerate(fields):
        y = page_height - 204 - index * 32
        c.setFillColor(GRAY)
        c.setFont(bold, 10)
        c.drawString(42, y, label)
        c.setFillColor(NAVY)
        _draw_fitted(c, f":  {value}", 160, y, page_width - 370, bold, 10)

    c.setFillColor(GRAY)
    c.setFont(regular, 9.5)
    c.drawCentredString(page_width - 170, page_height - 204, "Amount Paid")
    c.setFillColor(GREEN)
    c.setFont(bold, 27)
    # INR is used as a reliable rupee rendering fallback on systems without an Indian currency glyph.
    c.drawCentredString(page_width - 170, page_height - 244, f"INR {amount:,}")
    c.setFillColor(GRAY)
    c.setFont(regular, 8.5)
    c.drawCentredString(page_width - 170, page_height - 262, f"Rupees {_amount_in_words(amount)} Only")

    signers = (
        ("Rev. J. Paul Martin", "Presbyter & Chairman", ASSET_DIR / "presbyter.png"),
        ("E. Prasath", "Secretary", ASSET_DIR / "secretary.png"),
        ("I. Jamunarani", "Treasurer", ASSET_DIR / "treasurer.png"),
        ("Robinson Charly", "Youth Convenor", ASSET_DIR / "youthConvenor.png"),
    )
    left, right = 43, page_width - 43
    column_width = (right - left) / 4
    signature_top = page_height - 315
    for index, (name, title, signature_path) in enumerate(signers):
        center_x = left + column_width * (index + 0.5)
        if signature_path:
            image = _transparent_signature(signature_path)
            c.drawImage(image, center_x - (column_width - 28) / 2, signature_top - 45, width=column_width - 28, height=45, preserveAspectRatio=True, anchor="c", mask="auto")
        c.setStrokeColor(NAVY)
        c.setLineWidth(0.55)
        c.line(center_x - column_width * 0.34, signature_top - 51, center_x + column_width * 0.34, signature_top - 51)
        c.setFillColor(NAVY)
        c.setFont(bold, 8.5)
        c.drawCentredString(center_x, signature_top - 65, name)
        c.setFillColor(GRAY)
        c.setFont(regular, 8)
        c.drawCentredString(center_x, signature_top - 78, title)

    c.setFillColor(GRAY)
    c.setFont(regular, 7)
    c.drawCentredString(page_width / 2, 37, "ICCT27 • Payment acknowledgement")
    c.showPage()
    c.save()
    return output.getvalue()
