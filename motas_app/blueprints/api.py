from flask import Blueprint, jsonify, request
from sqlalchemy import select

from ..extensions import db, limiter
from ..metin import tr_baslik
from ..models import Durak
from ..services import hava, rota_agi, route_planner, ulasim
from ..services.konum import KoordinatHatasi, koordinat_dogrula

bp = Blueprint("api", __name__)


@bp.get("/duraklar")
def duraklar():
    satirlar = db.session.execute(
        select(Durak.durak_id, Durak.durak_adi, Durak.latitude, Durak.longitude)
        .where(Durak.aktif, Durak.latitude.is_not(None), Durak.longitude.is_not(None)).order_by(Durak.durak_id))
    yanit = jsonify([[i, tr_baslik(ad), float(lat), float(lon)] for i, ad, lat, lon in satirlar])
    yanit.headers["Cache-Control"] = "public, max-age=300"
    return yanit


@bp.get("/ara")
@limiter.limit("120 per minute")
def ara():
    """Arama kutusu önerileri. ?tur=durak yalnızca durakları döndürür."""
    sorgu = request.args.get("q", "")[:60]
    if len(sorgu.strip()) < (1 if request.args.get("tur") != "durak" else 2):
        return jsonify(hatlar=[], duraklar=[])
    hatlar = [] if request.args.get("tur") == "durak" else ulasim.hat_ara(sorgu)[:6]
    # Aynı adlı duraklar (karşılıklı yönler) öneride bir kez görünsün; ad farklı
    # yerlerde de varsa durak koduyla ayrılsın
    gruplar = {}
    noktalar = rota_agi.ag().noktalar
    for d in ulasim.durak_ara(sorgu, 60) if len(sorgu.strip()) > 1 else []:
        if d.durak_id in noktalar:
            gruplar.setdefault(tr_baslik(d.durak_adi), []).append(noktalar[d.durak_id])
    adlar = {}
    for ad, grup in gruplar.items():
        kumeler = route_planner.ayri_yerler(grup)
        for kume in kumeler:
            adlar[ad if len(kumeler) == 1 else route_planner.kodlu_ad(kume[0])] = kume[0].id
    return jsonify(hatlar=[ulasim.hat_ozeti(h) for h in hatlar],
                   duraklar=[{"id": i, "ad": ad} for ad, i in list(adlar.items())[:8]])


@bp.get("/hava")
def hava_durumu():
    veri = hava.durum()
    if veri is None:
        return jsonify(hata="Hava durumu şu anda alınamıyor."), 503
    yanit = jsonify(veri)
    yanit.headers["Cache-Control"] = "public, max-age=600"
    return yanit


# Konum kişisel veridir: URL'ye ve sunucu loglarına düşmemesi için POST gövdesinde alınır
@bp.post("/yakin-duraklar")
@limiter.limit("30 per minute")
def yakin_duraklar():
    veri = request.get_json(silent=True)
    if not isinstance(veri, dict):
        return jsonify(hata="Geçersiz istek."), 400
    try:
        enlem, boylam = koordinat_dogrula(veri.get("lat"), veri.get("lon"))
    except KoordinatHatasi:
        return jsonify(hata="Konumunuz Malatya hizmet alanı dışında görünüyor."), 400
    yakin = ulasim.yakin_duraklar(enlem, boylam)
    hatlar = ulasim.duraklarin_hatlari([d.durak_id for _, d in yakin])
    return jsonify([{"id": d.durak_id, "kod": d.durak_kodu, "ad": tr_baslik(d.durak_adi), "lat": d.konum[0], "lon": d.konum[1],
                     "mesafe": round(m), "hatlar": [h.hat_kodu for h in hatlar.get(d.durak_id, [])]}
                    for m, d in yakin])
