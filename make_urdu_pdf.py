"""
Generates Meltdown_Guide_Urdu.pdf with real Urdu text.
Run: python make_urdu_pdf.py
"""
import os
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

# Try to use a Unicode font that supports Urdu
FONT_PATHS = [
    r"C:\Windows\Fonts\NotoNastaliqUrdu-Regular.ttf",
    r"C:\Windows\Fonts\JameelNooriNastaleeq.ttf",
    r"C:\Windows\Fonts\Arial.ttf",  # fallback - supports basic Urdu
]

FONT_NAME = "UrduFont"
for path in FONT_PATHS:
    if os.path.exists(path):
        pdfmetrics.registerFont(TTFont(FONT_NAME, path))
        print(f"Using font: {path}")
        break
else:
    raise SystemExit("No Urdu font found. Install Noto Nastaliq Urdu from Google Fonts.")

OUTPUT_PATH = os.path.join(
    os.path.dirname(__file__), "assets", "pdfs", "Meltdown_Guide_Urdu.pdf"
)
os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)

urdu_style = ParagraphStyle(
    name="Urdu",
    fontName=FONT_NAME,
    fontSize=14,
    leading=24,
    alignment=2,  # right-aligned
    rightIndent=0,
)
title_style = ParagraphStyle(
    name="Title",
    fontName=FONT_NAME,
    fontSize=20,
    leading=30,
    alignment=1,  # center
    spaceAfter=20,
)

content = [
    ("میلٹ ڈاؤن اور خود پر قابو پانے کی گائیڈ", title_style),
    ("", None),
    ("<b>میلٹ ڈاؤن کیا ہے؟</b>", urdu_style),
    ("میلٹ ڈاؤن اس وقت ہوتا ہے جب بچہ حسی دباؤ، تھکن یا جذباتی اوورلوڈ کی وجہ سے خود پر قابو کھو دیتا ہے۔ یہ عام شرارت یا ضد نہیں ہے۔", urdu_style),
    ("", None),
    ("<b>۱۔ ابتدائی علامات</b>", urdu_style),
    ("اونچی آوازوں سے پریشانی، تیز روشنی سے آنکھیں بند کرنا، معمول میں تبدیلی پر چڑچڑاپن، بار بار ہاتھ پاؤں ہلانا۔", urdu_style),
    ("", None),
    ("<b>۲۔ پرسکون جگہ فراہم کریں</b>", urdu_style),
    ("بچے کو خاموش کمرے میں لے جائیں۔ روشنی کم کریں، شور ختم کریں، اور ایک وقت میں ایک ہی کام کہیں۔ زیادہ ہدایات نہ دیں۔", urdu_style),
    ("", None),
    ("<b>۳۔ نرم سہارا دیں</b>", urdu_style),
    ("مختصر اور پرسکون جملے استعمال کریں جیسے: \"میں یہاں ہوں\"، \"تم محفوظ ہو\"۔ جسمانی حفاظت یقینی بنائیں لیکن زبردستی گلے نہ لگائیں۔", urdu_style),
    ("", None),
    ("<b>۴۔ بحالی</b>", urdu_style),
    ("پانی پلائیں، کوئی آرام دہ چیز دیں (کھلونا، کمبل)، اور آہستہ آہستہ معمول پر واپس آئیں۔ فوراً سوال نہ پوچھیں۔", urdu_style),
    ("", None),
    ("<b>۵۔ یاد رکھیں</b>", urdu_style),
    ("میلٹ ڈاؤن کے دوران سزا کام نہیں کرتی۔ بچے کا دماغ اس وقت منطقی سوچ کے قابل نہیں ہوتا۔ صبر اور محبت سب سے زیادہ مؤثر ہیں۔", urdu_style),
    ("", None),
    ("<b>کب ڈاکٹر سے رجوع کریں؟</b>", urdu_style),
    ("اگر میلٹ ڈاؤن روزانہ ہو، ایک گھنٹے سے زیادہ جاری رہے، یا بچہ خود کو یا دوسروں کو نقصان پہنچائے، تو ماہرِ اطفال یا بچوں کے ماہرِ نفسیات سے رابطہ کریں۔", urdu_style),
]

doc = SimpleDocTemplate(OUTPUT_PATH, pagesize=A4,
                        rightMargin=40, leftMargin=40,
                        topMargin=40, bottomMargin=40)
story = []
for text, style in content:
    if style is None:
        story.append(Spacer(1, 10))
    else:
        story.append(Paragraph(text, style))

doc.build(story)
print(f"Saved: {OUTPUT_PATH}")