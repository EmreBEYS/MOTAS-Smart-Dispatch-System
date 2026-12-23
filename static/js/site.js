/* Site geneli etkileşimler: menü, sekmeler, süzgeç, arama önerileri, onay */
"use strict";

const TR_SADE = { "ç": "c", "ğ": "g", "ı": "i", "ö": "o", "ş": "s", "ü": "u", "â": "a", "î": "i", "û": "u" };

/* Sunucudaki metin.sade ile aynı kural: "İNÖNÜ" ve "inonu" eşleşir */
function sade(metin) {
    return metin.toLocaleLowerCase("tr").replace(/[çğıöşüâîû]/g, h => TR_SADE[h]).replace(/[^\p{L}\p{N}]+/gu, " ").trim();
}

/* Mobil menü */
document.querySelectorAll("[data-menu]").forEach(dugme => {
    const menu = document.getElementById(dugme.getAttribute("aria-controls"));
    const ayarla = acik => {
        menu.classList.toggle("acik", acik);
        dugme.setAttribute("aria-expanded", acik);
    };
    dugme.addEventListener("click", () => ayarla(!menu.classList.contains("acik")));
    document.addEventListener("keydown", e => { if (e.key === "Escape") ayarla(false); });
});

/* Silme gibi işlemlerde onay */
document.addEventListener("submit", e => {
    const soru = e.target.dataset.onay;
    if (soru && !confirm(soru)) e.preventDefault();
});

/* Erişilebilir sekmeler */
document.querySelectorAll("[role=tablist]").forEach(liste => {
    const sekmeler = [...liste.querySelectorAll("[role=tab]")];
    const sec = secilen => sekmeler.forEach(s => {
        const acik = s === secilen;
        s.setAttribute("aria-selected", acik);
        s.tabIndex = acik ? 0 : -1;
        document.getElementById(s.getAttribute("aria-controls")).hidden = !acik;
    });
    sekmeler.forEach((s, i) => {
        s.addEventListener("click", () => sec(s));
        s.addEventListener("keydown", e => {
            const yon = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
            if (!yon) return;
            const hedef = sekmeler[(i + yon + sekmeler.length) % sekmeler.length];
            sec(hedef);
            hedef.focus();
        });
    });
});

/* Gün tipi seçimi */
document.querySelectorAll("[data-gunler]").forEach(grup => {
    const cipler = [...grup.querySelectorAll("[data-gun]")];
    cipler.forEach(c => c.addEventListener("click", () => cipler.forEach(d => {
        d.setAttribute("aria-pressed", d === c);
        document.getElementById(d.dataset.gun).hidden = d !== c;
    })));
});

/* Sayfa içi liste süzgeci */
document.querySelectorAll("[data-suz]").forEach(kutu => {
    const ogeler = [...document.querySelectorAll(kutu.dataset.suz + " [data-ara]")].map(el => [el, sade(el.dataset.ara)]);
    const girdi = kutu.querySelector("input");
    const sayac = kutu.querySelector("[data-sayac]");
    const bos = document.querySelector("[data-bos]");
    const cipler = [...kutu.querySelectorAll("[data-deger]")];

    function suz() {
        const kelimeler = sade(girdi.value).split(" ").filter(Boolean);
        const etiket = cipler.find(c => c.getAttribute("aria-pressed") === "true")?.dataset.deger;
        if (etiket) kelimeler.push(etiket);
        let sayi = 0;
        ogeler.forEach(([el, metin]) => {
            const uygun = kelimeler.every(k => metin.includes(k));
            el.hidden = !uygun;
            sayi += uygun;
        });
        if (sayac) sayac.textContent = kelimeler.length ? sayi + " sonuç" : "";
        if (bos) bos.hidden = sayi > 0;
    }

    girdi.addEventListener("input", suz);
    cipler.forEach(c => {
        // Karşılığı olmayan süzgeç hiç gösterilmez
        c.hidden = !ogeler.some(([, metin]) => metin.includes(c.dataset.deger));
        c.addEventListener("click", () => {
            const acik = c.getAttribute("aria-pressed") === "true";
            cipler.forEach(d => d.setAttribute("aria-pressed", d === c && !acik));
            suz();
        });
    });
    suz();
});

/* Kalkış ve varışı değiştir */
document.querySelectorAll("[data-degistir]").forEach(dugme => dugme.addEventListener("click", () => {
    const [a, b] = dugme.form.querySelectorAll("[data-oneri]");
    [a.value, b.value] = [b.value, a.value];
}));

/* Ana sayfa videosu: hareketi azalt veya veri tasarrufu seçiliyse yalnızca kapak görseli */
document.querySelectorAll("[data-giris-video]").forEach(video => {
    const dugme = document.querySelector("[data-video-dugme]");
    if (matchMedia("(prefers-reduced-motion: reduce)").matches || navigator.connection?.saveData) {
        video.removeAttribute("autoplay");
        video.pause();
        video.replaceChildren();
        video.load();
        return;
    }
    dugme.hidden = false;
    const goster = () => {
        dugme.querySelector("[data-duraklat]").hidden = video.paused;
        dugme.querySelector("[data-oynat]").hidden = !video.paused;
    };
    dugme.addEventListener("click", () => video.paused ? video.play() : video.pause());
    ["play", "pause"].forEach(olay => video.addEventListener(olay, goster));
    goster();
});

/* Hava durumu; alınamazsa alan gizli kalır */
document.querySelectorAll("[data-hava]").forEach(async kutu => {
    try {
        const yanit = await fetch("/api/hava");
        if (!yanit.ok) return;
        const veri = await yanit.json();
        kutu.querySelector("[data-derece]").textContent = String(veri.derece).replace(".", ",") + "°C";
        kutu.querySelector("[data-aciklama]").textContent = veri.aciklama;
        kutu.querySelector(`[data-simge="${veri.simge}"]`).hidden = false;
        kutu.hidden = false;
    } catch { /* bağlantı yok: sessizce geç */ }
});

/* Arama önerileri. data-oneri="durak": seçilen ad alana yazılır; "git": sayfaya gidilir */
let oneriNo = 0;
document.querySelectorAll("[data-oneri]").forEach(girdi => {
    const git = girdi.dataset.oneri === "git";
    const kutu = document.createElement("div");
    kutu.className = "oneriler";
    kutu.id = "oneri" + (++oneriNo);
    kutu.setAttribute("role", "listbox");
    kutu.hidden = true;
    girdi.parentElement.append(kutu);
    Object.entries({ role: "combobox", "aria-autocomplete": "list", "aria-expanded": "false", "aria-controls": kutu.id })
        .forEach(([ad, deger]) => girdi.setAttribute(ad, deger));

    let secili = -1, zamanlayici = 0, istek = null;

    function kapat() {
        istek?.abort();
        clearTimeout(zamanlayici);
        kutu.hidden = true;
        secili = -1;
        girdi.setAttribute("aria-expanded", "false");
        girdi.removeAttribute("aria-activedescendant");
    }

    function uygula(oge) {
        if (git) {
            location.href = oge.dataset.adres;
        } else {
            girdi.value = oge.dataset.ad;
            kapat();
        }
    }

    function satir(ad, adres, kod) {
        const oge = document.createElement("div");
        oge.setAttribute("role", "option");
        oge.setAttribute("aria-selected", "false");
        oge.id = kutu.id + "-" + kutu.childElementCount;
        oge.dataset.ad = ad;
        oge.dataset.adres = adres;
        if (kod) {
            const rozet = document.createElement("span");
            rozet.className = "hat-kodu mini";
            rozet.textContent = kod;
            oge.append(rozet);
        }
        oge.append(ad);
        oge.addEventListener("mousedown", e => { e.preventDefault(); uygula(oge); });
        kutu.append(oge);
    }

    async function getir() {
        istek?.abort();
        istek = new AbortController();
        try {
            const yanit = await fetch("/api/ara?" + new URLSearchParams({ q: girdi.value, tur: git ? "" : "durak" }), { signal: istek.signal });
            if (!yanit.ok) return;
            const veri = await yanit.json();
            kapat();
            kutu.replaceChildren();
            veri.hatlar.forEach(h => satir(h.ad, "/hat-detay/" + h.id, h.kod));
            veri.duraklar.forEach(d => satir(d.ad, "/durak/" + d.id));
            kutu.hidden = !kutu.childElementCount || document.activeElement !== girdi;
            girdi.setAttribute("aria-expanded", !kutu.hidden);
        } catch (hata) {
            if (hata.name !== "AbortError") kapat();
        }
    }

    girdi.addEventListener("input", () => {
        clearTimeout(zamanlayici);
        if (girdi.value.trim().length < (git ? 1 : 2)) return kapat();
        zamanlayici = setTimeout(getir, 180);
    });
    girdi.addEventListener("blur", kapat);
    girdi.addEventListener("keydown", e => {
        if (e.key === "Escape") return kapat();
        if (kutu.hidden) return;
        const ogeler = [...kutu.children];
        if (e.key === "ArrowDown" || e.key === "ArrowUp") {
            e.preventDefault();
            secili = (secili + (e.key === "ArrowDown" ? 1 : -1) + ogeler.length) % ogeler.length;
            ogeler.forEach((o, i) => o.setAttribute("aria-selected", i === secili));
            girdi.setAttribute("aria-activedescendant", ogeler[secili].id);
        } else if (e.key === "Enter" && secili >= 0) {
            e.preventDefault();
            uygula(ogeler[secili]);
        }
    });
});

/* "Konumumdan başla": konum yalnızca en yakın durağı bulmak için POST ile gönderilir,
   adrese durak adı yazılır */
document.querySelectorAll("[data-konumdan]").forEach(dugme => {
    const form = dugme.form;
    const durum = form.querySelector("[data-konum-durum]");
    const yaz = metin => { durum.textContent = metin; durum.hidden = false; };
    dugme.addEventListener("click", () => {
        if (!navigator.geolocation) return yaz("Tarayıcın konum paylaşımını desteklemiyor.");
        dugme.disabled = true;
        yaz("Konumun alınıyor…");
        navigator.geolocation.getCurrentPosition(async k => {
            try {
                const yanit = await fetch("/api/yakin-duraklar", {
                    method: "POST",
                    headers: { "Content-Type": "application/json", "X-CSRFToken": document.querySelector("meta[name=csrf-token]").content },
                    body: JSON.stringify({ lat: k.coords.latitude, lon: k.coords.longitude })
                });
                const veri = await yanit.json();
                if (!yanit.ok) throw new Error(veri.hata);
                form.elements.nereden.value = veri[0].ad + " (" + veri[0].kod + ")";
                yaz("En yakın durak: " + veri[0].ad + ", " + veri[0].mesafe + " m");
            } catch (hata) {
                yaz(hata.message || "En yakın durak bulunamadı.");
            }
            dugme.disabled = false;
        }, () => {
            yaz("Konum alınamadı. Tarayıcıdan izin verip tekrar dene.");
            dugme.disabled = false;
        }, { enableHighAccuracy: true, timeout: 10000 });
    });
});
