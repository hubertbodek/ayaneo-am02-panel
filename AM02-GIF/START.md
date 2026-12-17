# HOME LAB na ekranie AYANEO AM02

**Na egzemplarzu testowym pliki są już wgrane.** Właściciel potwierdził ruch zielonej grafiki obok HOME LAB. Po wybudzeniu Windowsa raz wrócił widok dużej daty. Wybranie drugiego układu i przesunięcie palcem od statystyk do zegara przywróciło animację bez zapisu plików. [Wyniki testów i ograniczenia](WYNIKI.md)

## Pierwsze uruchomienie w Omarchy

W sesji **Just try Omarchy** otwórz terminal w katalogu `AM02-GIF` z pobranego repozytorium. Do uruchomienia wystarczy Python 3.9 lub nowszy bez dodatkowych pakietów. Używaj tylko sprawdzonej kopii.

```bash
python3 -I -B ekran.py test
sudo python3 -I -B ekran.py stan
sudo python3 -I -B ekran.py gif --sekundy 60
```

Wynik `stan` po instalacji HOME LAB powinien zawierać kolejno `7eda04ac`, `ea24fcc7` i `031829e3`. Czwarta suma dotyczy obrazka widoków i bez niego wynosi `00000000`. Sprawdź na obudowie animację i stronę statystyk, po czym wróć do zegara. Po minucie kończy się przesyłanie pomiarów. Polecenie `gif` można powtarzać bez ponownego wgrywania grafiki. Duża data oznacza pierwszy układ zegara. W razie błędu dostępu albo niezgodnych sum zachowaj komunikat i nie uruchamiaj polecenia `wgraj` na próbę.

Nie uruchamiaj jednocześnie starszego klienta `am02.py` lub `am02-omarchy.py`. Oba wybierają pierwszy zegar. Klient `ekran.py` obsługuje CPU, RAM i dostępne czujniki AMD. FPS i TDP pozostają zerowe. Nie ustawia mocy, obrotów wentylatora ani głośności komputera.

## Sterowanie w Windows

Obudź ekranik dotknięciem i przesuń palcem do zegara. Jeśli działa skrypt do statystyk, zatrzymaj go na czas przełączania. Jeden program na raz może korzystać z COM1.

| Chcę | Plik do uruchomienia |
|---|---|
| Obejrzeć animację HOME LAB | [Pokaz-GIF.cmd](Pokaz-GIF.cmd) |
| Wrócić do zwykłego zegara | [Pokaz-zegar.cmd](Pokaz-zegar.cmd) |
| Sprawdzić sumy plików na panelu | [Sprawdz-panel.cmd](Sprawdz-panel.cmd) |

Pierwsze dwa skróty wysyłają ustawienia języka angielskiego, ciemnego motywu i zegara 24 h oraz bieżący czas i dane z Windows. Wybierają drugi lub pierwszy układ zegara. Przesuń palcem do zegara, jeśli widzisz statystyki. Po ponownym uruchomieniu, zmianie motywu lub po włączeniu innego programu do statystyk może być potrzebne ponowne wybranie GIF-a. Program kończy pracę po wysłaniu ustawień. Brak automatycznego uruchamiania.

Oczekiwany wygląd przedstawia [plik GIF](AM02-home-lab.gif). Obok napisu HOME LAB widać zieloną animację złożoną z kwadratów. To gotowy obraz 960 × 400 px. Ma 12 klatek po 140 ms, co daje pętlę 1,68 s. Pasek na samym GIF-ie jest elementem animacji.

## Przywrócenie oryginalnego układu UI 3

Aby tylko wrócić do zegara, wystarczy **Pokaz-zegar.cmd**. Poniższe dwa narzędzia trwale zapisują pliki w pamięci ekraniku. Wymagają działającego panelu UI 3 i stałego zasilania. Skróty Windows proszą o potwierdzenie klawiszem T. Nie wyłączaj komputera do zakończenia operacji.

* **Przywroc-uklad.cmd** odtwarza fabryczny drugi zegar ciemnego motywu z pakietu UI 3. Dodatkowy GIF pozostaje w katalogu obrazów jako nieużywany plik. Wersja panelu pozostaje 3.
* **Wgraj-HOME-LAB.cmd** służy do ponownego zainstalowania tej samej animacji po przywróceniu układu. Następnie włącz **Pokaz-GIF.cmd**. Skrypt sprawdza sumy obu zegarów i obrazu. Jeżeli zasoby są już poprawne, pomija zapis.

Jeżeli na ekraniku pozostał zegar, zamknij jego widok gestem i wróć do niego po kilku sekundach. Gdyby widok zniknął albo przestał reagować, użyj **Pokaz-zegar.cmd**. Jeśli nadal występują problemy, zapisz komunikat z **Sprawdz-panel.cmd**. Przy braku odpowiedzi UART nie próbuj wgrywać plików w ciemno.

Nie podmieniaj plików BIN ani GIF w tym katalogu. Zestaw dopuszcza wyłącznie określone pliki z tabeli. Do obsługi wystarczy Python 3.9 lub nowszy bez dodatkowych bibliotek. Skróty używają zmiennej `AM02_PYTHON` lub poleceń `py` i `python`.

## Omarchy Live i Linux

Zatrzymaj poprzedni skrypt do statystyk, jeśli działa. Wymagany jest Python 3.9+ oraz dostęp do portu szeregowego. Program wykrywa AM02 i port 0x3F8 na podstawie sysfs. Odmawia otwarcia konsoli systemowej. Jeśli brakuje uprawnień, w sesji Live poprzedź polecenie słowem `sudo` po sprawdzeniu pochodzenia plików.

```bash
python3 -I -B ekran.py test
python3 -I -B ekran.py stan
python3 -I -B ekran.py gif
python3 -I -B ekran.py zegar
```

Ostatnie dwie komendy służą do wyboru widoku. Uruchom tę, której potrzebujesz. Opcja `--sekundy 60` pozwala dodatkowo aktualizować statystyki przez minutę. Domyślne `test` sprawdza wyłącznie pliki na komputerze. Komenda `stan` odczytuje sumy z panelu. Jeśli drugi zegar ma CRC32 `ea24fcc7`, a GIF `031829e3`, pliki są już w urządzeniu.

**Trwały zapis pod Linuksem** jest dostępny przez `python3 -I -B ekran.py wgraj`, a przywrócenie drugiego zegara przez `python3 -I -B ekran.py przywroc`. Te dwa polecenia wykonują zapis bez kolejnego pytania. Nie używaj ich do zwykłego przełączania widoków. Zapewnij ciągłe zasilanie i nie usypiaj sprzętu podczas zapisu. Nie uruchamiaj równolegle innych programów do ekranu.

Przetestowano polecenia z jądrem z ISO Omarchy 4.6.1, w QEMU z minimalnym systemem w pamięci RAM i Pythonem 3.12.16 z Alpine. Symulowany odbiornik UI 3 korzystał z funkcji ARM producenta. Test obejmował komendy `test`, `stan`, `wgraj`, `gif`, `zegar`, `przywroc` i ponowne `stan`. W teście ponowiono celowo uszkodzony blok. Pozostaje sprawdzić bezpośredni dostęp do fizycznego portu po starcie komputera z pendrive'a.

## Układ widoków

`python3 -I -B ekran.py widoki` trwale wgrywa na miejsce drugiego zegara układ z widokami Doba, Sygnał i Zmiana. Przed nim wysyła obrazek `zmiana.png`, jeśli panel go jeszcze nie ma. Przyjmuje układ fabryczny, HOME LAB, oba wcześniejsze układy widoków albo własny zapis przerwany na granicy bloku. Układ zajmuje cztery bloki, a obrazek dziesięć. Po przerwanej transmisji program sam odtwarza układ fabryczny, o ile panel nadal odpowiada. `przywroc` w każdej chwili wraca do fabrycznego układu, a nieużywany obrazek zostaje na panelu. Po zapisie program restartuje interfejs panelu, który wraca na stronie statystyk. Przesuń wtedy palcem do zegara. Dane podaje `am02.py --t3 … --widok PLIK`. Przełączanie widoków nie wymaga kolejnego zapisu.

Jeśli statystyki same wysuwają się co sekundę, zatrzymaj usługę i uruchom `ekran.py restart`. Polecenie restartuje tylko interfejs panelu i niczego nie zapisuje. Opis błędu jest w [PROTOKOL.md](../PROTOKOL.md).

Plik powstaje z `clock-stock.bin` poleceniem `python3 badania/build-widoki.py`, a `zmiana.png` poleceniem `python3 badania/build-zmiana.py`. Litery w obrazku pochodzą z fontu Jersey 10 na [licencji OFL](badania/OFL-Jersey.txt). Układ sprawdzono w czytniku ARM producenta i w silniku AWTK z listopada 2022 na PC. Właściciel potwierdził wygląd wszystkich trzech widoków na fizycznym panelu 17 grudnia 2026.

## Jak odczytać wynik sprawdzenia

| Zasób w ciemnym motywie | Oczekiwane CRC32 |
|---|---|
| Pierwszy zegar | `7eda04ac` |
| Drugi zegar, fabryczny UI 3 | `758bbbb4` |
| Drugi zegar z obsługą GIF-a | `ea24fcc7` |
| Drugi zegar, trzy widoki | `5ec58a36` |
| `images/xx/am02zmiana.png` | `66584d78` |
| Drugi zegar, wcześniejszy układ z samą Dobą | `54b4ebf0` |
| AM02-home-lab.gif, na panelu am02lab.gif | `031829e3` |

Pliki `clock-stock.bin`, `clock-gif.bin` i `clock-widoki.bin` są danymi układu AWTK. Oryginał pochodzi z pakietu AYANEO UI 3. Układ z animacją zachowuje wszystkie etykiety oryginału, a na wierzchu umieszcza kontrolkę GIF. Narzędzia w tym katalogu nie aktualizują oprogramowania panelu. Nie dysponujemy kopią fabrycznego UI 2.

## Odtworzenie testów offline

Podstawowe testy można wykonać bez sprzętu i dodatkowych pakietów poleceniem `python3 -I -B test_ekran.py`. Opcjonalne skrypty w katalogu `badania` wymagają Pythona 3.10+, Pillow, pyelftools i Unicorn. W poniższych poleceniach `FW` oznacza ścieżkę do rozpakowanego pakietu AYANEO UI 3, zawierającego `launcher-comm` i katalog `release`. W zestawie nie ma programu aktualizującego ani bibliotek producenta.

```bash
python badania/test-zegara.py FW
python badania/test-transfer.py FW
python badania/test-gif-arm.py FW/release/bin/libawtk.so AM02-home-lab.gif
```

Testy korzystają z procedur ARM producenta w emulatorze. Operacje na strumieniach plików, porcie szeregowym i pamięci współdzielonej zastąpiono symulacją. Testy obejmują składanie układu, odzyskanie oryginalnych bajtów, porównanie klatek z Pillow, odrzucenie uszkodzonego bloku, przerwanie zapisu i odmowę nadpisania obcych zasobów. Potwierdzenie CRC w sprzęcie dowodzi zgodności danych przesyłanych do panelu w granicach tego testu. Płynność animacji i działanie dotyku ocenia się na fizycznym ekranie.
