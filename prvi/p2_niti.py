import time
import threading
from concurrent.futures import ThreadPoolExecutor
import numpy as np
 
from oceni import oceni
from p1_sekvencijalno import (
    ALFABET,
    G,
    Kandidat,
    generisi_kandidata,
    dominira,
    izracunaj_razredjenost,
    normalizuj,
    hv3d,
    pocetna_populacija,
    pretraga_p1
)
 
# --- PARALELNO PARETO RANGIRANJE (zaseban thread pool, pravi se jednom) ---
 
def pareto_rangiranje_paralelno(populacija, pool, br_niti):
    """Rangiranje po slojevima; provera dominacije se deli u br_niti grupa
    (po jedan zadatak po niti, a ne po kandidatu) da bi overhead bio manji."""
    if not populacija:
        return
    preostali = list(populacija)
    rang = 1
 
    while preostali:
        trenutni = preostali
        n = len(trenutni)
        def proveri_grupu(idxs):
            return [
                (i, any(dominira(trenutni[j], trenutni[i]) for j in range(n) if j != i))
                for i in idxs
            ]
        grupe = [range(t, n, br_niti) for t in range(min(br_niti, n))]
        dominirani = [False] * n
        for rezultat in pool.map(proveri_grupu, grupe):
            for i, d in rezultat:
                dominirani[i] = d
        novi_preostali = []
        for idx, d in enumerate(dominirani):
            if d:
                novi_preostali.append(trenutni[idx])
            else:
                trenutni[idx].rang = rang
        preostali = novi_preostali
        rang += 1
 
 
def azuriraj_p2(populacija, arhiva, novi, N, pool_rang, br_niti):
    svi = {}
    for k in populacija + arhiva + novi:
        svi.setdefault(k.sekvenca, k)
    lista = list(svi.values())
    # 1. Paralelno Pareto rangiranje pomocu odvojenog thread pool-a
    pareto_rangiranje_paralelno(lista, pool_rang, br_niti)
    # 2. Racunanje razredjenosti po slojevima
    po_rangu = {}
    for k in lista:
        po_rangu.setdefault(k.rang, []).append(k)
    for sloj in po_rangu.values():
        izracunaj_razredjenost(sloj)
    nova_arhiva = [k for k in lista if k.rang == 1]
    sortirani = sorted(lista, key=lambda k: (k.rang, -k.razredjenost))
    return sortirani[:N], nova_arhiva
 
 
# --- PRETRAGA P2 ---
 
def pretraga_p2(pocetna, B, N, k, M, lam, seme, T=4, oceni_fn=oceni, alfabet=ALFABET):
    rng = np.random.default_rng(seme)
    evidencija = {}
    t0 = time.perf_counter()
    lock = threading.Lock()
    # Dva odvojena pool-a, pravljena jednom: jedan za rangiranje, jedan za radnike
    with ThreadPoolExecutor(max_workers=T) as pool_rang, \
         ThreadPoolExecutor(max_workers=T) as pool_radnici:
        # Pocetna populacija
        populacija, potroseno = pocetna_populacija(pocetna, N, k, B, rng, evidencija, oceni_fn, alfabet)
        azuriraj_p2(populacija, [], [], N, pool_rang, T)
        arhiva = [x for x in populacija if x.rang == 1]
        zapoceto_evaluacija = potroseno
        brojac_neuspesnih = 0
        razlog = "budzet"
        iteracija = 0
        trajanja = []
 
        while zapoceto_evaluacija < B:
            if len(populacija) < 2:
                razlog = "mala_populacija"
                break
            ti = time.perf_counter()
            novi_kandidati_iteracije = []
            prikupljeno_u_iteraciji = 0
            kraj_zbog_g = False
            def radnik():
                nonlocal zapoceto_evaluacija, brojac_neuspesnih, prikupljeno_u_iteraciji, kraj_zbog_g, razlog
                while True:
                    # 1. Sinhronizovana rezervacija sekvence
                    with lock:
                        if prikupljeno_u_iteraciji >= M or zapoceto_evaluacija >= B or kraj_zbog_g:
                            return
                        while True:
                            s = generisi_kandidata(populacija, lam, rng, alfabet)
                            if s in evidencija:
                                brojac_neuspesnih += 1
                                if brojac_neuspesnih >= G:
                                    kraj_zbog_g = True
                                    razlog = "nema_novih"
                                    return
                                continue
                            break
                        # Nadjena nova sekvenca: upis u evidenciju (None ocene)
                        # i odmah u listu kandidata iteracije
                        brojac_neuspesnih = 0
                        kand = Kandidat(s, None)
                        evidencija[s] = None
                        novi_kandidati_iteracije.append(kand)
                        zapoceto_evaluacija += 1
                        prikupljeno_u_iteraciji += 1
                    # 2. Evaluacija van katanca
                    ocene = oceni_fn(kand.sekvenca)
                    # 3. Dopisivanje ocena
                    with lock:
                        evidencija[kand.sekvenca] = ocene
                        kand.ocene = ocene
 
            # T radnika; nit koja zavrsi odmah nastavlja sa sledecim kandidatom
            futures = [pool_radnici.submit(radnik) for _ in range(T)]
            for f in futures:
                f.result()
            # Azuriranje populacije i arhive iz glavne niti, kad su sve niti gotove
            populacija, arhiva = azuriraj_p2(populacija, arhiva, novi_kandidati_iteracije, N, pool_rang, T)
            trajanja.append(time.perf_counter() - ti)
            iteracija += 1
            if kraj_zbog_g or zapoceto_evaluacija >= B:
                break
    ukupno_vreme = time.perf_counter() - t0
 
    # Metrike za izvestaj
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
        "evaluacija": zapoceto_evaluacija,
        "iteracija": iteracija,
        "razlog": razlog,
        "prosecno_trajanje_iteracije": sum(trajanja) / len(trajanja) if trajanja else 0.0,
        "ukupno_trajanje": ukupno_vreme,
        "hipervolumen": hv,
        "rasponi": rasponi,
        "poslato": 0,
        "primljeno": 0,
        "iz_drugih_procesa": 0
    }
 
 
if __name__ == "__main__":
    pocetna = "TEIYQAGSTPCNGVEGFNCYFPLQSYGFQPTN"
 
    print("=== P1 (Sekvencijalno 1x1) ===")
    p1 = pretraga_p1(pocetna, B=500, N=20, k=3, M=10, lam=2, seme=42)
    print(f"Vreme: {p1['ukupno_trajanje']:.4f} s | HV: {p1['hipervolumen']:.6f} | Evaluacije: {p1['evaluacija']}")
 
    print("\n=== P2 (T=1, mora da se poklopi sa P1) ===")
    p2_t1 = pretraga_p2(pocetna, B=500, N=20, k=3, M=10, lam=2, seme=42, T=1)
    print(f"Vreme: {p2_t1['ukupno_trajanje']:.4f} s | HV: {p2_t1['hipervolumen']:.6f} | Evaluacije: {p2_t1['evaluacija']}")
    print("Ista arhiva kao P1:",
          {k.sekvenca for k in p1["arhiva"]} == {k.sekvenca for k in p2_t1["arhiva"]})
 
    print("\n=== P2 (1x4 niti) ===")
    p2 = pretraga_p2(pocetna, B=500, N=20, k=3, M=10, lam=2, seme=42, T=4)
    print(f"Vreme: {p2['ukupno_trajanje']:.4f} s | HV: {p2['hipervolumen']:.6f} | Evaluacije: {p2['evaluacija']}")
 
    # Provera invarijanti
    assert p2["evaluacija"] <= 500
    assert all(v is not None for v in p2["evidencija"].values())
    assert len(p2["evidencija"]) == p2["evaluacija"]
    print("Invarijante OK")