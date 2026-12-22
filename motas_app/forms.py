"""WTForms tanımları. CSRF tüm POST'larda CSRFProtect ile denetlendiği için
formların kendi CSRF alanı kapalıdır."""
from flask_wtf import FlaskForm
from flask_wtf.file import FileField
from wtforms import (BooleanField, DateField, EmailField, IntegerField, SelectField, StringField,
                     TextAreaField, TimeField)
from wtforms.fields.choices import SelectChoice
from wtforms.validators import DataRequired, InputRequired, Length, NumberRange, Optional, Regexp, ValidationError

from .models import (ARAC_DURUMLARI, BASVURU_DURUMLARI, BASVURU_TURLERI, GUN_TIPLERI, SOFOR_DURUMLARI, YOGUNLUKLAR,
                     YONLER)
from .services.konum import KoordinatHatasi, koordinat_dogrula

ZORUNLU = "Bu alan zorunludur."


def _kirp(deger):
    if isinstance(deger, str):
        return deger.strip() or None
    return deger


class TemelForm(FlaskForm):
    class Meta:
        csrf = False


def Metin(etiket, uzunluk, zorunlu=True, alan=StringField, ek=(), **kw):
    ilk = DataRequired(ZORUNLU) if zorunlu else Optional()
    return alan(etiket, [ilk, Length(max=uzunluk, message=f"En fazla {uzunluk} karakter."), *ek], filters=[_kirp], **kw)


def Telefon(uzunluk, zorunlu=False):
    return Metin("Telefon", uzunluk, zorunlu,
                 ek=[Regexp(r"^[0-9+() ]{10,}$", message="Geçerli bir telefon numarası girin.")],
                 render_kw={"inputmode": "tel", "autocomplete": "tel", "placeholder": "05xx xxx xx xx"})


def Eposta(uzunluk):
    return Metin("E-posta", uzunluk, False, EmailField,
                 ek=[Regexp(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", message="Geçerli bir e-posta girin.")],
                 render_kw={"autocomplete": "email"})


def Sayi(etiket, en_cok, zorunlu=True):
    return IntegerField(etiket, [InputRequired(ZORUNLU) if zorunlu else Optional(),
                                 NumberRange(0, en_cok, f"0 ile {en_cok} arasında olmalı.")])


def Secim(etiket, secenekler, **kw):
    return SelectField(etiket, [DataRequired(ZORUNLU)], choices=[SelectChoice(s) for s in secenekler], **kw)


# ---- Halka açık

class BasvuruForm(TemelForm):
    ad_soyad = Metin("Ad Soyad", 120, render_kw={"autocomplete": "name"})
    telefon = Telefon(30)
    email = Eposta(150)
    basvuru_turu = SelectField("Başvuru Türü", [DataRequired("Başvuru türü seçin.")],
                               choices=[SelectChoice("", "Seçiniz"), *map(SelectChoice, BASVURU_TURLERI)])
    konu = Metin("Konu", 150)
    mesaj = Metin("Mesaj", 5000, alan=TextAreaField, render_kw={"rows": 6})


class KayipEsyaForm(TemelForm):
    ad_soyad = Metin("Ad Soyad", 100, render_kw={"autocomplete": "name"})
    telefon = Telefon(20, zorunlu=True)
    email = Eposta(120)
    esya_turu = Metin("Kaybolan eşya", 100, render_kw={"placeholder": "Örn: Siyah sırt çantası"})
    hat_bilgisi = Metin("Hat / araç", 100, False, render_kw={"placeholder": "Örn: 11A, saat 08.30 civarı"})
    kayip_tarihi = DateField("Kayıp tarihi", [Optional()])
    aciklama = Metin("Açıklama", 5000, alan=TextAreaField, render_kw={"rows": 5})


# ---- Admin

class HatForm(TemelForm):
    hat_kodu = Metin("Hat kodu", 20)
    hat_adi = Metin("Hat adı", 300)
    aktif = BooleanField("Aktif (sitede görünsün)", default=True)


class DurakForm(TemelForm):
    durak_kodu = Metin("Durak kodu", 20)
    durak_adi = Metin("Durak adı", 200)
    latitude = StringField("Enlem", [InputRequired(ZORUNLU)], render_kw={"inputmode": "decimal"})
    longitude = StringField("Boylam", [InputRequired(ZORUNLU)], render_kw={"inputmode": "decimal"})
    aktif = BooleanField("Aktif (sitede görünsün)", default=True)

    def validate_longitude(self, alan):
        try:
            self.konum = koordinat_dogrula(self.latitude.data, alan.data)
        except KoordinatHatasi as e:
            raise ValidationError(e.mesaj)

    def kaydet(self, durak):
        durak.durak_kodu, durak.durak_adi = self.durak_kodu.data, self.durak_adi.data
        durak.latitude, durak.longitude = self.konum
        durak.aktif = self.aktif.data


class AracForm(TemelForm):
    plaka = Metin("Plaka", 20)
    marka = Metin("Marka", 50)
    model = Metin("Model", 50)
    kapasite = Sayi("Kapasite", 400)
    kilometre = Sayi("Kilometre", 5_000_000)
    durum = Secim("Durum", ARAC_DURUMLARI, default="Garajda")
    yogunluk = Secim("Yoğunluk", YOGUNLUKLAR)
    kamera_yolu = Metin("Kamera görüntüsü adresi", 255, False,
                        ek=[Regexp(r"^(https?://|/)", message="http(s):// veya / ile başlamalı.")])


class SoforForm(TemelForm):
    ad = Metin("Ad", 50)
    soyad = Metin("Soyad", 50)
    telefon = Telefon(20)
    ehliyet_no = Metin("Ehliyet no", 50, False)
    durum = Secim("Durum", SOFOR_DURUMLARI)
    hat_id = SelectField("Atandığı hat", coerce=lambda v: int(v) if v not in (None, "", "None") else None)


class SeferForm(TemelForm):
    gun_tipi = Secim("Gün tipi", GUN_TIPLERI)
    yon = Secim("Yön", YONLER)
    saat = TimeField("Saat", [InputRequired("Geçerli bir saat girin.")])


class DuyuruForm(TemelForm):
    baslik = Metin("Başlık", 150)
    aciklama = Metin("Açıklama", 10000, alan=TextAreaField, render_kw={"rows": 7})
    gorsel = FileField("Görsel", render_kw={"accept": "image/png,image/jpeg,image/gif,image/webp"})
    video = FileField("Video", render_kw={"accept": "video/mp4,video/webm"})
    yayin_durumu = BooleanField("Yayında", default=True)


class BasvuruDurumForm(TemelForm):
    durum = Secim("Durum", BASVURU_DURUMLARI)
    admin_notu = Metin("Yönetici notu", 5000, False, TextAreaField, render_kw={"rows": 4})


class KayipDurumForm(TemelForm):
    durum = Secim("Durum", BASVURU_DURUMLARI)
