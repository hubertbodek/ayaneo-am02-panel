# Ekran obudowy AYANEO AM02

Program do odświeżania fabrycznego panelu bez AYASpace. Działa z Pythonem 3.9 lub nowszym, wyłącznie na bibliotece standardowej. Używa wbudowanego UART. Nie potrzebuje środowiska graficznego, więc może pracować na serwerze bez monitora.

[English](README.md)

**Przed zmianą systemu** skopiuj projekt na zewnętrzny nośnik. Sprawdź program z uruchomionego z USB Linuksa. Zachowaj też kopię własnych danych. Dołączone narzędzia nie instalują Linuksa, nie zmieniają partycji i nie aktualizują firmware.

## Animacja HOME LAB na UI 3

![Animacja HOME LAB na drugim zegarze](AM02-GIF/AM02-home-lab.gif)

[Instrukcja i przywracanie zegara](AM02-GIF/START.md) · [Wyniki testów](AM02-GIF/WYNIKI.md)

Na AM02 z już wgraną animacją zatrzymaj inny program korzystający z portu, w tym usługę `am02-panel`, jeśli działa. W systemie Omarchy z katalogu repozytorium wykonaj kolejno sprawdzenie plików lokalnych, odczyt sum z urządzenia i wybór drugiego zegara.

```bash
python3 -I -B AM02-GIF/ekran.py test
sudo python3 -I -B AM02-GIF/ekran.py stan
sudo python3 -I -B AM02-GIF/ekran.py gif --sekundy 60
```

W Windows uruchom [Pokaz-GIF.cmd](AM02-GIF/Pokaz-GIF.cmd). Jeśli widzisz statystyki, przesuń palcem do zegara. Po wybudzeniu może wrócić pierwszy zegar. Wtedy powtórz wybór GIF-a. Samo przełączanie widoku nie zapisuje plików w panelu. Program `am02.py` i jego usługa systemd wybierają pierwszy zegar.

**Tylko dla zgodnego UI 3.** Przed pierwszą instalacją przeczytaj [opis trwałego zapisu](AM02-GIF/START.md). Polecenia `wgraj` i `przywroc` modyfikują pliki w panelu bez dodatkowego pytania w terminalu. Program nie aktualizuje UI 2.

## Windows

* **Panel-Windows.cmd** uruchamia dane na żywo. Jeśli ekran jest wygaszony, program włączy go jednorazowo. Pozostaw okno otwarte. Ctrl+C zatrzymuje odświeżanie i zwalnia COM1.
* **Wlacz-ekran.cmd** sprawdza ekran, włącza go w razie potrzeby i kończy pracę. Jeśli narzędzie do odświeżania już działa, zatrzymaj je najpierw przez Ctrl+C.
* Oba pliki szukają py.exe lub python.exe. Zmienna AM02_PYTHON pozwala podać pełną ścieżkę do python.exe. Pliki muszą pozostać razem w rozpakowanym katalogu.
* Program nie uruchamia się sam po restarcie Windows. Jeżeli nowsze AYASpace obsługuje ekran i blokuje COM1, zamknij je przez ikonę w zasobniku. Nie uruchamiaj dwóch programów do panelu naraz.

Panel dostaje prawdziwe obciążenie CPU, RAM i lokalny czas. Przy małym obciążeniu wynik CPU może zaokrąglać się do 0%. Wyświetlane 31 GiB przy zainstalowanych 32 GB wynika z pamięci widocznej w systemie i zaokrąglenia w dół. Po zatrzymaniu programu odczyty mogą zamarznąć lub wrócić do zera.

## Pierwsze uruchomienie na Linuksie

Po uruchomieniu Linuksa z pendrive’a otwórz terminal w katalogu z plikami. Python 3 musi być dostępny w tej sesji. Na Archu pakiet nazywa się `python`. Zacznij bez podłączania się do portu.

```bash
python3 -B test_am02.py
python3 -B test_doba.py
python3 -B test_widoki.py
python3 -B am02.py --preview
python3 -B am02.py --check
```

Oczekiwany wynik ostatniej komendy to AYANEO AM02 i port, najczęściej `/dev/ttyS0`. Skrypt dopuszcza tylko aktywny port pod adresem sprzętowym `0x3F8` na AM02. Jeśli wykryje inny model, port używany przez konsolę albo brak właściwego UART, zatrzyma się.

Dopiero po tym sprawdzeniu przeprowadź test fizyczny. Jeśli program ma dostęp do urządzenia, pomiń `sudo`. Przed wykonaniem poniższych komend zatrzymaj inne programy używające tego UART. W przypadku konsoli szeregowej lub aktywnego serial-getty nie używaj tego portu równolegle.

```bash
sudo python3 -I -B am02.py --probe
sudo python3 -I -B am02.py --run --wake --seconds 30 --status status.txt
```

Prawidłowa odpowiedź na identyfikację ma 29 bajtów i zaczyna się od `51 8f 5a 69 01`. W trakcie testu oczekuj `panel ON`, kolejnych potwierdzeń `ACK`, aktualnego czasu oraz pamięci RAM. Po udanym teście możesz uruchomić polecenie bez `--seconds 30`, aż do Ctrl+C. Polecenie `sudo python3 -I -B am02.py --wake` służy wyłącznie do jednorazowej aktualizacji i ewentualnego włączenia ekranu.

Linux próbuje dodatkowo pobrać średnie taktowanie CPU, temperaturę CPU z k10temp oraz obciążenie, temperaturę i taktowanie GPU z amdgpu. Dostępność zależy od czujników w sysfs. FPS, moc, TDP, obroty i inne pola bez rzeczywistego źródła danych pozostają zerowe. Nie oznacza to, że wentylator stoi. Program nie steruje chłodzeniem ani mocą.

## Własny tekst

Skopiuj status.example.txt do status.txt obok skryptu i edytuj swoją kopię. Git ignoruje plik status.txt. Przy pracy w usłudze użyj `/etc/am02/status.txt`. Skrypt czyta plik przy każdej aktualizacji. Na tym AM02 **druga i trzecia linia** pojawiają się u góry po prawej stronie zegara. Potwierdzono to zmianą „AYANEO AM02” na „HOME LAB NODE 01”. Dla pierwszej linii nie ustalono widocznego miejsca. Zachowaj ją, żeby zachować pozycje pozostałych napisów.

Każda linia mieści do 15 znaków ASCII w ramce. Panel może wizualnie skracać tekst. Najlepiej użyć krótkich etykiet bez polskich znaków. Program zastępuje znaki spoza ASCII znakiem zapytania. Możesz użyć poniższych zmiennych, również w połączeniu z tekstem.

| Zmienna | Przykładowy wynik |
|---|---|
| `{cpu}` | 34% |
| `{ram}` | 13/31G |
| `{up}` | 2d 03h |
| `{os}` | LINUX |

Żeby zobaczyć obciążenie i RAM przy zegarze, skopiuj zawartość `status-live.txt` do `status.txt`. Aby zobaczyć czas pracy, wpisz w drugiej linii `HOME LAB`, a w trzeciej `UP {up}`. W Linuksie możesz sprawdzić wynik bez wysyłania danych poleceniem `python3 am02.py --preview --status status.txt`.

Zewnętrzny skrypt może podmieniać plik z prawdziwym statusem. Nie wpisuj do niego kluczy, tokenów ani poufnych nazw zadań. Program niczego nie wysyła do internetu. Obsługa dotyku jest obserwacyjna. Opcja `--events` wypisuje zdarzenia, bez wykonywania poleceń z panelu.

## Zegar z T3 Code

Na pierwszym zegarze górny napis pokazuje stan lokalnego serwera. Dolny co 5 sekund zmienia się między CPU, RAM i czasem pracy komputera. Jeśli widzisz stronę statystyk, przesuń palcem do zegara. Podgląd bez otwierania portu działa również przy aktywnej usłudze.

```bash
python3 -I -B am02.py --preview --t3 "$HOME/.t3/userdata"
```

| Napis | Znaczenie |
|---|---|
| `T3 IDLE` | Serwer odpowiada, brak aktywnych zadań. |
| `T3 RUN 2` | Dwa uruchamiane lub wykonywane zadania agentów. |
| `T3 WAIT 1` | Jedno zadanie oczekuje, np. na odpowiedź użytkownika. |
| `T3 Q 1` | Jedno zadanie czeka w kolejce. |
| `T3 OFF` | Brak pliku uruchomieniowego lub odpowiedzi serwera. |
| `T3 ?` | Nie udało się odczytać stanu, np. po zmianie schematu SQLite. |

Przy różnych stanach pierwszeństwo ma RUN, potem WAIT i Q. Licznik obejmuje wszystkie projekty w tej instancji T3 i podagentów bez własnego wątku. Skrypt co około 3 sekundy sprawdza lokalne API na 127.0.0.1 i odczytuje liczniki z `statev2.sqlite` w trybie tylko do odczytu. Nie pobiera treści rozmów. Sprawdzone z T3 Code 0.1.16. Tryb `--t3` działa zamiennie z `--status`.

### Widoki ekraniku

* **doba** to wykres pracy agentów z ostatnich sześciu godzin. Słupek to zadanie, jego wysokość to czas pracy. Claude rysuje się nad osią, pozostali agenci pod nią. Na prawo od czerwonej kreski widać, kto pracuje i od kiedy. Czerwone pole oznacza agenta, który czeka na odpowiedź, zielone zadania skończone i jeszcze nieotwarte.
* **sygnal** zamienia cały ekran w lampkę. Ciemny ekran oznacza, że agenci pracują albo nic się nie dzieje. Zielony oznacza zadania skończone i jeszcze nieotwarte. Pomarańczowy oznacza agenta, który czeka na odpowiedź, a ciemniejszy pasek wypełnia ekran w 15 minut.
* **zmiana** to biuro w pikselach. Lis to Claude, żaba Codex, sowa agy. Zapalona lampa i czas pod biurkiem mówią, kto pracuje i od kiedy. Skończone i nieotwarte zadania rosną na biurku jako stos kartek. Agent, który czeka na odpowiedź, podchodzi do okna i macha. Za oknem jest dzień albo noc, zależnie od pory roku.

Po 22:00, gdy nic nie działa, widoki przygasają. Na panel nie trafiają tytuły wątków ani nazwy projektów.

Widoki wymagają UI 3 i jednorazowego wgrania układu drugiego zegara oraz obrazka widoku Zmiana. Zapis jest trwały i zastępuje układ HOME LAB, jeśli był wgrany. Przeczytaj najpierw [opis zapisu i przywracania](AM02-GIF/START.md). Potem panel dostaje już tylko zwykłą telemetrię.

```bash
python3 -I -B widoki.py sygnal
python3 -I -B am02.py --preview --t3 "$HOME/.t3/userdata" --widok "$HOME/.config/am02/widok"
sudo systemctl stop "am02-t3@$USER.service"
sudo python3 -I -B AM02-GIF/ekran.py stan
sudo python3 -I -B AM02-GIF/ekran.py widoki
```

Po instalacji usługi widok zmienia polecenie `ekranik`. Nie wymaga uprawnień administratora ani restartu.

```bash
ekranik          # lista widoków, gwiazdka przy wybranym
ekranik sygnal
ekranik doba
```

Wybór zapisuje się w `~/.config/am02/widok`. Katalog musi istnieć przed startem usługi. Bez niego usługa pokazuje Dobę. Sposób dodania kolejnego widoku opisuje nagłówek [widoki.py](widoki.py).

Usługa `am02-t3@.service` uruchamia te widoki. Bez wgranego układu usuń z niej opcję `--widok` wraz ze ścieżką. Zostanie wtedy opisany wyżej napis na pierwszym zegarze. Do fabrycznego drugiego zegara wraca polecenie `ekran.py przywroc`.

### Usługa

Po sprawdzeniu portu według instrukcji poniżej wybierz jedną usługę dla UART. Wariant T3 zakłada katalog `/home/$USER/.t3/userdata`, grupę `uucp` i port `/dev/ttyS0`. Jeśli używasz już usługi `am02-panel`, wyłącz ją przed zmianą.

```bash
mkdir -p "$HOME/.config/am02"
sudo install -Dm644 -t /usr/local/lib/am02 am02.py doba.py sygnal.py zmiana.py
sudo install -m755 -t /usr/local/lib/am02 widoki.py
sudo ln -sf /usr/local/lib/am02/widoki.py /usr/local/bin/ekranik
sudo install -m644 am02-t3@.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now "am02-t3@$USER.service"
journalctl -u "am02-t3@$USER.service" -b -n 15 --no-pager
```

Po zmianie skryptu zainstaluj go ponownie i wykonaj `sudo systemctl restart "am02-t3@$USER.service"`. Przed ręcznym użyciem UART zatrzymaj usługę przez `sudo systemctl stop "am02-t3@$USER.service"`. Polecenie `sudo systemctl disable --now "am02-t3@$USER.service"` wyłącza też autostart.

## Automatyczny start na Omarchy lub Archu

Ten krok jest opcjonalny. Wykonaj go po udanym teście fizycznym na docelowym Linuksie. Szablon usługi zakłada port `/dev/ttyS0`, grupę `uucp` i interpreter `/usr/bin/python3`. Sprawdź wynik `--check` i uprawnienia urządzenia.

```bash
stat -c '%n %G %a' /dev/ttyS0
systemctl is-active serial-getty@ttyS0.service
```

Jeżeli numer portu jest inny, użyj numeru z `--check` w obu poleceniach i w `DeviceAllow` w pliku usługi. Jeśli port należy do grupy `dialout`, zamień `uucp` na `dialout` w `SupplementaryGroups`. Usługa potrzebuje grupowego dostępu do odczytu i zapisu. Nie nadawaj wszystkim dostępu do portu. W razie aktywnego serial-getty najpierw ustal, czy ta konsola jest potrzebna.

Poniższe polecenia instalują pliki w systemie i włączają usługę. Przy kolejnej instalacji zachowaj własny plik `/etc/am02/status.txt`.

```bash
sudo install -Dm644 am02.py /usr/local/lib/am02/am02.py
sudo install -d -m755 /etc/am02
test -e /etc/am02/status.txt || sudo install -m644 status.example.txt /etc/am02/status.txt
sudo install -m644 am02-panel.service /etc/systemd/system/am02-panel.service
sudo systemctl daemon-reload
sudo systemctl enable --now am02-panel.service
systemctl status am02-panel.service --no-pager
journalctl -u am02-panel.service -b -n 25 --no-pager
```

Usługa działa jako tymczasowy użytkownik systemowy i nie wymaga logowania na pulpit. Po starcie włącza ekran jeden raz, jeśli panel zgłosi stan OFF. Późniejsze ręczne wygaszenie pozostaje w mocy. Do wybudzenia przy aktywnej usłudze użyj `sudo systemctl restart am02-panel.service`. Aby wyłączyć autostart i zwolnić port, wykonaj `sudo systemctl disable --now am02-panel.service`.

## Jeśli wykrywanie się nie powiedzie

Zbierz poniższe informacje. Polecenia nie wysyłają danych na port.

```bash
cat /sys/class/dmi/id/{sys_vendor,product_name,board_name}
cat /sys/class/tty/console/active
grep -H . /sys/class/tty/ttyS*/{port,type,irq,console} 2>/dev/null
sudo cat /proc/tty/driver/serial
```

Sprawdź, czy jądro wykryło UART 0x3F8 i czy jest dostępny dla użytkownika. Przy braku odpowiedzi lub błędzie CRC nie próbuj kolejnych portów na ślepo. Wróć do identyfikacji i porównaj wynik z `frames.json`. Szczegółowa mapa pól, potwierdzone odczyty oraz ograniczenia są w [opisie protokołu](PROTOKOL.md).
