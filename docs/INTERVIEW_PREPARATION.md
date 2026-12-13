# Priprema za tehnički razgovor

## Predstavljanje u 30 sekundi

**Hrvatski**

Moj projekt 5G RAN Monitor prikazuje kako kretanje uređaja utječe na kvalitetu signala i odluku o promjeni ćelije. Python simulira mrežu, FastAPI prima naredbe, a React preko WebSocketa prikazuje stanje i KPI-jeve. U demonstraciji mogu unaprijed izračunati kada će se dogoditi handover, promijeniti Time-to-Trigger i provjeriti rezultat u zapisniku. Sve vrijednosti dolaze iz edukacijskog modela.

**English**

My project, 5G RAN Monitor, shows how device movement affects signal quality and cell selection. Python simulates the network, FastAPI handles commands, and React displays live updates over a WebSocket. I can predict a handover, change Time-to-Trigger and check the new result in the event log. All measurements are estimates from an educational model.

## Objašnjenje u dvije minute

**Hrvatski**

Cilj projekta bio je povezati mrežne koncepte s konkretnim programskim odlukama. Na karti veličine 100 puta 100 metara nalaze se tri bazne stanice i deset uređaja. Svaka stanica ima četiri mjesta. Početne položaje i brzine generiram uz fiksni seed pa mogu ponoviti isti eksperiment. Uređaji se redom povezuju s najbližom stanicom koja ima slobodno mjesto.

U svakom koraku ažuriram položaje, računam udaljenosti i procjenjujem gubitak snage log-distance modelom. Iz toga dobivam procjenu RSRP-a za svaku vezu. Za SINR pretvaram snage iz dBm u milivate jer se interferencija zbraja u linearnoj skali. Propusnost procjenjujem uz jednaku podjelu širine pojasa, a latenciju jednostavnom ograničenom formulom.

Najzanimljiviji dio je handover. Susjedna ćelija mora imati kapacitet i dovoljno jak signal. Uz zadane parametre mora biti više od tri decibela bolja tijekom tri simulirane sekunde. U demonstraciji prvi put zadovoljava uvjet u petoj sekundi. U osmoj sekundi ponovno provjeravam kapacitet, prebacujem uređaj i bilježim događaj. Ako skratim čekanje na jednu sekundu, isti uređaj prelazi u šestoj sekundi.

Nakon odluke spremam nepromjenjiv snapshot. REST koristim za upravljanje i dohvat povijesti, a WebSocket za prikaz uživo. Svaki klijent ima vlastiti red poruka. Testovima provjeravam i situaciju u kojoj dva uređaja žele posljednje mjesto. Najveća ograničenja su pojednostavljena interferencija i izostanak stvarne signalizacije. Sljedeći eksperiment bio bi usporediti učestalost povratnih handovera za različite vrijednosti histereze na istoj putanji.

**English**

I wanted to connect radio concepts with software decisions I could test. The default network has three base stations and ten devices in a hundred-meter square. Each station has four slots. I use a seeded generator for positions and velocities so I can replay an experiment. Initially, each device selects the nearest station that still has room.

At each step I move the devices, calculate distances and apply a log-distance path loss model. This gives an estimated reference signal power for each link. For SINR I convert the powers from dBm to milliwatts before adding interference and noise. I estimate throughput assuming equal bandwidth shares and model latency with a bounded heuristic.

The part I would like to demonstrate is handover. A neighboring cell needs available capacity and acceptable signal strength. With the default settings it must beat the serving cell by more than three decibels for three simulated seconds. In the demo that condition first holds at second five. At second eight the simulator checks capacity again, transfers the device and records the event. Reducing the trigger time to one second moves the event to second six.

I capture an immutable snapshot after those decisions. REST handles commands and history, while a WebSocket delivers live state. Each client has a separate queue so a slow connection cannot block other viewers. My tests include two devices competing for the last slot and recovery after a backend restart. The main limitations are the simplified interference assumptions and the absence of real signaling. A useful next experiment would compare rapid return handovers across different hysteresis settings on the same trajectory.

## Vodič kroz datoteke

| Datoteka | Što otvoriti i objasniti |
| --- | --- |
| `backend/__init__.py` | Označava paket. Pokretanje s `-m` omogućuje relativne importe. |
| `models.py` | BaseStation čuva položaj, snagu i kapacitet. UserEquipment čuva brzine, mjerenja i timer. reset_handover briše kandidata i trajanje. |
| `simulation.py` | Simulation.associate_devices postavlja početne veze. _move_axis reflektira gibanje. step pokreće odluke i _snapshot. run ispisuje korake. handover_demo priprema dva gNodeB-a. |
| `radio.py` | RadioModel.__post_init__ provjerava parametre. path_loss_db i estimate_rsrp_dbm računaju gubitak i primljenu snagu. |
| `handover.py` | HandoverConfig, ready_target, evaluate_handovers i HandoverEvent razdvajaju uvjet, izvršenje i zapis. |
| `metrics.py` | PerformanceConfig, dbm_to_mw, linear_to_db, sinr_linear, throughput_mbps i latency_ms. build_snapshot sastavlja DeviceMetrics, CellMetrics i NetworkMetrics u SimulationSnapshot. |
| `schemas.py` | RequestModel odbija nepoznata polja. SimulationConfig određuje granice. StateMessage proširuje SimulationState. |
| `service.py` | SimulationService._start priprema zamjenu, configure spaja promjene, state kopira podatke, step obrađuje seriju. |
| `runner.py` | SimulationRunner._loop čeka interval, _advance poziva servis, _publish šalje stanje. pause i shutdown zaustavljaju task. |
| `websocket_manager.py` | WebSocketManager.connect upisuje početnu poruku. broadcast puni redove, _send ih čita, disconnect čisti resurse. |
| `main.py` | create_app povezuje lifespan, REST, obradu grešaka i WebSocket. |
| `frontend/src/main.tsx` | App povezuje hook, odabrani UE i komponente. StrictMode provjerava životni ciklus. |
| `types.ts` | State, Message, Snapshot i Command opisuju ugovore s backendom. |
| `api.ts` | request provjerava HTTP rezultat, history paralelno dohvaća dvije povijesti, send šalje POST. |
| `hooks/useSimulation.ts` | Uspostava veze, privremeno spremanje poruka, ponovni pokušaji, cleanup i zaključavanje naredbe u tijeku. |
| `data.ts` | project mijenja koordinatni sustav. update spaja podatke, eventKey identificira prijenos, fmt prikazuje null kao crticu. |
| `components/Controls.tsx` | Parametri, odabir scenarija, valjanost akcija i dijalog za primjenu promjena. |
| `components/Topology.tsx` | SVG, labelPositions, boje ćelija, tipkovnica i privremena oznaka prijenosa. |
| `components/Monitoring.tsx` | Kpis, Cells, Inspector, Charts, Devices i Events prikazuju primljene podatke. |
| `vite.config.ts` | Vite učitava React i Tailwind, a Recharts izdvaja u zaseban paket. |

## Dijelovi koda koje treba znati objasniti bez pomoći

### 1. Redoslijed unutar Simulation.step

```python
self.move_devices()
self.update_measurements()
self.tick += 1
events = evaluate_handovers(
    self.devices, self.base_stations, self.handover, self.tick, self.time_step
)
self.handover_history.extend(events)
self.metrics_history.append(self._snapshot())
```

Prije ovog dijela postoji provjera početnog povezivanja. Prstom prati jedan UE. Pomak mijenja udaljenost, mjerenje mijenja kandidata, prijenos mijenja broj uređaja u ćeliji, a taj broj mijenja dodijeljenu širinu pojasa. Snapshot prije prijenosa dao bi pogrešan KPI za taj tick.

### 2. Uvjet i timer u ready_target

```python
if target != device.pending_target_id:
    device.pending_target_id = target
    device.pending_elapsed_s = 0.0
else:
    device.pending_elapsed_s += time_step
```

Prvi uzorak dokazuje samo trenutačno stanje. Nacrtaj t = 5, 6, 7, 8 i ispod napiši 0, 1, 2, 3. Pokaži gdje se kod gubitka uvjeta poziva reset_handover. Nakon toga pronađi drugu provjeru kapaciteta u evaluate_handovers.

### 3. Interferencija i jedinice

```python
interference = sum(dbm_to_mw(power) for power in neighbors_dbm)
ratio = dbm_to_mw(serving_dbm) / (interference + dbm_to_mw(noise_dbm))
```

Brojnik i nazivnik su u mW. Omjer nema jedinicu. Za prikaz se računa 10 log₁₀ omjera, dok throughput koristi linearni omjer. Objasni zašto dvije jednake interferencije podižu ukupnu snagu za oko 3 dB.

### 4. Asinkrona petlja

```python
await asyncio.sleep(self.interval)
async with self._lock:
    self._advance(1)
```

Čekanje vraća kontrolu event loopu. Zaključavanje štiti redoslijed promjena. _advance je sinkron i velik izračun mogao bi usporiti druge zadatke. Slanje preko mreže obavljaju zasebni writer taskovi.

### 5. Oporavak prikaza

```typescript
current = update(message, undefined, points, events);
for (const next of queued.slice(1)) current = update(next, current);
```

Prva poruka i REST povijest daju osnovu. Za vrijeme čekanja Fetch odgovora stižu drugi tickovi. Primjenjuju se redom. Ako je među njima reset, prijašnja povijest se odbacuje. Pokaži zatim eventKey i ograničenje od 100 točaka.

## Pitanja za probni razgovor

### Radio i mobilnost

1. **Što je RAN?** Pristupni dio mobilne mreže koji uređaju omogućuje radijsku vezu. Projekt modelira uređaje, ćelije i odabrane odluke o mobilnosti. Jezgra mreže je izvan opsega.
2. **Što predstavljaju gNodeB i UE?** gNodeB je bazna stanica u 5G NR, a UE korisnička oprema. Ovdje jedan BaseStation predstavlja jednu ćeliju, a UserEquipment jednu pokretnu točku.
3. **Kako se bira prva ćelija?** Redom prolazim uređaje, izdvajam stanice sa slobodnim mjestima i biram najmanju euklidsku udaljenost. Redoslijed može promijeniti rezultat.
4. **Je li najbliža ćelija uvijek najjača?** Uz jednaku snagu i isti model uglavnom jest, uz moguće izjednačenje unutar referentne udaljenosti. Različite snage stanica mijenjaju odnos.
5. **Što radi path loss exponent?** Uz n = 3 povećanje udaljenosti s 10 na 100 m dodaje 30 dB gubitka.
6. **Što ako su koordinate iste?** Za udaljenost do 1 m gubitak ostaje 40 dB pa je procjena uz 20 dBm jednaka −20 dBm.
7. **Zašto je −55 dBm jače od −85 dBm?** Razlika je 30 dB, što znači tisuću puta veću linearnu snagu.
8. **Što je RSRP u projektu?** Procjena primljene snage referentnog signala dobivena oduzimanjem gubitka od odašiljačke snage.
9. **Kako dobar RSRP može pratiti loš SINR?** Susjed može imati gotovo jednaku snagu. Tada je omjer blizu jedan, odnosno oko 0 dB.
10. **Zašto i prazna ćelija stvara interferenciju?** To je pretpostavka pune istokanalne interferencije. U naprednijem modelu uključio bih zauzeće resursa.
11. **Koja je svrha handovera?** Promijeniti ćeliju koja poslužuje povezani uređaj. Ovdje se mijenjaju ID i mjerenja bez modeliranja paketa i RRC poruka.
12. **Što je preuzeto iz A3?** Relativna usporedba susjedne i trenutačne ćelije kroz vrijeme. Nedostaje potpuni postupak mjerenja, izvještavanja i signalizacije.
13. **Je li poboljšanje od točno 3 dB dovoljno?** Ne. Uvjet je strogo veće od serving + 3 dB. Minimalna ciljna snaga prihvaća jednakost.
14. **Zašto i hysteresis i TTT?** Prvi traži dovoljnu razliku snage, drugi trajanje. Smanjuju mogućnost čestog prebacivanja između susjednih ćelija.
15. **Što ako se kandidat promijeni nakon 2 s?** Novi kandidat počinje s nulom. Stari kandidat ne može mu prenijeti vrijeme.
16. **Što ako je korak 2 s, a TTT 3 s?** Nakon početnog uzorka slijede trajanja 2 i 4 s. Prijenos je moguć na drugom sljedećem uzorku.
17. **Dva UE-a žele zadnje mjesto. Tko dobiva?** Prvi spremni UE prema redoslijedu liste. Drugi vidi popunjen kapacitet pri završnoj provjeri i ostaje na izvoru.
18. **Što ako najsnažniji susjed nema mjesta?** Prije odabira isključujem pune stanice. Sljedeća po snazi može pokrenuti timer ako zadovoljava uvjete.
19. **Što ako je serving ispod praga?** To utječe na pokrivenost. Veza se sama ne prekida. Za handover i dalje tražim prihvatljiv cilj.
20. **Kako reproducirati prijenos?** U scenariju demo zadržim korak od 1 s. U petoj sekundi cilj prvi put zadovoljava uvjet, u osmoj slijedi prijenos.

### KPI-jevi, algoritmi i Python

21. **Kako računaš throughput?** Pomnožim 0,7, udio od 20 MHz i log₂(1 + linearni SINR). Pri četiri UE-a i SINR-u 10 dB dobivam oko 12,11 Mbps po uređaju.
22. **Što je cell load?** Dva uređaja na četiri mjesta znače 50% zauzetosti kapaciteta. To ne govori koliko se fizičkih resursa troši.
23. **Zašto je latency ograničena?** Na baznih 5 ms dodajem do 10 ms zbog opterećenja i do 5 ms zbog kvalitete signala. To je heuristika.
24. **Kako može biti deset povezanih uređaja i 90% coverage?** Jedan ima serving RSRP ispod praga. Nazivnik je svih deset uređaja.
25. **Kako agregiraš mrežni SINR?** Računam aritmetičku sredinu dostupnih dB vrijednosti po povezanim UE-ima. Prosjek linearnih omjera dao bi drugi rezultat.
26. **Zašto null umjesto nule?** Nula dB je valjana vrijednost. Nepovezani UE nema SINR ni latency, ali mu je throughput nula.
27. **Kolika je složenost jednog koraka?** Za U uređaja i B stanica mjerenje i pregled kandidata traže O(U × B). Pomicanje je O(U). Broj zadržanih zapisa u servisu je ograničen.
28. **Zašto dataclass?** Automatski dobivam konstruktor i usporedbu po poljima. To olakšava provjeru ponovljivosti dviju simulacija.
29. **Zašto default_factory=dict?** Svaki uređaj dobiva vlastiti rječnik mjerenja. Promjena jednog ne utječe na drugi.
30. **Zašto frozen=True?** Sprječava izravnu promjenu polja. Za snapshot koristim i tuple s nepromjenjivim zapisima jer frozen sam ne zamrzava sadržaj liste.
31. **Čemu služe type hints?** Dokumentiraju tipove i pomažu alatima. Pydantic pri ulazu dodatno provjerava stvarne podatke.
32. **Zašto je distance staticmethod?** Koristi samo predani uređaj i stanicu. Nije mu potrebno interno stanje simulacije.
33. **Kako je izvedena refleksija?** Položaj svodim modulo 200 m pa drugu polovicu zrcalim. Tako i veliki korak može prijeći više rubova.
34. **Zašto lokalni Random(42)?** Dvije simulacije ne utječu jedna na drugu. Brzine generiram nakon svih položaja kako bi početni raspored ostao isti.

### Backend, konkurentnost i frontend

35. **Zašto odvojiti FastAPI od SimulationService?** Rute obrađuju HTTP, a servis posjeduje simulaciju. CLI poziva isti engine bez web poslužitelja.
36. **Koja je razlika između GET i POST u projektu?** GET metrics čita stanje. POST step mijenja tick i povijest. Ponavljanje POST step zahtjeva još jednom pomiče uređaje.
37. **Kada vraćaš 404, 409 i 422?** Nepoznati UE, ručni korak tijekom rada i zahtjev za 101 korak.
38. **Kako osiguravaš valjan JSON?** Odbijam ne-konačne ulaze, posebno provjeravam pretvorbe i iz validacijskih grešaka uklanjam sirovi ulaz. None postaje null.
39. **Zašto je REST ostao uz WebSocket?** Koristim ga za naredbe i povijest. Stalna veza prenosi stanje nakon promjene bez stalnog anketiranja.
40. **Kako nastaje dvostruki task i kako ga sprečavaš?** Dva klijenta mogu istodobno zatražiti start. asyncio.Lock štiti provjeru i pokretanje pa drugi dobiva 409.
41. **Zašto RLock u servisu?** step drži zaključavanje dok poziva state koji opet zaključava isti objekt u istoj dretvi. Običan Lock tu bi blokirao.
42. **Zašto asyncio.sleep?** Tijekom čekanja event loop može posluživati druge zahtjeve. Kod računanja velikog broja UE-a i dalje bi nastalo usko grlo.
43. **Što ako klijent sporo čita?** Ima vlastiti red od 16 poruka i ograničeno vrijeme slanja. Pri prekoračenju se odvaja i može ponovno dohvatiti povijest.
44. **Kako razlikuješ dva sata?** Interval 0,5 s s korakom 1 s daje približno dvije simulirane sekunde u stvarnoj sekundi. TTT koristi simulirano vrijeme.
45. **Što radi lifespan?** Priprema resurse po aplikaciji i pri gašenju otkazuje taskove i zatvara veze. Više workera imalo bi odvojena stanja.
46. **Štiti li CORS WebSocket?** Provjera Origin za socket je zasebna. Klijent bez Origin može se spojiti, pa to nije autentikacija.
47. **Zašto React hook?** useSimulation centralizira feed, pogreške, reconnect i slanje naredbi. Komponente prikazuju iste podatke bez zasebnih veza.
48. **Što TypeScript ne može jamčiti?** Tip Message ne provjerava JSON tijekom izvođenja. Frontend vjeruje lokalnom backendu. Za vanjski izvor dodao bih runtime provjeru.
49. **Kako sprječavaš dvostruke događaje?** Server šalje nove handovere. Frontend koristi Map s ključem tick, UE, izvor i cilj. Reset briše prijašnji skup.
50. **Kako se SVG razlikuje od koordinata simulacije?** Y u SVG-u raste prema dolje. Točka (0, 0) postaje (40, 420), a (100, 100) postaje (440, 20).
51. **Kako čistiš resurse nakon unmounta?** Poništavam timer, prekidam Fetch, uklanjam listenere i zatvaram socket. Odgođeno otvaranje pomaže pri StrictMode provjeri.
52. **Kako prikaz ostaje ograničen?** Čuvam do 100 točaka i 1.000 događaja. Servis čuva do 1.000 zapisa po povijesti i odvojeno broji istekle prijenose.

### Provjera i razvoj

53. **Koji je dobar unit test?** U test_radio.py provjeravam da 10 m uz zadane parametre daje 70 dB gubitka i −50 dBm primljene snage.
54. **Što provjerava integracijski test?** TestClient prolazi kroz HTTP, validaciju, servis i engine. Edge test pokreće stvarne poslužitelje i provjerava povratak nakon restarta.
55. **Kako provjeriti neovisnost testova?** Svaki API test koristi novu aplikaciju i lifespan. Seed i poznate putanje uklanjaju ovisnost o ranijim testovima.
56. **Kako bi u Gitu pregledao izmjene?** Pokrenuo bih git status --short, git diff i nakon pripreme git diff --cached. Provjerio bih da nema .env, .venv i node_modules.
57. **Zašto verzionirati package-lock.json?** npm ci koristi zaključane verzije i prijavljuje nesklad s package.json. requirements.txt ovdje zaključava izravne Python ovisnosti, ali ne sve tranzitivne.
58. **Koji bi bio prvi idući korak?** Na istim putanjama usporedio bih više TTT vrijednosti i mjerio promjene broja brzih povratnih prijenosa i vremena ispod praga.
59. **Kako dokazati da promjena nije pokvarila matematiku?** Zadržao bih testove poznatih udaljenosti, provjerio rubne uvjete i usporedio demo prije i poslije promjene.
60. **Koji je najvažniji kompromis?** Jedna dijeljena simulacija pojednostavljuje demonstraciju i sinkronizaciju. Za više neovisnih korisnika trebalo bi odvojiti vlasništvo nad stanjem i način distribucije događaja.
