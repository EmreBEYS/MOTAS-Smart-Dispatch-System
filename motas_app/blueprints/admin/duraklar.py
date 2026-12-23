import os

from flask import current_app, flash, redirect, render_template, request, url_for
from sqlalchemy import func, or_, select

from ...extensions import db
from ...forms import DurakForm
from ...models import Durak, Hat, HatYonu, Sefer
from ...services import denetim, rota_agi, ulasim
from ...services.export import excel_gonder
from ...services.konum import KonumHatasi, konum_tablosu_oku, konumlari_yaz
from . import bp
from .ortak import SAYFA_BOYU, bul_404, form_sayfasi, kaydet, sayfa_no, sil

AKTIF = "durak_yonetimi"
CAKISMA = "Bu durak kodu zaten kayıtlı."
KONUMSUZ = or_(Durak.latitude.is_(None), Durak.longitude.is_(None))


@bp.get("/duraklar")
def duraklar():
    q = (request.args.get("q") or "").strip()[:60]
    sayfa = sayfa_no()
    bas = (sayfa - 1) * SAYFA_BOYU
    if q:
        tumu = ulasim.durak_ara(q, pasif_dahil=True)
        toplam, liste = len(tumu), tumu[bas:bas + SAYFA_BOYU]
    else:
        toplam = db.session.scalar(select(func.count()).select_from(Durak))
        liste = db.session.scalars(select(Durak).order_by(Durak.durak_id).offset(bas).limit(SAYFA_BOYU)).all()
    return render_template("admin/duraklar.html", active_page=AKTIF, q=q, duraklar=liste, toplam=toplam,
                           sayfa=sayfa, sayfa_sayisi=max(1, -(-toplam // SAYFA_BOYU)))


@bp.get("/duraklar/excel")
def duraklar_excel():
    satirlar = db.session.execute(select(Durak.durak_id, Durak.durak_kodu, Durak.durak_adi, Durak.latitude,
                                         Durak.longitude, Durak.aktif).order_by(Durak.durak_id))
    return excel_gonder("duraklar_listesi.xlsx",
                        ["durak_id", "durak_kodu", "durak_adi", "latitude", "longitude", "aktif"], satirlar)


@bp.route("/durak-ekle", methods=["GET", "POST"])
def durak_ekle():
    form = DurakForm()
    if form.validate_on_submit():
        durak = Durak()
        form.kaydet(durak)
        db.session.add(durak)
        if kaydet("Durak eklendi.", CAKISMA):
            return redirect(url_for("admin.durak_detay", durak_id=durak.durak_id))
    return form_sayfasi(form, "Yeni durak", url_for("admin.duraklar"), AKTIF, konum_secici=True)


@bp.get("/durak/<int:durak_id>")
def durak_detay(durak_id):
    durak = bul_404(Durak, durak_id)
    kamera = f"image/durak_kamera/durak_{durak_id}.jpg"
    return render_template(
        "admin/durak_detay.html", active_page=AKTIF, durak=durak,
        hatlar=ulasim.duraklarin_hatlari([durak_id]).get(durak_id, []),
        kamera=kamera if os.path.exists(os.path.join(current_app.static_folder, kamera)) else None)


@bp.route("/durak-duzenle/<int:durak_id>", methods=["GET", "POST"])
def durak_duzenle(durak_id):
    durak = bul_404(Durak, durak_id)
    form = DurakForm(obj=durak)
    if form.validate_on_submit():
        form.kaydet(durak)
        if kaydet("Durak güncellendi.", CAKISMA):
            return redirect(url_for("admin.durak_detay", durak_id=durak_id))
    return form_sayfasi(form, "Durağı düzenle", url_for("admin.durak_detay", durak_id=durak_id), AKTIF,
                        konum_secici=True)


@bp.post("/durak-sil/<int:durak_id>")
def durak_sil(durak_id):
    return sil(bul_404(Durak, durak_id), "Durak silindi.", url_for("admin.duraklar"))


# ---------------------------------------------------------------- Konum raporu

@bp.get("/konum-raporu")
def konum_raporu():
    toplam = db.session.scalar(select(func.count()).select_from(Durak).where(Durak.aktif))
    konumsuz = db.session.scalars(select(Durak).where(Durak.aktif, KONUMSUZ).order_by(Durak.durak_kodu)).all()

    durak_sayisi = ulasim.hat_durak_sayilari()
    sefer_sayisi = dict(db.session.execute(
        select(Sefer.hat_id, func.count()).group_by(Sefer.hat_id)).all())
    # hat_id -> yön başına güzergâh çizgisi var mı?
    cizgiler = {}
    for hat_id, cizgisiz in db.session.execute(
            select(HatYonu.hat_id, HatYonu.guzergah.is_(None)).where(HatYonu.aktif)):
        cizgiler.setdefault(hat_id, []).append(not cizgisiz)
    eksik = []
    for h in ulasim.aktif_hatlar():
        satir = {"hat": h, "durak": durak_sayisi.get(h.hat_id, 0), "sefer": sefer_sayisi.get(h.hat_id, 0),
                 "yon": h.hat_id in cizgiler, "cizgi": all(cizgiler.get(h.hat_id, [False]))}
        if not all((satir["durak"], satir["sefer"], satir["yon"], satir["cizgi"])):
            eksik.append(satir)
    return render_template("admin/konum-raporu.html", active_page="konum_raporu", toplam=toplam,
                           konumsuz=konumsuz, eksik_hatlar=eksik,
                           gecen=ulasim.duraklarin_hatlari([d.durak_id for d in konumsuz]))


@bp.post("/konum-ice-aktar")
def konum_ice_aktar():
    rapor = redirect(url_for("admin.konum_raporu"))
    dosya = request.files.get("dosya")
    if not dosya or not dosya.filename:
        flash("Bir CSV veya XLSX dosyası seçin.", "warning")
        return rapor
    try:
        konumlar, hatalar = konum_tablosu_oku(dosya, dosya.filename)
    except KonumHatasi as e:
        flash(f"Dosya okunamadı: {e.mesaj}", "warning")
        return rapor
    except Exception:
        current_app.logger.exception("Konum dosyası okunamadı")
        flash("Dosya okunamadı veya bozuk.", "warning")
        return rapor

    uzerine = request.form.get("uzerine_yaz") == "true"
    guncellenen, bilinmeyen = konumlari_yaz(db.session, konumlar, uzerine)
    if guncellenen:
        denetim.toplu_kaydet(db.session, "duraklar", "Toplu konum yükleme",
                             {"guncellenen": guncellenen, "uzerine_yaz": uzerine})
    db.session.commit()
    rota_agi.sifirla()  # toplu güncelleme ORM olaylarından geçmez
    flash(f"{guncellenen} durağın konumu kaydedildi. {len(bilinmeyen)} bilinmeyen durak kodu, "
          f"{len(hatalar)} hatalı satır atlandı.", "success")
    for hata in hatalar[:10]:
        flash(hata, "warning")
    return rapor
