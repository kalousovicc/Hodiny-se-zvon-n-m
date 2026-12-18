# 🔔 Školní hodiny se zvoněním (Raspberry Pi Pico)

Maturitní projekt realizující plně funkční školní hodiny s automatickým zvoněním na platformě **Waveshare Pico-Clock-Green** a **Raspberry Pi Pico**.

- **Škola:** Střední průmyslová škola elektrotechniky a informačních technologií, Dobruška
- **Školní rok:** 2026/2027
- **Obor:** 18-20-M/01 Informační technologie (ŠVP Počítačové sítě a programování)
- **Vedoucí práce:** Ing. Jiří Vintera

---

## 🎯 Cíle a funkce projektu

### Povinný základ (MVP)
- **Konfigurace přes JSON:** Časy zvonění jsou uloženy externě v souboru `schedule.json` přímo ve flash paměti zařízení. 
- **Manuální vypnutí (Mute):** Stiskem tlačítka se zvonění pro zbytek aktuálního dne vypne a o půlnoci se automaticky opět aktivuje.
- **Konstrukce a ekonomika:** Fyzické uchycení (stojánek / nástěnný držák) s přístupem k USB portu, kusovník (BOM) s reálnými cenami a kalkulace odpracovaného času.

## Hlavní funkce
- **Zobrazení času:** Aktuální čas ve formátu `HH:MM` a zkratka dne v týdnu (`Po`, `Út`, `St`, `Čt`, `Pá`, `So`, `Ne`) na LED maticovém displeji.
- Udržování přesného času pomocí integrovaného obvodu se záložní baterií.
- Odlišné zvuky pro **začátek hodiny** a **začátek přestávky**.
- Manuální dočasné vypnutí zvonění na aktuální den stiskem tlačítka s vizuální indikací a automatickou reaktivací o půlnoci.
- *(Volitelné rozšíření)* Synchronizace času přes NTP a správa přes Home Assistant (Pico W).

## Použitý hardware a software
- **Mikrokontrolér:** Raspberry Pi Pico / Raspberry Pi Pico W
- **Displej a periferie:** Waveshare Pico-Clock-Green 
- **Jazyk a prostředí:** MicroPython, Thonny IDE / VS Code
- ## 🛠️ Hardware a nákupní seznam (BOM)

### Co už je k dispozici
- **Waveshare Pico-Clock-Green** (obsahuje LED matici, přesný RTC čip DS3231, integrovaný piezo bzučák a 3 boční tlačítka)
- **Raspberry Pi Pico WH** (mikrokontrolér s připojením k Wi-Fi)
- **Datový Micro-USB kabel** | Programování a úprava `schedule.json` | Musí podporovat přenos dat (ne pouze nabíjení)
- **Napájecí adaptér 5V USB** | Trvalé napájení ze zásuvky | Běžný 5V adaptér
- (Vše z toho jsem dotala od učitele)



## Aktuální stav projektu
hodiny jsou rozebrané a je do nich nahraný kod, který zatím ukazuje čas a den. Hodiny mají tři tlačítka: 1. tlačítko:  tím zapínate a vypínate zvuk (hodiný pípají pokud to tlačítko zmáčknete) a když ho dlouho podržíte zapne se test zvuku. 2. tlačítko: tím se nastavuje čas (od 1 až po 6 nebo si můžete zapnout i auto), 3. tlačítko: ukáže vám konkrétní den. Kod je stále ještě ve vývinu a neni dokonalý, a také budu muset koupit nový kabel, protože ten co mám blbě a furt se mi pico odpojuje i když s tím nehýbu, takže je to namáhavé s tím pracovat, déle budu chtít vyzkoušet zda hodiny opravdu zvoní v daných časech a pokud zvoní jinak na přestávku a jinak na hodinu. Tlačítko (mute) funguje, když večer vypnu zvuk, ráno mě zvubilo zvonění.Zatím jsem to zkoušela jen jednou a po probudení jsem ty hodiny vypla takže jsem neměla jak zjistit zda zvonení na hodinu/přestávku funguje. Do dalších složek jsem vám připojila dočasný kod, kde tam nemam zadaný nazev a heslo k wifi (kvůli bezpečí i když byste naši wifi asi nepoužíval:)) a pár fotel.

## Struktura repozitáře
- `/firmware` – zdrojové kódy v jazyce MicroPython (`main.py`, knihovny displeje a RTC)
- `/config` – vzorový konfigurační soubor `schedule.json`
- `/docs` – osnova a text maturitní práce, schémata zapojení, fotodokumentace
- `/cad` – podklady pro mechanické uchycení / 3D tisk krytu

```py

{
  "zvoneni_povoleno": true,
  "povolene_dny": {
    "Po": true,
    "Ut": true,
    "St": true,
    "Ct": true,
    "Pa": true,
    "So": false,
    "Ne": false
  },
  "zvukove_vzory": {
    "hodina": {
      "frekvence_hz": 2000,
      "delka_impulzu_ms": 1500,
      "pocet_opakovani": 1,
      "pauza_ms": 0
    },
    "prestavka": {
      "frekvence_hz": 2500,
      "delka_impulzu_ms": 400,
      "pocet_opakovani": 3,
      "pauza_ms": 250
    }
  },
  "rozvrh": [
    { "cas": "07:45", "typ": "hodina",     },
    { "cas": "08:30", "typ": "prestavka",  },
    { "cas": "08:35", "typ": "hodina",    },
    { "cas": "09:20", "typ": "prestavka", },
    { "cas": "09:25", "typ": "hodina",     },
    { "cas": "10:10", "typ": "prestavka",  },
    { "cas": "10:30", "typ": "hodina",     },
    { "cas": "11:15", "typ": "prestavka",  },
    { "cas": "11:25", "typ": "hodina",     },
    { "cas": "12:10", "typ": "prestavka", }
     { "cas": "12:20", "typ": "hodina", }
   { "cas": "13:05", "typ": "prestavka", }
  ]
}
```







