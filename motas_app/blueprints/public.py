from datetime import datetime, timedelta

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from sqlalchemy import func, select, text

from ..extensions import db, limiter
from ..forms import BasvuruForm, KayipEsyaForm
from ..metin import tr_baslik, yer_temizle
from ..models import BASVURU_TURLERI, GUN_TIPLERI, YONLER, Durak, Duyuru, Hat, KayipEsya, Sefer, SikayetTalep
from ..services import ai_assistant, route_planner, ulasim

bp = Blueprint("public", __name__)
SAYFA_BOYU = 40


def _rota_istegi(kaynak):
    """Formdan (nereden, nereye, an, siralama, hata) okur; tüm girdiler burada sınırlanır."""
    nereden, nereye = (yer_temizle(kaynak.get(a)) for a in ("nereden", "nereye"))
    siralama = kaynak.get("sirala", "hizli")
    if siralama not in route_planner.SIRALAMALAR:
        siralama = "hizli"
    simdi = an = ulasim.simdi()
    if zaman := (kaynak.get("zaman") or "").strip()[:16]:
        try:
            an = datetime.strptime(zaman, "%Y-%m-%dT%H:%M").replace(tzinfo=ulasim.SAAT_DILIMI)
        except ValueError:
            return nereden, nereye, None, siralama, "Kalkış zamanı anlaşılamadı."
        if not simdi - timedelta(days=1) <= an <= simdi + timedelta(days=60):
            return nereden, nereye, None, siralama, "Kalkış zamanı bugünden en çok 60 gün sonrası olabilir."
    return nereden, nereye, an, siralama, None


def _sayfa_no():
    return max(1, request.args.get("sayfa", 1, type=int) or 1)


def _duyurular():
    return select(Duyuru).where(Duyuru.yayin_durumu).order_by(Duyuru.created_at.desc(), Duyuru.duyuru_id.desc())


@bp.get("/")
def home():
    # Bugün en çok seferi olan hatlar
    gun = ulasim.bugunun_gun_tipi()
    yogun = db.session.execute(
        select(Hat, func.count().label("n")).join(Sefer, Sefer.hat_id == Hat.hat_id)
        .where(Hat.aktif, Sefer.gun_tipi == gun).group_by(Hat.hat_id)
        .order_by(func.count().desc(), Hat.hat_kodu).limit(6)).all()
    return render_template(
        "index.html", yogun=yogun,
        duyurular=db.session.scalars(_duyurular().limit(4)).all())


def _harita_verisi(secenekler):
    return [[{"tur": b.tur, "kod": b.desen.hat_kodu if b.desen else None,
              "bas": tr_baslik(b.bas.ad), "bit": tr_baslik(b.bit.ad),
              "cizgi": [[round(x, 5), round(y, 5)] for x, y in b.cizgi]} for b in s.bacaklar] for s in secenekler]


def _rota_sayfasi(nereden, nereye, an, siralama, hata, zaman, sonuc, **ek):
    return render_template(
        "pages/nasil_giderim.html", nereden=nereden, nereye=nereye, siralama=siralama, hata=hata, zaman=zaman, an=an,
        siralamalar=route_planner.SIRALAMALAR, sonuc=sonuc, ai_var=ai_assistant.kullanilabilir(),
        harita_verisi=_harita_verisi(sonuc.secenekler) if sonuc else [], **ek), 400 if hata else 200


@bp.get("/nasil-giderim")
@limiter.limit("30 per minute")
def nasil_giderim():
    nereden, nereye, an, siralama, hata = _rota_istegi(request.args)
    if not hata and (request.args.get("nereden") or request.args.get("nereye")) and not (nereden and nereye):
        hata = "Kalkış ve varış için durak adı yazın."
    sonuc = route_planner.rota_bul(nereden, nereye, an, siralama) if nereden and nereye and not hata else None
    return _rota_sayfasi(nereden, nereye, an, siralama, hata, "" if hata else request.args.get("zaman", ""), sonuc)


@bp.post("/ai-yol-tarifi")
@limiter.limit("10 per minute")
def ai_yol_tarifi():
    """Seçilen yolculuğu anlatır. Yolculuk istemciden alınmaz, burada yeniden hesaplanır."""
    nereden, nereye, an, siralama, hata = _rota_istegi(request.form)
    no = request.form.get("no", type=int)
    sonuc = route_planner.rota_bul(nereden, nereye, an, siralama) if nereden and nereye and not hata else None
    if sonuc is None or no is None or not 0 <= no < len(sonuc.secenekler):
        flash("Yolculuk bulunamadı; lütfen yeniden arayın.", "warning")
        return redirect(url_for("public.nasil_giderim"))
    metin, yapay_zeka = ai_assistant.anlat(sonuc.secenekler[no])
    return _rota_sayfasi(nereden, nereye, an, siralama, None, request.form.get("zaman", ""), sonuc,
                         anlatim={"no": no, "metin": metin, "yapay_zeka": yapay_zeka})


@bp.get("/ara")
@limiter.limit("60 per minute")
def ara():
    q = (request.args.get("q") or "").strip()[:60]
    hatlar = ulasim.hat_ara(q)
    if len(hatlar) == 1 and hatlar[0].hat_kodu.lower() == q.lower():
        return redirect(url_for("public.hat_detay", hat_id=hatlar[0].hat_id))
    duraklar = ulasim.durak_ara(q) if len(q) > 1 else []
    return render_template("pages/ara.html", q=q, hatlar=hatlar, duraklar=duraklar[:SAYFA_BOYU],
                           durak_toplam=len(duraklar),
                           gecen=ulasim.duraklarin_hatlari([d.durak_id for d in duraklar[:SAYFA_BOYU]]))


@bp.get("/hatlar")
def hatlar():
    liste = ulasim.aktif_hatlar()
    return render_template("pages/hatlar.html", hatlar=liste, durak_sayilari=ulasim.hat_durak_sayilari(),
                           kalkislar=ulasim.siradaki_kalkislar([h.hat_id for h in liste], 1))


@bp.get("/hat-detay/<int:hat_id>")
def hat_detay(hat_id):
    hat = db.session.get(Hat, hat_id)
    if hat is None:
        flash("Hat bulunamadı.", "warning")
        return redirect(url_for("public.hatlar"))
    yonler = ulasim.hat_yonleri(hat_id)
    seferler = ulasim.sefer_tablosu(hat_id)
    tatil_kopya = not any(seferler["Resmi Tatil"].values())
    if tatil_kopya:  # ayrı tatil tarifesi yoksa hafta sonu saatleri uygulanır
        seferler["Resmi Tatil"] = seferler["Hafta Sonu"]
    an = ulasim.simdi()
    return render_template(
        "pages/hat_detay.html", hat=hat, yonler=yonler, seferler=seferler, tatil_kopya=tatil_kopya,
        harita_verisi=[ulasim.harita_yonu(y) for y in yonler], gun_tipleri=GUN_TIPLERI,
        sefer_yonleri=[y for y in YONLER if any(seferler[g][y] for g in GUN_TIPLERI)],
        kalkislar=ulasim.siradaki_kalkislar([hat_id], 3, an), bugun=ulasim.bugunun_gun_tipi(an),
        simdi=an.time().replace(tzinfo=None))


@bp.get("/duraklar")
def duraklar():
    q = (request.args.get("q") or "").strip()[:60]
    sayfa = _sayfa_no()
    if q:
        tumu = ulasim.durak_ara(q)
        toplam, liste = len(tumu), tumu[(sayfa - 1) * SAYFA_BOYU:sayfa * SAYFA_BOYU]
    else:
        toplam = db.session.scalar(select(func.count()).select_from(Durak).where(Durak.aktif))
        liste = db.session.scalars(select(Durak).where(Durak.aktif).order_by(Durak.durak_adi, Durak.durak_id)
                                   .offset((sayfa - 1) * SAYFA_BOYU).limit(SAYFA_BOYU)).all()
    return render_template("pages/duraklar.html", q=q, duraklar=liste, toplam=toplam, sayfa=sayfa,
                           sayfa_sayisi=max(1, -(-toplam // SAYFA_BOYU)),
                           gecen=ulasim.duraklarin_hatlari([d.durak_id for d in liste]))


@bp.get("/durak/<int:durak_id>")
def durak_detay(durak_id):
    durak = db.session.get(Durak, durak_id)
    if durak is None or not durak.aktif:
        flash("Durak bulunamadı.", "warning")
        return redirect(url_for("public.duraklar"))
    gecen = ulasim.duraklarin_hatlari([durak_id]).get(durak_id, [])
    return render_template("pages/durak-detay.html", durak=durak, hatlar=gecen,
                           kalkislar=ulasim.siradaki_kalkislar([h.hat_id for h in gecen], 2))


@bp.get("/harita")
def harita():
    return render_template("pages/harita.html")


@bp.get("/duyurular")
def duyurular():
    sayfa = db.paginate(_duyurular(), page=_sayfa_no(), per_page=12, error_out=False)
    return render_template("pages/duyurular.html", sayfa=sayfa)


@bp.get("/duyuru/<int:duyuru_id>")
def duyuru_detay(duyuru_id):
    duyuru = db.session.get(Duyuru, duyuru_id)
    if duyuru is None or not duyuru.yayin_durumu:
        abort(404)
    return render_template("pages/duyuru-detay.html", duyuru=duyuru)


@bp.route("/kayip-esya-basvurusu", methods=["GET", "POST"])
@limiter.limit("5 per minute", methods=["POST"])
def kayip_esya_basvurusu():
    form = KayipEsyaForm()
    if form.validate_on_submit():
        kayit = KayipEsya()
        form.populate_obj(kayit)
        db.session.add(kayit)
        db.session.commit()
        flash(f"Kayıp eşya başvurunuz alındı. Başvuru numaranız: K-{kayit.basvuru_id}", "success")
        return redirect(url_for("public.kayip_esya_basvurusu"))
    return render_template("pages/kayip_esya_basvurusu.html", form=form), 400 if form.errors else 200


@bp.route("/bize-ulasin", methods=["GET", "POST"])
@limiter.limit("5 per minute", methods=["POST"])
def bize_ulasin():
    form = BasvuruForm()
    if request.method == "GET" and request.args.get("tur") in BASVURU_TURLERI:
        form.basvuru_turu.data = request.args["tur"]
    if form.validate_on_submit():
        kayit = SikayetTalep()
        form.populate_obj(kayit)
        db.session.add(kayit)
        db.session.commit()
        flash(f"Başvurunuz alındı. Başvuru numaranız: B-{kayit.id}", "success")
        return redirect(url_for("public.bize_ulasin"))
    return render_template("pages/bize_ulasin.html", form=form), 400 if form.errors else 200


@bp.get("/saglik")
def saglik():
    """Docker ve ters vekil sağlık denetimi: uygulama ve veritabanı ayakta mı?"""
    db.session.execute(text("SELECT 1"))
    return {"durum": "tamam"}
