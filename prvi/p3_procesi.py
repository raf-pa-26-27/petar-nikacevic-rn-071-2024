# p3_procesi.py
# Vise procesa (svaki sa sopstvenim nitima) sa razmenom kandidata porukama.
# Poruka: {"od": i, "kandidati": [(sekvenca, ocene, poreklo), ...]}
# poreklo = id procesa koji je sekvencu EVALUIRAO; -1 = pocetna sekvenca (poznata svima).
import time
import queue
import threading
import traceback
import multiprocessing as mp
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import numpy as np
 
from oceni import oceni
from p1_sekvencijalno import (
    ALFABET, G, Kandidat, generisi_kandidata, pareto_prvi,
    normalizuj, hv3d, pocetna_populacija,
)
from p2_niti import azuriraj_p2
 
POCETNA_OZNAKA = -1
 
 
def oceni_sporo(s):
    """oceni + 5 ms cekanja (~200 evaluacija/s po jezgru, kao u okvirnim ocekivanjima)."""
    time.sleep(0.005)
    return oceni(s)
 
 
def metrike_arhive(ocene_arhive):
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
    return hv, rasponi
 
 
# --- TOPOLOGIJE I LAMBDE ---
 
def susedi(topologija, i, P, rng, br_nasumicnih=1):
    if P == 1:
        return []
    if topologija == "prsten":
        return [(i + 1) % P]
    if topologija == "zvezda":
        return list(range(1, P)) if i == 0 else [0]
    if topologija == "svi":
        return [j for j in range(P) if j != i]
    if topologija == "nasumican":
        ostali = [j for j in range(P) if j != i]
        br = min(br_nasumicnih, len(ostali))
        return [int(x) for x in rng.choice(ostali, size=br, replace=False)]
    raise ValueError(f"Nepoznata topologija: {topologija}")
 
 
def raspodela_lambdi(P, lam_min, lam_max):
    """Linearno od oprezne (mala lambda) do siroke (velika lambda) pretrage."""
    return [float(x) for x in np.linspace(lam_min, lam_max, P)]
 
 
# --- LOKALNA PRETRAGA JEDNOG PROCESA (kao P2 + razmena) ---
 
def lokalna_pretraga(i, P, cfg, ulazni, gotovi):
    oceni_fn = cfg["oceni_fn"]
    B_lok = cfg["B"] // P
    N, k, M, T, E, K = cfg["N"], cfg["k"], cfg["M"], cfg["T"], cfg["E"], cfg["K"]
    lam = cfg["lambde"][i]
    topologija = cfg["topologija"]
 
    rng = np.random.default_rng([cfg["seme"], i])          # sopstveni tok
    rng_topo = np.random.default_rng([cfg["seme"], i, 1])  # za nasumicne susede
    evidencija = {}
    t0 = time.perf_counter()
    lock = threading.Lock()
 
    poslato_susedu = defaultdict(set)
    poslato = primljeno = iz_drugih = 0
 
    with ThreadPoolExecutor(max_workers=T) as pool_rang, \
         ThreadPoolExecutor(max_workers=T) as pool_radnici:
 
        populacija, potroseno = pocetna_populacija(
            cfg["pocetna"], N, k, B_lok, rng, evidencija, oceni_fn, ALFABET)
        for x in populacija:
            x.poreklo = POCETNA_OZNAKA if x.sekvenca == cfg["pocetna"] else i
        azuriraj_p2(populacija, [], [], N, pool_rang, T)
        arhiva = [x for x in populacija if x.rang == 1]
 
        if cfg.get("greska_u") == i:
            raise RuntimeError(f"Simulirana greska u procesu {i}")
 
        zapoceto_evaluacija = potroseno
        brojac_neuspesnih = 0
        razlog = "budzet"
        iteracija = 0
        trajanja = []
 
        def posalji(arhiva_):
            nonlocal poslato
            za_slanje = [a for a in arhiva_ if a.poreklo != POCETNA_OZNAKA]
            for nb in susedi(topologija, i, P, rng_topo, cfg["br_nasumicnih"]):
                if gotovi[nb].is_set():
                    continue
                # ne saljemo ono sto sused vec ima (poslato mu je, ili ga je on pronasao)
                nove = [a for a in za_slanje
                        if a.sekvenca not in poslato_susedu[nb] and a.poreklo != nb]
                nove.sort(key=lambda a: -a.razredjenost)   # najredje zastupljeni prvi
                izbor = nove[:K]
                if not izbor:
                    continue
                ulazni[nb].put({
                    "od": i,
                    "kandidati": [(a.sekvenca, tuple(a.ocene), a.poreklo) for a in izbor],
                })
                poslato_susedu[nb].update(a.sekvenca for a in izbor)
                poslato += len(izbor)
 
        while zapoceto_evaluacija < B_lok:
            if len(populacija) < 2:
                razlog = "mala_populacija"
                break
 
            ti = time.perf_counter()
            novi_kandidati_iteracije = []
            prikupljeno_u_iteraciji = 0
            kraj_zbog_g = False
 
            # PRIJEM: prazni ulazni red bez cekanja
            while True:
                try:
                    poruka = ulazni[i].get_nowait()
                except queue.Empty:
                    break
                for seq, ocene, por in poruka["kandidati"]:
                    primljeno += 1
                    poslato_susedu[poruka["od"]].add(seq)   # posiljalac vec ima
                    if seq in evidencija:
                        continue
                    evidencija[seq] = ocene
                    kand = Kandidat(seq, ocene)
                    kand.poreklo = por
                    novi_kandidati_iteracije.append(kand)
                    iz_drugih += 1
 
            def radnik():
                nonlocal zapoceto_evaluacija, brojac_neuspesnih
                nonlocal prikupljeno_u_iteraciji, kraj_zbog_g, razlog
                while True:
                    with lock:
                        if prikupljeno_u_iteraciji >= M or zapoceto_evaluacija >= B_lok or kraj_zbog_g:
                            return
                        while True:
                            s = generisi_kandidata(populacija, lam, rng, ALFABET)
                            if s in evidencija:
                                brojac_neuspesnih += 1
                                if brojac_neuspesnih >= G:
                                    kraj_zbog_g = True
                                    razlog = "nema_novih"
                                    return
                                continue
                            break
                        brojac_neuspesnih = 0
                        kand = Kandidat(s, None)
                        kand.poreklo = i
                        evidencija[s] = None
                        novi_kandidati_iteracije.append(kand)
                        zapoceto_evaluacija += 1
                        prikupljeno_u_iteraciji += 1
 
                    ocene = oceni_fn(kand.sekvenca)
 
                    with lock:
                        evidencija[kand.sekvenca] = ocene
                        kand.ocene = ocene
 
            futures = [pool_radnici.submit(radnik) for _ in range(T)]
            for f in futures:
                f.result()
 
            populacija, arhiva = azuriraj_p2(
                populacija, arhiva, novi_kandidati_iteracije, N, pool_rang, T)
 
            trajanja.append(time.perf_counter() - ti)
            iteracija += 1
 
            if kraj_zbog_g or zapoceto_evaluacija >= B_lok:
                break
 
            # SLANJE: posle svake E-te iteracije
            if iteracija % E == 0:
                posalji(arhiva)
 
    return {
        "id": i,
        "arhiva": [(a.sekvenca, tuple(a.ocene), a.poreklo) for a in arhiva],
        "velicina_arhive": len(arhiva),
        "iz_drugih_u_arhivi": sum(1 for a in arhiva if a.poreklo not in (i, POCETNA_OZNAKA)),
        "evaluacija": zapoceto_evaluacija,
        "iteracija": iteracija,
        "razlog": razlog,
        "lambda": lam,
        "ukupno_trajanje": time.perf_counter() - t0,
        "prosecno_trajanje_iteracije": sum(trajanja) / len(trajanja) if trajanja else 0.0,
        "poslato": poslato,                 # broj poslatih kandidata
        "primljeno": primljeno,             # broj primljenih kandidata (i poznatih)
        "iz_drugih_procesa": iz_drugih,     # primljeni koji su bili novi
    }
 
 
def radi_proces(i, P, cfg, ulazni, gotovi, rez_q):
    # Pisanje u tudje redove nikad ne sme da blokira izlaz ovog procesa
    for j in range(P):
        if j != i:
            ulazni[j].cancel_join_thread()
    try:
        rez = lokalna_pretraga(i, P, cfg, ulazni, gotovi)
        rez_q.put({"status": "ok", "id": i, "rez": rez})
    except Exception:
        rez_q.put({"status": "greska", "id": i, "poruka": traceback.format_exc()})
    finally:
        gotovi[i].set()
        try:
            while True:
                ulazni[i].get_nowait()
        except queue.Empty:
            pass
 
 
# --- GLAVNI PROCES ---
 
def spoji_arhive(rezultati):
    svi = {}
    for r in rezultati:
        for seq, oc, por in r["arhiva"]:
            if seq not in svi:                 # isti sekvenca iz vise arhiva: prvo poreklo ostaje
                kand = Kandidat(seq, tuple(oc))
                kand.poreklo = por
                kand.drzac = r["id"]           # proces u cijoj je arhivi tacka
                svi[seq] = kand
    return pareto_prvi(list(svi.values()))
 
 
def pretraga_p3(pocetna, B, N, k, M, lam, seme, P=4, T=1, E=1, K=5,
                topologija="prsten", lambde=None, br_nasumicnih=1,
                oceni_fn=oceni, max_cekanje=300.0, greska_u=None):
    assert B % P == 0, "Budzet mora biti deljiv brojem procesa"
    if lambde is None:
        lambde = [lam] * P
    assert len(lambde) == P
 
    ctx = mp.get_context("spawn")
    ulazni = [ctx.Queue() for _ in range(P)]
    gotovi = [ctx.Event() for _ in range(P)]
    rez_q = ctx.Queue()
 
    cfg = dict(pocetna=pocetna, B=B, N=N, k=k, M=M, seme=seme, T=T, E=E, K=K,
               topologija=topologija, lambde=lambde, br_nasumicnih=br_nasumicnih,
               oceni_fn=oceni_fn, greska_u=greska_u)
 
    t0 = time.perf_counter()
    procesi = [ctx.Process(target=radi_proces, args=(i, P, cfg, ulazni, gotovi, rez_q))
               for i in range(P)]
    for p in procesi:
        p.start()
 
    # Prikupljanje: ne ceka zauvek ako neki proces pukne
    poruke = {}
    rok = time.time() + max_cekanje
    while len(poruke) < P and time.time() < rok:
        try:
            m = rez_q.get(timeout=0.5)
            poruke[m["id"]] = m
        except queue.Empty:
            if not any(p.is_alive() for p in procesi):
                try:
                    while True:
                        m = rez_q.get(timeout=0.5)
                        poruke[m["id"]] = m
                except queue.Empty:
                    break
 
    for p in procesi:
        p.join(timeout=2)
        if p.is_alive():
            p.terminate()
            p.join()
 
    uspesni = sorted((m["rez"] for m in poruke.values() if m["status"] == "ok"),
                     key=lambda r: r["id"])
    for i in range(P):
        if i not in poruke:
            print(f"[P3] Proces {i} nije vratio rezultat (pao ili istekao rok).")
        elif poruke[i]["status"] == "greska":
            print(f"[P3] Proces {i} javio gresku:\n{poruke[i]['poruka']}")
 
    arhiva = spoji_arhive(uspesni)
    hv, rasponi = metrike_arhive([a.ocene for a in arhiva])
    iteracije_proc = [r["prosecno_trajanje_iteracije"] for r in uspesni if r["iteracija"]]
 
    return {
        "arhiva": arhiva,
        "evaluacija": sum(r["evaluacija"] for r in uspesni),
        "iteracija": sum(r["iteracija"] for r in uspesni),
        "razlog": [r["razlog"] for r in uspesni],
        "ukupno_trajanje": time.perf_counter() - t0,
        "trajanje_pretrage_max": max((r["ukupno_trajanje"] for r in uspesni), default=0.0),
        "prosecno_trajanje_iteracije": sum(iteracije_proc) / len(iteracije_proc) if iteracije_proc else 0.0,
        "hipervolumen": hv,
        "rasponi": rasponi,
        "velicina_arhive": len(arhiva),
        "poreklo_u_arhivi": dict(Counter(a.poreklo for a in arhiva)),
        "poslato": sum(r["poslato"] for r in uspesni),
        "primljeno": sum(r["primljeno"] for r in uspesni),
        "iz_drugih_procesa": sum(r["iz_drugih_procesa"] for r in uspesni),
        # tacke konacne arhive koje je proces dobio od drugog procesa
        "iz_drugih_u_arhivi": sum(1 for a in arhiva if a.poreklo not in (POCETNA_OZNAKA, a.drzac)),
        "po_procesima": uspesni,
    }
 
 
if __name__ == "__main__":
    mp.freeze_support()
    pocetna = "TEIYQAGSTPCNGVEGFNCYFPLQSYGFQPTN"
    r = pretraga_p3(pocetna, B=400, N=20, k=3, M=10, lam=2.5, seme=42, P=4, T=1, E=1, K=5,
                    topologija="prsten", lambde=raspodela_lambdi(4, 1, 4), oceni_fn=oceni_sporo)
    print(f"vreme {r['ukupno_trajanje']:.3f} s (pretraga {r['trajanje_pretrage_max']:.3f} s) | "
          f"HV {r['hipervolumen']:.6f} | arhiva {r['velicina_arhive']} | eval {r['evaluacija']}")
    print("poreklo tacaka u arhivi:", r["poreklo_u_arhivi"])
    for p in r["po_procesima"]:
        print(f"  proces {p['id']} lambda={p['lambda']:.1f} eval={p['evaluacija']} "
              f"poslato={p['poslato']} primljeno={p['primljeno']} "
              f"iz_drugih_u_arhivi={p['iz_drugih_u_arhivi']}")