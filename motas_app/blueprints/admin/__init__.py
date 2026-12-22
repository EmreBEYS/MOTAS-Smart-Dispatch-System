from flask import Blueprint, g

from ...yetki import panel_gerekli

bp = Blueprint("admin", __name__)


@bp.before_request
@panel_gerekli
def panel_denetimi():
    """Tüm admin rotaları panel yetkisi ister; değişiklikler denetim kaydına yazılır."""
    g.denetle = True


from . import araclar, basvurular, dashboard, duraklar, duyurular, hatlar, kullanicilar, seferler, soforler  # noqa: E402,F401
