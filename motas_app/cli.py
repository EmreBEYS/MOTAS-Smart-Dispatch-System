import click
from sqlalchemy import func, select

from .extensions import db
from .models import Durak, Hat, HatYonu, HatYonuDurak, Role, Sefer, User


def kur(app):
    @app.cli.command("rol-ver")
    @click.argument("email")
    @click.argument("rol", type=click.Choice(["admin", "operator", "user"]))
    def rol_ver(email, rol):
        """Kayıtlı bir kullanıcının rolünü değiştirir (ilk yönetici için)."""
        kullanici = db.session.scalar(select(User).where(func.lower(User.email) == email.lower()))
        if kullanici is None:
            raise click.ClickException("Bu e-posta ile kayıtlı kullanıcı yok; önce /register ile kayıt olun.")
        kullanici.role_id = {"admin": Role.ADMIN, "operator": Role.OPERATOR, "user": Role.KULLANICI}[rol]
        db.session.commit()
        click.echo(f"{kullanici.email} artık: {rol}")

    @app.cli.command("ornek-veri")
    def ornek_veri():
        """Boş veritabanına geliştirme için iki hat ve üç durak ekler."""
        from datetime import time

        if db.session.scalar(select(func.count()).select_from(Hat)):
            raise click.ClickException("Veritabanında zaten hat var; örnek veri eklenmedi.")
        duraklar = [Durak(durak_kodu=k, durak_adi=a, latitude=lat, longitude=lon) for k, a, lat, lon in (
            ("D001", "ÖRNEK DURAK MERKEZ", 38.3554, 38.3095),
            ("D002", "ÖRNEK DURAK ÜNİVERSİTE", 38.3327, 38.4495),
            ("D003", "ÖRNEK DURAK HASTANE", 38.3420, 38.3600))]
        hatlar = [Hat(hat_kodu="1", hat_adi="1 - MERKEZ - ÜNİVERSİTE"), Hat(hat_kodu="2", hat_adi="2 - MERKEZ - HASTANE")]
        db.session.add_all(duraklar + hatlar)
        db.session.flush()
        for hat, son in zip(hatlar, duraklar[1:]):
            for tip, sira in (("gidis", [duraklar[0], son]), ("donus", [son, duraklar[0]])):
                yon = HatYonu(hat_id=hat.hat_id, yon_tipi=tip, yon_basligi=" → ".join(d.durak_adi for d in sira))
                db.session.add(yon)
                db.session.flush()
                db.session.add_all(HatYonuDurak(yon_id=yon.yon_id, durak_id=d.durak_id, durak_sirasi=i)
                                   for i, d in enumerate(sira, 1))
            db.session.add_all(Sefer(hat_id=hat.hat_id, gun_tipi=g, yon=y, saat=time(s))
                               for g in ("Hafta İçi", "Hafta Sonu") for y in ("Gidiş", "Dönüş") for s in range(7, 23, 2))
        db.session.commit()
        click.echo("Örnek veri eklendi.")
