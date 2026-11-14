import numpy as np
import time
from oceni import oceni

ALFABET = "ACDEFGHIKLMNPQRSTVWY"
G = 100

class Kandidat:
    def __init__(self, sekvenca, ocene):
        self.sekvenca = sekvenca
        self.ocene = ocene
        self.rang = 0
        self.razredjenost = 0.0

def dominira(a: Kandidat, b: Kandidat):
    # all gleda sve, a any gleda bar jedan
    return (
        all(x >= y for x, y in zip(a.ocene, b.ocene))
        and
        any(x > y for x, y in zip(a.ocene, b.ocene))
    )

# HIPERVOLUMEN (HV2D i HV3D)

def hv2d(tacke, ref):
    """Površina koju dominiraju tačke (x, y) u odnosu na ref; maksimizacija."""
    povrsina, najbolji_y = 0.0, ref[1]
    for x, y in sorted(tacke, reverse=True): # od najvećeg x
        if y > najbolji_y:
            povrsina += (x - ref[0]) * (y - najbolji_y)
            najbolji_y = y
    return povrsina

def hv3d(tacke, ref):
    """Zapremina koju dominiraju tačke (x, y, z) u odnosu na ref; maksimizacija."""
    tacke = sorted(tacke, key=lambda t: t[2], reverse=True) # po z opadajuće
    zapremina = 0.0
    for i, (_, _, z) in enumerate(tacke):
        sledeci_z = tacke[i + 1][2] if i + 1 < len(tacke) else ref[2]
        visina = z- sledeci_z
        if visina > 0:
        # sve tačke sa z >= trenutnog čine ovaj sloj
            sloj = [(x, y) for x, y, _ in tacke[: i + 1]]
            zapremina += hv2d(sloj, ref[:2]) * visina
    return zapremina

def normalizuj(tacke, lo, hi):
    """lo, hi: fiksne granice po kriterijumu, iste za sva pokretanja."""
    return [tuple((v- l) / (h- l) for v, l, h in zip(t, lo, hi)) for t in tacke]

def pareto_prvi(populacija):
    # imamo set da bismo pamtili kandidate koji dominiraju bez duplikata
    # npr. A dominira B i D takodje dominira B, pa da sprecimo [B, B],
    # zato imamo samo jedno B
    dominirani = set()
    for kandidat in populacija:
        for drugi in populacija:
            if kandidat == drugi:
                continue
            if dominira(drugi, kandidat):
                dominirani.add(kandidat)

    #dodajemo one koje niko drugi ne dominira u prvi pareto sloj
    prvi_sloj = []
    for kandidat in populacija:
        if kandidat not in dominirani:
            prvi_sloj.append(kandidat)
    return prvi_sloj

def pareto_rangiranje(populacija):
    preostali = populacija.copy()
    rang = 1

    while preostali:
        sloj = pareto_prvi(preostali)
        for kandidat in sloj:
            kandidat.rang = rang
        for kandidat in sloj:
            preostali.remove(kandidat)
        rang += 1

def izracunaj_razredjenost(sloj):
    for kandidat in sloj:
        kandidat.razredjenost = 0.0
    if len(sloj) <= 2:
        for kandidat in sloj:
            kandidat.razredjenost = float("inf")
        return
    for i in range(len(sloj[0].ocene)):
        sortirani = sorted(sloj, key=lambda k: k.ocene[i])
        minimum = sortirani[0].ocene[i]
        maksimum = sortirani[-1].ocene[i]
        raspon = maksimum - minimum
        if raspon == 0:
            continue
        sortirani[0].razredjenost = float("inf")
        sortirani[-1].razredjenost = float("inf")
        for j in range(1, len(sortirani) - 1):
            if sortirani[j].razredjenost == float("inf"):
                continue
            prethodni = sortirani[j - 1].ocene[i]
            sledeci = sortirani[j + 1].ocene[i]
            sortirani[j].razredjenost += (sledeci - prethodni) / raspon

def rangiraj_i_razredjenost(kandidati):
    pareto_rangiranje(kandidati)
    po_rangu = {}
    for k in kandidati:
        po_rangu.setdefault(k.rang, []).append(k)
    for sloj in po_rangu.values():
        izracunaj_razredjenost(sloj)

def mutiraj_pocetnu(sekvenca, k, rng, alfabet=ALFABET):
    br_promena = rng.integers(1, k + 1)  # 1..k
    return mutiraj_sekvencu(sekvenca, br_promena, alfabet, rng)

def mutiraj_poisson(sekvenca, lam, rng, alfabet=ALFABET):
    s = rng.poisson(lam)
    if s == 0:
        return sekvenca
    return mutiraj_sekvencu(sekvenca, s, alfabet, rng)

def mutiraj_sekvencu(sekvenca, k, alfabet, rng):
    sekvenca_list = list(sekvenca)
    pozicije = rng.choice(len(sekvenca_list), size=min(k, len(sekvenca_list)), replace=False)
    for pos in pozicije:
        trenutni = sekvenca_list[pos]
        opcije = [c for c in alfabet if c != trenutni]
        sekvenca_list[pos] = rng.choice(opcije)
    return "".join(sekvenca_list)

def ukrsti(roditelj1, roditelj2, rng):
    duzina = len(roditelj1)
    tacka = rng.integers(1, duzina)
    return roditelj1[:tacka] + roditelj2[tacka:]

def generisi_kandidata(populacija, lam, rng, alfabet=ALFABET):
    # dva razlicita roditelja, nezavisno i nasumicno iz populacije
    i, j = rng.choice(len(populacija), size=2, replace=False)
    dete = ukrsti(populacija[i].sekvenca, populacija[j].sekvenca, rng)
    return mutiraj_poisson(dete, lam, rng, alfabet)

def pocetna_populacija(pocetna, N, k, B, rng, evidencija, oceni_fn, alfabet=ALFABET):
    """Vraca (lista kandidata, broj potrosenih evaluacija)."""
    populacija = []
    potroseno = 0
    neuspesni = 0
    sekvence = [pocetna]
    while potroseno < B and len(populacija) < N:
        if sekvence:
            s = sekvence.pop()
        else:
            s = mutiraj_pocetnu(pocetna, k, rng, alfabet)
        if s in evidencija:
            neuspesni += 1
            if neuspesni >= G:
                break
            continue
        neuspesni = 0
        evidencija[s] = None
        ocene = oceni_fn(s)
        evidencija[s] = ocene
        potroseno += 1
        populacija.append(Kandidat(s, ocene))
    return populacija, potroseno
 
 
def azuriraj(populacija, arhiva, novi, N):
    # spajanje bez duplikata (po sekvenci)
    svi = {}
    for k in populacija + arhiva + novi:
        svi.setdefault(k.sekvenca, k)
    lista = list(svi.values())
    rangiraj_i_razredjenost(lista)
    nova_arhiva = [k for k in lista if k.rang == 1]
    # po rangu rastuce, unutar ranga po razredjenosti opadajuce
    sortirani = sorted(lista, key=lambda k: (k.rang, -k.razredjenost))
    return sortirani[:N], nova_arhiva
 
 
# GLAVNA PRETRAGA (jedna nit)
 
def pretraga_p1(pocetna, B, N, k, M, lam, seme, oceni_fn=oceni, alfabet=ALFABET):
    rng = np.random.default_rng(seme)  # jedan generator, jednom
    evidencija = {}
    t0 = time.perf_counter()
 
    populacija, potroseno = pocetna_populacija(pocetna, N, k, B, rng, evidencija, oceni_fn, alfabet)
    rangiraj_i_razredjenost(populacija)
    arhiva = [x for x in populacija if x.rang == 1]
 
    trajanja = []
    neuspesni = 0
    razlog = "budzet"
    iteracija = 0
    while True:
        if potroseno >= B:
            razlog = "budzet"
            break
        if len(populacija) < 2:
            razlog = "mala_populacija"
            break
        ti = time.perf_counter()
        novi = []
        while len(novi) < M and potroseno < B and neuspesni < G:
            s = generisi_kandidata(populacija, lam, rng, alfabet)
            if s in evidencija:
                neuspesni += 1
                continue
            neuspesni = 0
            evidencija[s] = None
            ocene = oceni_fn(s)
            evidencija[s] = ocene
            potroseno += 1
            novi.append(Kandidat(s, ocene))
        populacija, arhiva = azuriraj(populacija, arhiva, novi, N)
        trajanja.append(time.perf_counter() - ti)
        iteracija += 1
        if neuspesni >= G:
            razlog = "nema_novih"
            break
 
    ocene_arhive = [k.ocene for k in arhiva]
    if ocene_arhive:
        front = normalizuj(ocene_arhive, lo=(0, 0, 0), hi=(10, 10, 10))
        hv = hv3d(front, ref=(-0.1, -0.1, -0.1))
        rasponi = {
            "zaraznost": (min(o[0] for o in ocene_arhive), max(o[0] for o in ocene_arhive)),
            "virulentnost": (min(o[1] for o in ocene_arhive), max(o[1] for o in ocene_arhive)),
            "imunoevazivnost": (min(o[2] for o in ocene_arhive), max(o[2] for o in ocene_arhive)),
        }
    else:
        hv = 0.0
        rasponi = {"zaraznost": (0, 0), "virulentnost": (0, 0), "imunoevazivnost": (0, 0)}
    return {
        "arhiva": arhiva,
        "populacija": populacija,
        "evidencija": evidencija,
        "evaluacija": potroseno,
        "iteracija": iteracija,
        "razlog": razlog,
        "prosecno_trajanje_iteracije": sum(trajanja) / len(trajanja) if trajanja else 0.0,
        "ukupno_trajanje": time.perf_counter() - t0,
        "hipervolumen": hv,
        "rasponi": rasponi,
        "poslato": 0,
        "primljeno": 0,
        "iz_drugih_procesa": 0
    }
 
 
if __name__ == "__main__":
    pocetna = "TEIYQAGSTPCNGVEGFNCYFPLQSYGFQPTN"
    rez = pretraga_p1(pocetna, B=500, N=20, k=3, M=10, lam=2, seme=42)
    print("=== REZULTATI P1 ===")
    print("Razlog prekida:", rez["razlog"])
    print("Evaluacije:", rez["evaluacija"])
    print("Iteracije:", rez["iteracija"])
    print("Veličina arhive:", len(rez["arhiva"]))
    print("Ukupno vreme:", round(rez["ukupno_trajanje"], 4), "s")
    print("Prosečno vreme iteracije:", round(rez["prosecno_trajanje_iteracije"], 6), "s")
    print("Hipervolumen (HV):", round(rez["hipervolumen"], 6))
    print("Rasponi ocena:", rez["rasponi"])