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

function durakNoktasi(lat, lon, renk = "#138a52", yaricap = 5) {
    return L.circleMarker([lat, lon], {
        radius: yaricap, color: "#ffffff", weight: 1.5, fillColor: renk, fillOpacity: 1
    });
}

/* Hat detay: her yön ayrı katman, sağ üstten açılıp kapanır */
function hatHaritasi(id, yonler) {
    const harita = haritaKur(id);
    const renkler = ["#138a52", "#2563eb"];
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
