from flask import render_template
from sqlalchemy import func, select

from ...extensions import db
from ...models import DenetimKaydi, Durak, Hat, KayipEsya, Otobus, Sefer, SikayetTalep, User
from ...services import ulasim
from . import bp


@bp.get("/dashboard")
def dashboard():
    def say(model, *kosul):
        return db.session.scalar(select(func.count()).select_from(model).where(*kosul))

    gun = ulasim.bugunun_gun_tipi()
    durumlar = dict(db.session.execute(select(Otobus.durum, func.count()).group_by(Otobus.durum)).all())
    return render_template(
        "admin/dashboard.html", active_page="dashboard", gun=gun, arac_durumlari=durumlar,
        sayilar={
            "hat": say(Hat, Hat.aktif), "durak": say(Durak, Durak.aktif),
            "sefer": say(Sefer, Sefer.gun_tipi == gun), "arac": say(Otobus), "kullanici": say(User),
            "konumsuz": say(Durak, Durak.aktif, Durak.latitude.is_(None)),
            "basvuru": say(SikayetTalep, SikayetTalep.durum == "Beklemede"),
            "kayip": say(KayipEsya, KayipEsya.durum == "Beklemede")},
        basvurular=db.session.scalars(select(SikayetTalep).where(SikayetTalep.durum == "Beklemede")
                                      .order_by(SikayetTalep.created_at).limit(5)).all(),
        kayiplar=db.session.scalars(select(KayipEsya).where(KayipEsya.durum == "Beklemede")
                                    .order_by(KayipEsya.created_at).limit(5)).all(),
        kayitlar=db.session.scalars(select(DenetimKaydi).order_by(DenetimKaydi.kayit_id.desc()).limit(6)).all())
