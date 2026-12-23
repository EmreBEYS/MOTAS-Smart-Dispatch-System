/* Leaflet + OpenStreetMap ortak harita yardımcıları */
const MALATYA = [38.3487, 38.3154];

function haritaKur(id, merkez = MALATYA, yakinlik = 13) {
    // preferCanvas: binlerce durak noktası akıcı çizilsin
    const harita = L.map(id, { preferCanvas: true }).setView(merkez, yakinlik);
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 19,
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> katkıcıları · Durak verisi: MOTAŞ'
    }).addTo(harita);
    return harita;
}

function veriOku(id) {
    return JSON.parse(document.getElementById(id).textContent);
}

/* Durak adları veritabanından gelir; HTML olarak değil metin olarak eklenir */
function durakBalonu(id, ad, ekler = []) {
    const kutu = document.createElement("div");
    const baglanti = document.createElement("a");
    baglanti.href = "/durak/" + id;
    baglanti.textContent = ad;
    baglanti.style.fontWeight = "700";
    kutu.append(baglanti);
    ekler.forEach(metin => {
        const satir = document.createElement("div");
        satir.textContent = metin;
        kutu.append(satir);
    });
    return kutu;
}

function durakNoktasi(lat, lon, renk = "#00406d", yaricap = 5) {
    return L.circleMarker([lat, lon], {
        radius: yaricap, color: "#ffffff", weight: 1.5, fillColor: renk, fillOpacity: 1
    });
}

/* Hat detay: her yön ayrı katman, sağ üstten açılıp kapanır */
function hatHaritasi(id, yonler) {
    const harita = haritaKur(id);
    const renkler = ["#00406d", "#c2410c"];
    const katmanlar = {};
    const tumNoktalar = [];

    yonler.forEach((yon, i) => {
        const renk = renkler[i % renkler.length];
        const katman = L.layerGroup().addTo(harita);
        if (yon.cizgi.length > 1) {
            L.polyline(yon.cizgi, {
                color: renk, weight: 5, opacity: 0.75, dashArray: yon.yaklasik ? "8 8" : null
            }).addTo(katman);
        }
        yon.duraklar.forEach(d => {
            durakNoktasi(d.lat, d.lon, renk)
                .bindPopup(() => durakBalonu(d.id, d.ad, [yon.baslik + " · " + d.sira + ". durak"]))
                .addTo(katman);
        });
        tumNoktalar.push(...yon.cizgi);
        katmanlar[yon.baslik] = katman;
    });

    if (yonler.length > 1) {
        L.control.layers(null, katmanlar, { collapsed: false }).addTo(harita);
    }
    const sigdir = () => {
        harita.invalidateSize();
        if (tumNoktalar.length) harita.fitBounds(tumNoktalar, { padding: [25, 25] });
    };
    sigdir();
    return sigdir;
}

/* Admin: haritaya tıklayınca veya işaretçi sürüklenince alanları doldurur */
function konumSecici(id, enlemAlani, boylamAlani) {
    const oku = alan => parseFloat(alan.value.trim().replace(",", "."));
    const gecerli = () => !isNaN(oku(enlemAlani)) && !isNaN(oku(boylamAlani));
    const harita = haritaKur(id);
    let isaretci = null;

    function yerlestir(lat, lon) {
        if (!isaretci) {
            isaretci = L.marker([lat, lon], { draggable: true }).addTo(harita);
            isaretci.on("dragend", () => yaz(isaretci.getLatLng()));
        }
        isaretci.setLatLng([lat, lon]);
    }

    function yaz(konum) {
        enlemAlani.value = konum.lat.toFixed(6);
        boylamAlani.value = konum.lng.toFixed(6);
        yerlestir(konum.lat, konum.lng);
    }

    function alanlardan() {
        if (!gecerli()) return;
        yerlestir(oku(enlemAlani), oku(boylamAlani));
        harita.setView(isaretci.getLatLng(), 17);
    }

    harita.on("click", e => yaz(e.latlng));
    enlemAlani.addEventListener("change", alanlardan);
    boylamAlani.addEventListener("change", alanlardan);
    alanlardan();
}

/* Yol tarifi: açık olan yolculuğu çizer; başka yolculuk açılınca harita değişir */
function rotaHaritasi(id, yolculuklar, secici) {
    const harita = haritaKur(id);
    const katman = L.layerGroup().addTo(harita);
    const renkler = ["#00406d", "#c2410c", "#2f6b2f"];

    function ciz(no) {
        katman.clearLayers();
        const sinir = [];
        let arac = 0;
        yolculuklar[no].forEach(b => {
            const cizgi = b.cizgi.filter(p => p[0] !== null);
            if (!cizgi.length) return;
            const yaya = b.tur === "yuru";
            const renk = yaya ? "#51606d" : renkler[arac++ % renkler.length];
            L.polyline(cizgi, { color: renk, weight: yaya ? 4 : 6, opacity: 0.85, dashArray: yaya ? "2 9" : null }).addTo(katman);
            if (!yaya) {
                [[cizgi[0], b.bas, "bin"], [cizgi[cizgi.length - 1], b.bit, "in"]].forEach(([p, ad, is]) => {
                    const metin = document.createElement("span");
                    metin.textContent = b.kod + " – " + is + ": " + ad;
                    durakNoktasi(p[0], p[1], renk, 8).bindPopup(metin).addTo(katman);
                });
            }
            sinir.push(...cizgi);
        });
        if (sinir.length) harita.fitBounds(sinir, { padding: [30, 30] });
    }

    const kutular = [...document.querySelectorAll(secici)];
    kutular.forEach(k => k.addEventListener("toggle", () => {
        if (!k.open) return;
        // name="yolculuk" desteklemeyen tarayıcılarda da tek yolculuk açık kalsın
        kutular.forEach(d => { if (d !== k) d.open = false; });
        ciz(Number(k.dataset.no));
    }));
    ciz(Number((kutular.find(k => k.open) || kutular[0]).dataset.no));
}
