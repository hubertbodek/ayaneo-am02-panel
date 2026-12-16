# AYANEO AM02 · HOME LAB · 16 grudnia 2026

## Co jest na urządzeniu

Ekranik AM02 potwierdził zmianę UI 2 na UI 3, a następnie odczyt plików. Na panel trafił oryginalny pakiet aktualizacji AYANEO i osobno dwa pliki danych. Instalator EXE producenta nie był uruchamiany na komputerze.

| Element | Przed zmianą wyglądu | Odczyt po zapisie |
|---|---|---|
| Pierwszy zegar UI 3, motyw ciemny | `7eda04ac` | `7eda04ac` |
| Drugi zegar UI 3, motyw ciemny | `758bbbb4` | `ea24fcc7` |
| `images/xx/am02lab.gif` | `00000000` | `031829e3` |

Wartości w tabeli to CRC32. Kopia oryginalnego układu UI 3 do przywracania pochodzi z pobranego pakietu. Jej suma zgadzała się z odczytem panelu przed zmianą. Zasób GIF ma 154 558 bajtów. Wysyłanie GIF-a wymagało jednego powtórzenia bloku. Po instalacji Windows i maszyna wirtualna z Linuksem niezależnie odczytały te same sumy.

## Wyniki prób

| Środowisko | Zakres | Wynik |
|---|---|---|
| Windows na AM02, fizyczny COM1 | Wgranie plików, kontrola CRC i wybór drugiego zegara | Pliki zgodne, 14 potwierdzeń telemetrii w ostatniej próbie |
| Jądro Omarchy w QEMU, wirtualny UART połączony przez Windows z fizycznym COM1 | Odczyt trzech sum, wybór pierwszego i drugiego zegara | 3 potwierdzenia dla każdego trybu |
| Jądro Omarchy w QEMU, odbiornik ARM w emulatorze | Wgranie GIF-a, obsługa błędu bloku, zmiana widoku i odtworzenie oryginału | Wszystkie kroki zakończone poprawnie |
| Procedury ARM z bibliotek UI 3 w emulatorze | Dekodowanie GIF-a i odczyt obu układów AWTK | Zgodne piksele i czasy 12 klatek, oryginał odtworzony bajt w bajt |

Do testów posłużył obraz `omarchy-4.6.1-x86.iso` o SHA-256 `9421056d1963885737e2748ccd8e4c64776a04c335588c8dd70c97b621d4a594`. Użyto jądra `vmlinuz-linux-omarchy` 7.3.6-17-omarchy i minimalnego środowiska w RAM z Pythonem 3.12.16 z Alpine. Wirtualna maszyna działała bez dysku komputera. Fizyczny port otwierał Windows. Bezpośredni dostęp do sprzętu po uruchomieniu z pendrive'a oraz zapis plików na fizycznym panelu z Linuksa pozostają do sprawdzenia.

**Test na obudowie po nocy.** Rano po wyjściu z Modern Standby ekranik pokazywał duży kalendarz i pierwszy zegar. Wszystkie trzy sumy plików pozostały prawidłowe. Ponowne wybranie trybu 2 w Windows i powrót ze statystyk do widoku zegara wystarczyły. Właściciel odczytał HOME LAB i potwierdził ruch zielonej grafiki. Test nie rozstrzyga, co dokładnie zmieniło tryb ani czy wybór przetrwa całkowite odłączenie zasilania. Jeśli zegar wróci, skorzystaj z [instrukcji wyboru widoku](START.md).

## Historia instalacji

W UI 2 kontrola sum pojedynczych zasobów trzykrotnie nie zwróciła odpowiedzi. Kontrola całego pakietu odpowiadała. Za zgodą właściciela zainstalowano fabryczny pakiet UI 3 wyłącznie na ekraniku. Pierwszą próbę przerwano przy błędnej odpowiedzi bloku. Pierwszy pełny transfer zakończył się sumą `350c4384` i został odrzucony przed instalacją. Po zmianie wielkości bloków i przerw między fragmentami panel dwukrotnie potwierdził CRC32 `f1fbe75c` dla wszystkich 5 384 973 bajtów. Po instalacji odpowiedź telemetryczna wskazała UI 3 oraz włączone podświetlenie.

Pakiet fabryczny był pobrany z pozycji TINY_SCREEN [katalogu aktualizacji AYANEO](https://ayaneo-1305909189.cos.accelerate.myqcloud.com/Space2DriverInfo/AYANEO%20REMAKE%20Retro%20Mini%20PC%20AM02/update.json). Oznaczenie w katalogu w czasie badania wynosiło 0.0.0.0. Wersję 3 potwierdzono z odpowiedzi samego urządzenia.

| Plik odniesienia | SHA-256 |
|---|---|
| Oryginalny ZIP AYANEO | `d98813428812ed2ae9a48291a75b0c51e50f23a2e984f8729e7db55e317528c5` |
| Fabryczny release.7z | `bb9f78fe6e09c5ebc8ceac0c36751fdb55229477df68d0ad4633b3d615f97b7f` |
| Fabryczny clock-stock.bin | `69c967b6da908d97884460da255e626a8833a3ab2112463f420eef61dc483ee7` |
| Zmieniony clock-gif.bin | `fca0d0be17db65d0f167f5c21368d05b5402e77968dbf45c90efab91049e5c9d` |
| AM02-home-lab.gif | `d4351d474558b9ad1591f5723876ad39fca28a92a5edb786b761fdf0e4706cc5` |

Zestaw jest przeznaczony dla tego AM02 z tym wydaniem UI 3. Skrót do przywracania odtwarza układ drugiego zegara. Nie mamy kopii UI 2. Żadna z komend pakietu użytkownika nie uruchamia aktualizacji firmware.
