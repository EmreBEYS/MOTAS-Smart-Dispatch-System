"""Excel dışa aktarma. Dosya diske yazılmaz, bellekten gönderilir."""
import io

from flask import send_file
from openpyxl import Workbook
from openpyxl.styles import Font


def _hucre(deger):
    # =, +, -, @ ile başlayan metin Excel'de formül olarak çalışmasın
    if isinstance(deger, str) and deger[:1] in ("=", "+", "-", "@"):
        return "'" + deger
    return deger


def excel_gonder(dosya_adi, basliklar, satirlar):
    kitap = Workbook()
    sayfa = kitap.active
    sayfa.append(basliklar)
    for hucre in sayfa[1]:
        hucre.font = Font(bold=True)
    sayfa.freeze_panes = "A2"
    for satir in satirlar:
        sayfa.append([_hucre(d) for d in satir])
    cikti = io.BytesIO()
    kitap.save(cikti)
    cikti.seek(0)
    return send_file(cikti, as_attachment=True, download_name=dosya_adi,
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
