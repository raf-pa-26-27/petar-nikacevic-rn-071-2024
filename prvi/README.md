# Pareto pretraga sekvenci

Tri verzije pretrage: jedna nit, više niti i više procesa koji razmenjuju kandidate.

## Pokretanje

Pokrenuti iz foldera `prvi/`. Potrebno je Python 3.10.5 i numpy 1.22.4.


## Fajlovi

- `p1_sekvencijalno.py`: pretraga u jednoj niti.
- `p2_niti.py`: više niti za jednu iteraciju, paralelno Pareto rangiranje.
- `p3_procesi.py`: više procesa koji šalju kandidate jedni drugima.
- `oceni.py` i JSON fajlovi: evaluator iz postavke, nije menjan.

## Kako radi pretraga

Sekvenca ima 32 karaktera. Početna populacija je početna sekvenca i N-1 mutanata. Novi kandidat nastaje ukrštanjem dva roditelja i mutacijom. Broj izmena prati Poisson raspodelu sa parametrom lambda.

Kandidati se rangiraju po Pareto slojevima, a unutar sloja po razređenosti. Pretraga staje kad se potroši budžet B ili kad G = 100 pokušaja zaredom daje već viđene sekvence.

## Razmena kandidata (P3)

- Svaki proces ima svoju populaciju i arhivu. Procesi komuniciraju preko `multiprocessing.Queue`.
- Poruka sadrži listu trojki (sekvenca, ocene, poreklo). Poreklo je id procesa koji je sekvencu ocenio, a -1 znači početna sekvenca.
- Proces šalje najviše K kandidata iz arhive, prvo one sa najvećom razređenošću. Ne šalje ono što primalac već ima.
- Šalje se posle svake E-te završene iteracije.
- Topologija može biti prsten, zvezda, svi-svima ili nasumičan sused.
- Prijem je na početku iteracije i ne čeka. Poznate sekvence se odbacuju. Primljeni kandidati ne troše budžet i ne menjaju brojač G.
- Kad proces dostigne G, završava. Ostali mu više ne šalju poruke, a poruke koje su već stigle se odbacuju.
- Glavni proces skuplja arhive (čeka najviše 300 s), uklanja duplikate i dominirane tačke. Ako neki proces padne, ostali rezultati se svejedno koriste.

## Parametri

B = 2000, N = 20, k = 3, M = 10, G = 100, K = 5, P = 4, T = 4 (samo P2).

Evaluator je `oceni` sa dodatnih 5 ms čekanja (`oceni_sporo`), isti za sva pokretanja. Semena su 42, 7 i 2024. f1 je zaraznost, f2 virulentnost, f3 imunoevazivnost.

| Run | Procesi x niti | Topologija | Lambda | E |
|---|---|---|---|---|
| P1 | 1 x 1 | - | 2 | - |
| P2 | 1 x 4 | - | 2 | - |
| P3 | 4 x 1 | prsten | 2, 2, 2, 2 | 1 |
| P4 | 4 x 1 | prsten | 1, 2, 3, 4 | 1 |
| P5 | 4 x 1 | zvezda | 1, 2, 3, 4 | 1 |
| P6 | 4 x 1 | prsten | 1, 2, 3, 4 | 3 |

## Poređenje

Prosek po semenima. Vreme je ukupno trajanje pretrage, a HV je hipervolumen arhive.

| Run | Vreme [s] | Arhiva | Iz drugih procesa | HV 42 / 7 / 2024 | HV prosek |
|---|---|---|---|---|---|
| P1 | 28.1 | 2.0 | - | 0.2200 / 0.3870 / 0.3418 | 0.3163 |
| P2 | 9.8 | 2.0 | - | 0.2200 / 0.3870 / 0.3418 | 0.3163 |
| P3 | 8.1 | 3.0 | 2.3 | 0.2180 / 0.2160 / 0.2200 | 0.2180 |
| P4 | 8.3 | 4.3 | 1.7 | 0.2501 / 0.0894 / 0.2200 | 0.1865 |
| P5 | 8.0 | 5.0 | 2.7 | 0.1992 / 0.1122 / 0.2200 | 0.1772 |
| P6 | 8.2 | 4.0 | 1.3 | 0.3088 / 0.1260 / 0.2802 | 0.2383 |

## Zaključci

- P2 daje isti rezultat kao P1: ista arhiva i isti HV. Brži je oko 2,9 puta, ali samo zato što evaluator čeka. Sa čistim `oceni` ubrzanja nema.
- P3 ima niži HV od P2 (0,218 prema 0,316). Moguće je da svaki proces dobija samo 500 evaluacija, ali to nisam proverio.
- P4 (različite lambda) je malo lošiji od P3 (0,187 prema 0,218). Razlika je manja od razlike između dva pokretanja istog semena.
- P5 (zvezda) i P4 (prsten) su skoro isti (0,177 prema 0,187). Centar zvezde šalje mnogo više kandidata od ostalih procesa.
- P6 (E = 3) šalje oko 22% manje kandidata nego P4 i ima viši HV (0,238 prema 0,187). Varijansa je velika, pa ovo nije pouzdano.
- Isto seme u dva pokretanja daje različite rezultate (P4, seme 42: HV 0,166 pa 0,250). Redosled poruka zavisi od vremena, pa P3 do P6 nisu ponovljivi. Tri semena nisu dovoljna za siguran zaključak o razmeni.

## Provere

- P2: budžet nije prekoračen, nema duplikata u evidenciji, sve ocene su upisane.
- P2 sa T = 1 daje istu arhivu kao P1 za isto seme.
- P3 se pokreće i završava, i kad neki proces završi pre ostalih.

## Hardver

Procesor AMD Ryzen 7 PRO 4750U (8 jezgara, 16 niti), Windows 11 Pro, Python 3.10.5, numpy 1.22.4.

## Rezultati po pokretanjima
# Rezultati pokretanja P1-P6

| Pokretanje | Konfiguracija |
|---|---|
| P1 | 1x1, sekvencijalno |
| P2 | 1x4, niti |
| P3 | 4x1, prsten, iste lambde (2), E=1, K=5 |
| P4 | 4x1, prsten, razlicite lambde (1-4), E=1, K=5 |
| P5 | 4x1, zvezda, razlicite lambde (1-4), E=1, K=5 |
| P6 | 4x1, prsten, razlicite lambde (1-4), E=3, K=5 |

| Pokretanje | Ukupno vreme [s] | Prosek iteracije [s] | Evaluacije | Velicina arhive | Iz drugih u arhivi | HV 42 / 7 / 2024 | HV prosek |
|---|---|---|---|---|---|---|---|
| P1 | 28.06 | 0.1404 | 2000 | 2.0 | 0.0 | 0.2200 / 0.3870 / 0.3418 | 0.3163 |
| P2 | 9.80 | 0.0482 | 2000 | 2.0 | 0.0 | 0.2200 / 0.3870 / 0.3418 | 0.3163 |
| P3 | 8.12 | 0.1381 | 2000 | 3.0 | 2.3 | 0.2180 / 0.2160 / 0.2200 | 0.2180 |
| P4 | 8.25 | 0.1391 | 2000 | 4.3 | 1.7 | 0.2501 / 0.0894 / 0.2200 | 0.1865 |
| P5 | 7.95 | 0.1368 | 2000 | 5.0 | 2.7 | 0.1992 / 0.1122 / 0.2200 | 0.1772 |
| P6 | 8.18 | 0.1380 | 2000 | 4.0 | 1.3 | 0.3088 / 0.1260 / 0.2802 | 0.2383 |

## P1, seme 42
- Ukupno vreme: 29.670 s
- Prosek iteracije: 0.1485 s
- Evaluacije: 2000
- Poslato / primljeno: 0 / 0
- Iz drugih u arhivi: 0
- Velicina arhive: 1
- HV: 0.220000
- Rasponi: zaraznost 4.50-4.50, virulentnost 9.00-9.00, imunoevazivnost 3.00-3.00

Konacna arhiva (sekvenca, f1, f2, f3):
- TEIYQAGSKPCNGVEGFNCYFPLQSYGFQPTN, 4.50, 9.00, 3.00

## P1, seme 7
- Ukupno vreme: 27.275 s
- Prosek iteracije: 0.1365 s
- Evaluacije: 2000
- Poslato / primljeno: 0 / 0
- Iz drugih u arhivi: 0
- Velicina arhive: 2
- HV: 0.387000
- Rasponi: zaraznost 4.50-7.50, virulentnost 3.00-9.00, imunoevazivnost 3.00-6.50

Konacna arhiva (sekvenca, f1, f2, f3):
- TEIYQAGSTPCNGVAGFNCYHPLQSYGFQPTY, 7.50, 3.00, 6.50
- TEIYQAGSKPCNGVEGFNCYFPLQSYGFQPTN, 4.50, 9.00, 3.00

## P1, seme 2024
- Ukupno vreme: 27.228 s
- Prosek iteracije: 0.1363 s
- Evaluacije: 2000
- Poslato / primljeno: 0 / 0
- Iz drugih u arhivi: 0
- Velicina arhive: 3
- HV: 0.341780
- Rasponi: zaraznost 2.00-7.50, virulentnost 3.00-7.63, imunoevazivnost 2.53-6.50

Konacna arhiva (sekvenca, f1, f2, f3):
- TEIYQAGSTPCNGVAGFNCYHPLQSYGFQPTY, 7.50, 3.00, 6.50
- TEIYQAGSRPCNGVEGFNCYFPLQSYGFQPTN, 3.77, 7.63, 2.53
- TEIYQAGSTPCNGVKGFNCYFPLQSYGFQPTY, 2.00, 5.00, 4.00

## P2, seme 42
- Ukupno vreme: 10.655 s
- Prosek iteracije: 0.0526 s
- Evaluacije: 2000
- Poslato / primljeno: 0 / 0
- Iz drugih u arhivi: 0
- Velicina arhive: 1
- HV: 0.220000
- Rasponi: zaraznost 4.50-4.50, virulentnost 9.00-9.00, imunoevazivnost 3.00-3.00

Konacna arhiva (sekvenca, f1, f2, f3):
- TEIYQAGSKPCNGVEGFNCYFPLQSYGFQPTN, 4.50, 9.00, 3.00

## P2, seme 7
- Ukupno vreme: 9.281 s
- Prosek iteracije: 0.0455 s
- Evaluacije: 2000
- Poslato / primljeno: 0 / 0
- Iz drugih u arhivi: 0
- Velicina arhive: 2
- HV: 0.387000
- Rasponi: zaraznost 4.50-7.50, virulentnost 3.00-9.00, imunoevazivnost 3.00-6.50

Konacna arhiva (sekvenca, f1, f2, f3):
- TEIYQAGSTPCNGVAGFNCYHPLQSYGFQPTY, 7.50, 3.00, 6.50
- TEIYQAGSKPCNGVEGFNCYFPLQSYGFQPTN, 4.50, 9.00, 3.00

## P2, seme 2024
- Ukupno vreme: 9.478 s
- Prosek iteracije: 0.0464 s
- Evaluacije: 2000
- Poslato / primljeno: 0 / 0
- Iz drugih u arhivi: 0
- Velicina arhive: 3
- HV: 0.341780
- Rasponi: zaraznost 2.00-7.50, virulentnost 3.00-7.63, imunoevazivnost 2.53-6.50

Konacna arhiva (sekvenca, f1, f2, f3):
- TEIYQAGSTPCNGVAGFNCYHPLQSYGFQPTY, 7.50, 3.00, 6.50
- TEIYQAGSRPCNGVEGFNCYFPLQSYGFQPTN, 3.77, 7.63, 2.53
- TEIYQAGSTPCNGVKGFNCYFPLQSYGFQPTY, 2.00, 5.00, 4.00

## P3, seme 42
- Ukupno vreme: 8.272 s
- Prosek iteracije: 0.1372 s
- Evaluacije: 2000
- Poslato / primljeno: 106 / 106
- Iz drugih u arhivi: 3
- Velicina arhive: 4
- HV: 0.217955
- Rasponi: zaraznost 2.00-4.99, virulentnost 1.17-7.63, imunoevazivnost 2.53-4.73

| Proces | Lambda | Evaluacije | Poslato | Primljeno | Iz drugih u arhivi | Ukupno vreme [s] |
|---|---|---|---|---|---|---|
| 0 | 2.00 | 500 | 31 | 25 | 3 | 6.831 |
| 1 | 2.00 | 500 | 28 | 31 | 1 | 6.878 |
| 2 | 2.00 | 500 | 22 | 28 | 4 | 6.830 |
| 3 | 2.00 | 500 | 25 | 22 | 3 | 6.854 |

Konacna arhiva (sekvenca, f1, f2, f3):
- TEIYQAGSTPCNGVKGFNCYHPLQSYGFQPTY, 4.99, 2.63, 4.59
- EEIYQAGSTPCNGVIGPNCYHPLQSYGFQPTF, 4.81, 1.17, 4.73
- TEIYQAGSRPCNGVEGFNCYFPLQSYGFQPTN, 3.77, 7.63, 2.53
- TEIYQAGSTPCNGVKGFNCYFPLQSYGFQPTY, 2.00, 5.00, 4.00

## P3, seme 7
- Ukupno vreme: 7.955 s
- Prosek iteracije: 0.1364 s
- Evaluacije: 2000
- Poslato / primljeno: 60 / 59
- Iz drugih u arhivi: 3
- Velicina arhive: 4
- HV: 0.215978
- Rasponi: zaraznost 2.00-5.73, virulentnost 2.35-6.85, imunoevazivnost 2.24-4.99

| Proces | Lambda | Evaluacije | Poslato | Primljeno | Iz drugih u arhivi | Ukupno vreme [s] |
|---|---|---|---|---|---|---|
| 0 | 2.00 | 500 | 16 | 13 | 3 | 6.778 |
| 1 | 2.00 | 500 | 17 | 16 | 3 | 6.825 |
| 2 | 2.00 | 500 | 13 | 17 | 2 | 6.762 |
| 3 | 2.00 | 500 | 14 | 13 | 1 | 6.864 |

Konacna arhiva (sekvenca, f1, f2, f3):
- TEIYQAGSTPCNGVAGFNCYHPLQSYGFQPLY, 5.73, 2.35, 4.99
- TEIYQAGSTPCNGVEGFNCYHPLQSYGFQPTY, 5.01, 2.69, 4.34
- TEIYQAGSQPCNGVEGFNCYFPLQSYGFQPTN, 3.29, 6.85, 2.24
- TEIYQAGSTPCNGVKGFNCYFPLQSYGFQPTY, 2.00, 5.00, 4.00

## P3, seme 2024
- Ukupno vreme: 8.142 s
- Prosek iteracije: 0.1407 s
- Evaluacije: 2000
- Poslato / primljeno: 14 / 14
- Iz drugih u arhivi: 1
- Velicina arhive: 1
- HV: 0.220000
- Rasponi: zaraznost 4.50-4.50, virulentnost 9.00-9.00, imunoevazivnost 3.00-3.00

| Proces | Lambda | Evaluacije | Poslato | Primljeno | Iz drugih u arhivi | Ukupno vreme [s] |
|---|---|---|---|---|---|---|
| 0 | 2.00 | 500 | 6 | 4 | 1 | 6.969 |
| 1 | 2.00 | 500 | 1 | 6 | 0 | 7.005 |
| 2 | 2.00 | 500 | 3 | 1 | 1 | 7.075 |
| 3 | 2.00 | 500 | 4 | 3 | 1 | 7.016 |

Konacna arhiva (sekvenca, f1, f2, f3):
- TEIYQAGSKPCNGVEGFNCYFPLQSYGFQPTN, 4.50, 9.00, 3.00

## P4, seme 42
- Ukupno vreme: 8.297 s
- Prosek iteracije: 0.1399 s
- Evaluacije: 2000
- Poslato / primljeno: 81 / 81
- Iz drugih u arhivi: 1
- Velicina arhive: 5
- HV: 0.250068
- Rasponi: zaraznost 2.00-5.96, virulentnost 2.46-7.63, imunoevazivnost 2.53-5.19

| Proces | Lambda | Evaluacije | Poslato | Primljeno | Iz drugih u arhivi | Ukupno vreme [s] |
|---|---|---|---|---|---|---|
| 0 | 1.00 | 500 | 25 | 12 | 1 | 6.958 |
| 1 | 2.00 | 500 | 26 | 25 | 4 | 6.952 |
| 2 | 3.00 | 500 | 18 | 26 | 5 | 6.983 |
| 3 | 4.00 | 500 | 12 | 18 | 5 | 6.985 |

Konacna arhiva (sekvenca, f1, f2, f3):
- TEIYQAGSTPCNGVLGFNCYHPLQSYGFQPTY, 5.96, 2.46, 5.19
- TEIYQAGSTPCNGVEGFNCYHPLQSYGFQPTY, 5.01, 2.69, 4.34
- TEIYQAGSTPCNGVKGFNCYHPLQSYGFQPTY, 4.99, 2.63, 4.59
- TEIYQAGSRPCNGVEGFNCYFPLQSYGFQPTN, 3.77, 7.63, 2.53
- TEIYQAGSTPCNGVKGFNCYFPLQSYGFQPTY, 2.00, 5.00, 4.00

## P4, seme 7
- Ukupno vreme: 8.104 s
- Prosek iteracije: 0.1368 s
- Evaluacije: 2000
- Poslato / primljeno: 67 / 65
- Iz drugih u arhivi: 3
- Velicina arhive: 7
- HV: 0.089449
- Rasponi: zaraznost 1.72-3.11, virulentnost 1.93-5.12, imunoevazivnost 1.77-3.23

| Proces | Lambda | Evaluacije | Poslato | Primljeno | Iz drugih u arhivi | Ukupno vreme [s] |
|---|---|---|---|---|---|---|
| 0 | 1.00 | 500 | 17 | 9 | 4 | 6.857 |
| 1 | 2.00 | 500 | 22 | 17 | 6 | 6.829 |
| 2 | 3.00 | 500 | 18 | 21 | 4 | 6.834 |
| 3 | 4.00 | 500 | 10 | 18 | 6 | 6.825 |

Konacna arhiva (sekvenca, f1, f2, f3):
- TEIYQAGSTPCNGVAGFNCYRPLQNYGFQPTF, 3.11, 1.93, 2.83
- TEIYQAGSTPCNGVKGFNCYHPLQSYGFQPKF, 2.82, 2.03, 2.73
- TEIYQAGSRPCNGVAGFNCYFPLQSYGFQPTN, 2.48, 5.12, 1.77
- TEIYQAGSTPCNGVAGFNCYFPLQSYGFQPTF, 1.96, 3.16, 2.10
- TEIYQAGSTPCNGVKGFNCYDPLQSYGFQPTF, 1.79, 2.70, 2.19
- TEIYQAGSTPCNGVKGFNCYSPLQSYGFQPTF, 1.74, 2.86, 2.23
- TEIYQAGSTPCNGVKGFNCYFPLQSYGFQPTF, 1.72, 4.22, 3.23

## P4, seme 2024
- Ukupno vreme: 8.358 s
- Prosek iteracije: 0.1406 s
- Evaluacije: 2000
- Poslato / primljeno: 15 / 15
- Iz drugih u arhivi: 1
- Velicina arhive: 1
- HV: 0.220000
- Rasponi: zaraznost 4.50-4.50, virulentnost 9.00-9.00, imunoevazivnost 3.00-3.00

| Proces | Lambda | Evaluacije | Poslato | Primljeno | Iz drugih u arhivi | Ukupno vreme [s] |
|---|---|---|---|---|---|---|
| 0 | 1.00 | 500 | 5 | 6 | 1 | 6.920 |
| 1 | 2.00 | 500 | 1 | 5 | 0 | 7.123 |
| 2 | 3.00 | 500 | 3 | 1 | 1 | 7.109 |
| 3 | 4.00 | 500 | 6 | 3 | 1 | 6.962 |

Konacna arhiva (sekvenca, f1, f2, f3):
- TEIYQAGSKPCNGVEGFNCYFPLQSYGFQPTN, 4.50, 9.00, 3.00

## P5, seme 42
- Ukupno vreme: 7.961 s
- Prosek iteracije: 0.1373 s
- Evaluacije: 2000
- Poslato / primljeno: 84 / 84
- Iz drugih u arhivi: 4
- Velicina arhive: 8
- HV: 0.199227
- Rasponi: zaraznost 1.72-4.76, virulentnost 1.19-7.63, imunoevazivnost 2.53-4.70

| Proces | Lambda | Evaluacije | Poslato | Primljeno | Iz drugih u arhivi | Ukupno vreme [s] |
|---|---|---|---|---|---|---|
| 0 | 1.00 | 500 | 67 | 17 | 4 | 6.879 |
| 1 | 2.00 | 500 | 12 | 19 | 4 | 6.869 |
| 2 | 3.00 | 500 | 3 | 23 | 8 | 6.863 |
| 3 | 4.00 | 500 | 2 | 25 | 8 | 6.854 |

Konacna arhiva (sekvenca, f1, f2, f3):
- EEIYQAGSTPCNGVRGPNCYHPLQSYGFQPTF, 4.76, 1.19, 4.70
- TEIYQAGSTPCNGVLGFNCYHPLQSYGFQPTF, 4.73, 2.19, 4.18
- TEIYQAGSTPCNGVRGFNCYHPLQSYGFQPTF, 4.50, 2.28, 4.05
- TEIYQAGSTPCNGVRGPNCYHPLQSYGFQPTF, 4.41, 1.35, 4.33
- TEIYQAGSTPCNGVKGFNCYHPLQSYGFQPTF, 4.02, 2.46, 3.79
- TEIYQAGSTPCNGVEGFNCYHPLQSYGFQPTF, 3.98, 2.54, 3.47
- TEIYQAGSRPCNGVEGFNCYFPLQSYGFQPTN, 3.77, 7.63, 2.53
- TEIYQAGSTPCNGVKGFNCYFPLQSYGFQPTF, 1.72, 4.22, 3.23

## P5, seme 7
- Ukupno vreme: 7.785 s
- Prosek iteracije: 0.1359 s
- Evaluacije: 2000
- Poslato / primljeno: 61 / 61
- Iz drugih u arhivi: 3
- Velicina arhive: 6
- HV: 0.112230
- Rasponi: zaraznost 2.00-3.10, virulentnost 2.38-5.50, imunoevazivnost 1.50-4.00

| Proces | Lambda | Evaluacije | Poslato | Primljeno | Iz drugih u arhivi | Ukupno vreme [s] |
|---|---|---|---|---|---|---|
| 0 | 1.00 | 500 | 46 | 15 | 3 | 6.772 |
| 1 | 2.00 | 500 | 11 | 12 | 4 | 6.788 |
| 2 | 3.00 | 500 | 3 | 16 | 5 | 6.786 |
| 3 | 4.00 | 500 | 1 | 18 | 6 | 6.838 |

Konacna arhiva (sekvenca, f1, f2, f3):
- TEIYQAGSTPCNGVTGFNCYRPLQSYGFQPTY, 3.10, 2.38, 2.90
- TEIYQAGSTPCNGVEGFNCYFPLQSYGFQPTY, 2.50, 5.50, 1.50
- TEIYQAGSTPCNGMEGFNCYNPLQSYGFQPTY, 2.25, 2.65, 1.99
- TEIYQAGSTPCNGVEGFNCYRPLQSYGFQPTY, 2.19, 3.37, 1.84
- TEIYQAGSTPCNGVEGFNCYSPLQSYGFQPTY, 2.01, 3.66, 1.64
- TEIYQAGSTPCNGVKGFNCYFPLQSYGFQPTY, 2.00, 5.00, 4.00

## P5, seme 2024
- Ukupno vreme: 8.102 s
- Prosek iteracije: 0.1371 s
- Evaluacije: 2000
- Poslato / primljeno: 17 / 17
- Iz drugih u arhivi: 1
- Velicina arhive: 1
- HV: 0.220000
- Rasponi: zaraznost 4.50-4.50, virulentnost 9.00-9.00, imunoevazivnost 3.00-3.00

| Proces | Lambda | Evaluacije | Poslato | Primljeno | Iz drugih u arhivi | Ukupno vreme [s] |
|---|---|---|---|---|---|---|
| 0 | 1.00 | 500 | 11 | 6 | 1 | 6.854 |
| 1 | 2.00 | 500 | 1 | 3 | 0 | 6.874 |
| 2 | 3.00 | 500 | 2 | 4 | 1 | 6.863 |
| 3 | 4.00 | 500 | 3 | 4 | 1 | 6.865 |

Konacna arhiva (sekvenca, f1, f2, f3):
- TEIYQAGSKPCNGVEGFNCYFPLQSYGFQPTN, 4.50, 9.00, 3.00

## P6, seme 42
- Ukupno vreme: 8.202 s
- Prosek iteracije: 0.1368 s
- Evaluacije: 2000
- Poslato / primljeno: 60 / 60
- Iz drugih u arhivi: 0
- Velicina arhive: 2
- HV: 0.308831
- Rasponi: zaraznost 4.50-6.29, virulentnost 2.54-9.00, imunoevazivnost 3.00-5.46

| Proces | Lambda | Evaluacije | Poslato | Primljeno | Iz drugih u arhivi | Ukupno vreme [s] |
|---|---|---|---|---|---|---|
| 0 | 1.00 | 500 | 19 | 11 | 0 | 6.848 |
| 1 | 2.00 | 500 | 16 | 19 | 3 | 6.843 |
| 2 | 3.00 | 500 | 14 | 16 | 3 | 6.848 |
| 3 | 4.00 | 500 | 11 | 14 | 3 | 6.926 |

Konacna arhiva (sekvenca, f1, f2, f3):
- TEIYQAGSTPCNGVAGFNCYHPLQSYGFQPTF, 6.29, 2.54, 5.46
- TEIYQAGSKPCNGVEGFNCYFPLQSYGFQPTN, 4.50, 9.00, 3.00

## P6, seme 7
- Ukupno vreme: 8.015 s
- Prosek iteracije: 0.1380 s
- Evaluacije: 2000
- Poslato / primljeno: 44 / 44
- Iz drugih u arhivi: 2
- Velicina arhive: 6
- HV: 0.125958
- Rasponi: zaraznost 1.53-4.77, virulentnost 2.18-5.15, imunoevazivnost 1.75-4.20

| Proces | Lambda | Evaluacije | Poslato | Primljeno | Iz drugih u arhivi | Ukupno vreme [s] |
|---|---|---|---|---|---|---|
| 0 | 1.00 | 500 | 10 | 8 | 2 | 6.927 |
| 1 | 2.00 | 500 | 17 | 10 | 2 | 6.891 |
| 2 | 3.00 | 500 | 9 | 17 | 4 | 6.821 |
| 3 | 4.00 | 500 | 8 | 9 | 4 | 6.874 |

Konacna arhiva (sekvenca, f1, f2, f3):
- TEIYQAGSTPCNGVIGFNCYHPLQSYGFQPTF, 4.77, 2.18, 4.20
- TEIYQAGSTPCNGVTGFNCYHPLQSYGFQPTN, 2.87, 2.23, 2.55
- TEIYQAGSRPCNGVTGFNCYFPLQSYGFQPTN, 2.46, 5.15, 1.75
- TEIYQAGSTPCNGVKGFNCYKPLQSYGFQPTF, 1.79, 2.70, 2.19
- TEIYQAGSTPCNGVSGFNCYFPLQSYGFQPTW, 1.61, 2.87, 1.76
- TEIYQAGSTPCNGVKGFNCYFPLQSYGFQPTW, 1.53, 3.44, 2.41

## P6, seme 2024
- Ukupno vreme: 8.334 s
- Prosek iteracije: 0.1391 s
- Evaluacije: 2000
- Poslato / primljeno: 23 / 23
- Iz drugih u arhivi: 2
- Velicina arhive: 4
- HV: 0.280154
- Rasponi: zaraznost 2.00-5.40, virulentnost 2.49-9.00, imunoevazivnost 3.00-4.73

| Proces | Lambda | Evaluacije | Poslato | Primljeno | Iz drugih u arhivi | Ukupno vreme [s] |
|---|---|---|---|---|---|---|
| 0 | 1.00 | 500 | 4 | 9 | 3 | 6.887 |
| 1 | 2.00 | 500 | 4 | 4 | 1 | 6.883 |
| 2 | 3.00 | 500 | 6 | 4 | 4 | 6.998 |
| 3 | 4.00 | 500 | 9 | 6 | 3 | 6.891 |

Konacna arhiva (sekvenca, f1, f2, f3):
- TEIYQAGSTPCNGVQGFNCYHPLQSYGFQPTY, 5.40, 2.49, 4.73
- TEIYQAGSTPCNGVEGFNCYHPLQSYGFQPTY, 5.01, 2.69, 4.34
- TEIYQAGSKPCNGVEGFNCYFPLQSYGFQPTN, 4.50, 9.00, 3.00
- TEIYQAGSTPCNGVKGFNCYFPLQSYGFQPTY, 2.00, 5.00, 4.00


