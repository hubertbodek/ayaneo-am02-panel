# Protokół panelu AYANEO AM02

Wyniki z jednego egzemplarza AYANEO Retro Mini PC AM02, Ryzen 7 8845HS, 32 GB, BIOS 1.00. To opis obserwacji, a nie oficjalna specyfikacja. Inny firmware może odpowiadać inaczej.

## Jak odtworzyć wynik

W Windows 11 port to COM1, identyfikator ACPI `PNP0500\1`, zasoby I/O `0x3F8–0x3FF`, IRQ 3. W Linuksie skrypt wybiera aktywny UART o adresie `0x3F8` na podstawie sysfs i sprawdza model DMI. Nie zakłada konkretnego IRQ. Sterownik nie używa dostępu do EC, UEFI, I²C ani do surowych portów procesora.

Lokalne AYASpace 2.0.1.7 miało ogólną konfigurację MiniPC. Analizowany moduł to AYASpace 3.0.0.29 z kanału aktualizacji producenta. [Manifest wersji](https://ayaneo-1305909189.cos.accelerate.myqcloud.com/AYASpace2GlobalModules/3.0.0.29/main_process.json) zawiera profil AM02 i sumę MD5 programu. [Historia wydań AYASpace](https://ayaneo.com/article/822) opisuje m.in. poprawki FPS dla AM02. Starszy plik PDB z tego PC ma inny GUID niż lokalny EXE. Adresy poniżej dotyczą wyłącznie nowszego obrazu.

| Program | SHA-256 pliku AYASpaceCef.exe |
|---|---|
| 2.0.1.7 | `d6711bf31b1f9d8c95ca52c3903ba7f8bae9a825b6b18488f652db89105cfd67` |
| 3.0.0.29 | `5df66d808cc2bbf059bc68148706ba2308b8352cf10eedd29c63beb80d62dc39` |

Punkty odniesienia do dalszej analizy podano jako RVA, czyli przesunięcia od bazy obrazu PE.

| RVA | Co widać w kodzie wersji 3.0.0.29 |
|---|---|
| `0x361D00`, `0x2B4525` | Sprawdzenie modelu AM02 i start obsługi panelu |
| `0x2AEE50`, `0x1AC9E0` | Parametry UART i identyfikacja |
| `0x163DF0`–`0x16400C` | CRC-32, wielomian odwrócony `0xEDB88320` |
| `0x2AD950`, `0x2AE8C0` | Budowa danych i pętla CMiniPCLauncher |
| `0x2AE235`–`0x2AE2B3` | CRC, opcjonalne flagi ekranu, wysyłka |
| `0x2AED00`, `0x2AE384` | Składanie odpowiedzi, odczyt zdarzenia i stanu |
| `0x28ECCD`, `0x2AF2F0` | Przełącznik ekranu i żądany stan |

## Format transmisji

115200 bit/s, 8 bitów danych, bez parzystości, 1 bit stopu, bez sterowania przepływem. Wszystkie przesunięcia są dziesiętne, od zera, od pierwszego bajtu całej ramki. Liczby są little-endian. Typ f32 to IEEE 754. Ramka żądania ma 253 bajty, odpowiedź na tym egzemplarzu 29 bajtów. Wysyłamy jedną ramkę, czekamy na odpowiedź i dopiero potem wysyłamy kolejną. Aplikacja producenta dopuszcza inne rozmiary odpowiedzi, ten prototyp wymaga dokładnie 29 bajtów.

1. Zerujemy 253 bajty i zapisujemy typ w bajcie 4.
2. Wpisujemy pola danych. Bajty 13 i 14 na tym etapie są równe zero.
3. Liczymy `zlib.crc32(frame[4:253])` i zapisujemy wynik jako u32 w bajtach 0–3.
4. Tylko przy jednorazowym włączeniu wyświetlacza wpisujemy po wyliczeniu CRC `01 01` w bajtach 13–14. Taką kolejność stosuje AYASpace.
5. Odbiornik zwraca CRC obliczone z odebranych danych 4–252. Dla wybudzenia będzie ono różne od wartości w nagłówku zapytania. Weryfikujemy także typ.

Identyfikacja to `51 8F 5A 69 01` i 248 zer. Odpowiedź na tym komputerze to `51 8F 5A 69 01` i 24 zera. Stan ekranu odczytujemy dopiero z odpowiedzi na telemetrię.

Na natywnym Linuksie (Omarchy, `/dev/ttyS0`) po otwarciu portu pierwsza odpowiedź miała 29 zer. Cztery kolejne próby co 0,6 s zwróciły poprawną identyfikację. Dlatego tylko po dokładnie 29 zerach klient linuksowy ponawia identyfikację raz po 0,6 s. Nadal wymaga poprawnego CRC i typu przed wysłaniem telemetrii.

### Żądanie od komputera

| Bajt | Typ | Znaczenie |
|---|---|---|
| 0 | u32 | CRC-32 |
| 4 | u8 | 1 identyfikacja, 2 dane |
| 13, 14 | u8 × 2 | Jednorazowe włączenie, jak wyżej |
| 33, 37, 41, 45 | f32, f32, u32, u32 | CPU %, W, °C, MHz |
| 49, 53, 57, 61 | f32, f32, u32, u32 | GPU %, W, °C, MHz, układ analogiczny do CPU |
| 65, 69 | u32 × 2 | Zajęta i całkowita pamięć w pełnych GiB |
| 81 | u32 | Przypuszczalnie RPM, na tym komputerze bez niezależnej weryfikacji |
| 85 | u32 | Typ sieci z kodu producenta, 2 dla Ethernetu |
| 105 | f32 | Wartość wyświetlana przy TDP, w W |
| 109 | f32 | FPS |
| 117 | u32 | Prawdopodobnie głośność, procent |
| 121, 122 | u8 × 2 | Język 1 dla angielskiego i styl interfejsu |
| 123 | u16 | Rok lokalny |
| 125–130 | u8 × 6 | Miesiąc, dzień, dzień tygodnia (0 niedziela), godzina, minuta, sekunda |
| 131, 132 | u8 × 2 | Styl zegara (0 pierwszy, 1 drugi) i tryb 24-godzinny |
| 133, 149, 165, 197, 209, 221 | ciągi bajtów | Pola pogody zakończone zerem. Pod 133 i 149 do 15 znaków, pod 165 do 31, pod 197, 209 i 221 do 11. Bajty 149 oraz 165 rozpoczynają napisy potwierdzone w prawym górnym rogu zegara |

Pozostałe pola prototyp zeruje. Pole TDP to liczba do narysowania. Zmiana liczby w pakiecie nie jest poleceniem ustawienia limitu mocy procesora.

### Odpowiedź do komputera

| Bajt | Interpretacja |
|---|---|
| 0–3 | CRC otrzymanego ładunku żądania |
| 4–7 | Typ polecenia jako u32 |
| 16–19 | Wersja interfejsu w odpowiedzi typu 2. Odczytano 2 oraz 3 po aktualizacji |
| 20–23, 24–27 | Kod zdarzenia oraz wartość. Odnotowano m.in. kod 3 z wartościami 25 i 48 |
| 28 | Dla telemetrii 0 oznacza wygaszenie, 1 oznacza włączony ekran |

Program nie przekazuje zdarzeń do sterowników ani ustawień Windowsa lub Linuksa.

## Dowody i ograniczenia

Plik frames.json zawiera sześć przykładowych par TX/RX w zapisie szesnastkowym. Wersja do publicznych testów ma zastępcze daty i wartości pomiarów oraz przeliczone sumy kontrolne. Dane w próbce markers odtwarzają wzorzec widoczny na fizycznym panelu. Właściciel potwierdził CPU 34%, 12 W, 3100 MHz, 53°C, GPU 26%, TDP 18 W, RAM 13/31 i 55 FPS.

Po przypadkowym wygaszeniu ekranu odpowiedź typu 2 kończyła się zerem. Po wysłaniu żądania włączenia stan zmienił się na 1, kolejne trzy odpowiedzi potwierdziły zmianę, a użytkownik zobaczył angielski interfejs. W jednym z wcześniejszych testów wykryto zerową odpowiedź. Skrypt odrzuca błędne ramki i może raz powtórzyć identyfikację.

Sprawdzono program w Alpine Linux 6.12.115 w QEMU, z emulowanym DMI i UART 0x3F8. Po teście z symulowanym panelem połączono UART maszyny wirtualnej z rzeczywistym COM1 przez ograniczony most na Windowsie. Fizyczny kontroler potwierdził 2 zapytania identyfikacyjne i 10 ramek telemetrii. Pozostaje sprawdzić wykrywanie sprzętu, uprawnienia, czujniki oraz usługę systemd po natywnym uruchomieniu Linuksa na AM02.

Użytkownik potwierdził zmianę napisu w rogu zegara z „AYANEO AM02” na „HOME LAB NODE 01”. Na UI 3 potwierdził też ruch animacji HOME LAB. [Wyniki testów UI 3](AM02-GIF/WYNIKI.md).

## Drugi zegar i GIF w UI 3

Pierwszy zegar pozostaje fabryczny. W drugim układzie ciemnego motywu ostatnim elementem widoku jest kontrolka AWTK typu `gif` o wymiarach 960 × 400 px. Panel odtwarza lokalny plik `am02lab.gif`. Do ponownego wyboru widoku wystarczy zwykła telemetria z bajtem 131 ustawionym na 1 przed obliczeniem CRC.

Na tym egzemplarzu UI 2 nie odpowiedział na kontrolę pojedynczego zasobu. UI 3 potwierdził odczyt CRC i zapis. Klient ogranicza zapis do animacji HOME LAB oraz drugiego układu zegara. Sprawdza SHA-256 lokalnych plików, CRC32 zasobów panelu, wersję UI i stan podświetlenia. Weryfikacja obejmuje sumy poszczególnych bloków oraz końcową sumę zamkniętego pliku. Zapis układu zaczyna się dopiero po potwierdzeniu całego obrazu. Przywracanie dotyczy układu UI 3. Pakiet nie wgrywa firmware.

## Co wynika z analizy statycznej UI 3

* Drugi zegar co sekundę składa etykietę `labText` ze wzoru `%s    %s    %s%s    %s` i pól 149, 165, 209, 221 i 197, w tej kolejności. Bufor ma 128 bajtów, więc jedna ramka niesie do 79 znaków własnych danych.
* Każdy blok zapisu pliku (typ 9) ustawia `flash_mode`. Zegar po najwyżej sekundzie przechodzi wtedy na stronę aktualizacji, a potem statystyk. Kasuje to dopiero telemetria. Okresowe wysyłanie obrazów wyrzucałoby więc użytkownika z zegara.
* Strona aktualizacji pamięta numer tylko jednego licznika. Na panelu, który był już używany, potrafi otworzyć się kilka razy podczas jednego zapisu. Pozostałe liczniki otwierają potem statystyki co sekundę, aż do restartu interfejsu. Błąd wystąpił na fizycznym panelu 17 grudnia 2026 i odtwarza się w symulacji. Restart interfejsu go usunął, co potwierdził właściciel. Dlatego `ekran.py` po każdym zapisie wysyła polecenie 13.
* Polecenie 13 bez parametrów wykonuje `S99runOnUi stop` i `start`. Restartuje sam program graficzny i niczego nie zapisuje. Odpowiedź przychodzi dopiero po wykonaniu skryptów.
* Zestaw funkcji bibliotek odpowiada AWTK z około 1 listopada 2022. Układy mogą zawierać skrypty fscript w `on:window_open` i `on:timer`. Nie ma jeszcze `widget_get_child`. Zmienna `var` w gałęzi, która się nie wykonała, kończy się naruszeniem pamięci.
* Styl `bg_image` przyjmuje wycinek obrazka, na przykład `plik#xywh(0,400,184,184)`. Niepoprawny zapis wycinka przerywa cały program. Wycinek poza obrazkiem jest tylko pomijany.
* Font tekstowy to SourceHanSansCN. Spośród polskich znaków spodziewamy się w nim tylko ó i ń.

Widoki Doba, Sygnał i Zmiana korzystają z tych pól jako kanału danych. Ramki opisują nagłówki [doba.py](doba.py), [sygnal.py](sygnal.py) i [zmiana.py](zmiana.py), a rysuje je skrypt z [build-widoki.py](AM02-GIF/badania/build-widoki.py).
