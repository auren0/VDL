# vdl

Красивый CLI-загрузчик видео для YouTube, TikTok, Instagram, X, Reddit, Vimeo,
Twitch и ещё 1000+ сайтов. Работает на `yt-dlp`, рисует нормальный прогресс-бар
и умеет качать плейлисты, звук, субтитры и обложки.

```
  ██╗   ██╗ ██████╗  ██╗
  ██║   ██║ ██╔══██╗ ██║
  ██║   ██║ ██║  ██║ ██║
  ╚██╗ ██╔╝ ██║  ██║ ██║
   ╚████╔╝  ██████╔╝ ███████╗
    ╚═══╝   ╚═════╝  ╚══════╝
  video downloader for the whole internet
```

## Установка

Нужен Python 3.10+ (проверено на 3.15). Windows, Linux и macOS.

### Windows

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1
```

Запуск без активации окружения:

```powershell
.\vdl.cmd https://youtu.be/VIDEO
```

Или активировать venv и пользоваться командой `vdl`:

```powershell
.\.venv\Scripts\Activate.ps1
vdl https://youtu.be/VIDEO
```

### Linux / macOS

```bash
./install.sh
vdl "https://youtu.be/VIDEO"
```

Установщик создаёт ссылку `~/.local/bin/vdl`, поэтому команда `vdl` работает из
любой папки без активации venv. Повторный запуск безопасен; чужой файл
`~/.local/bin/vdl` не перезаписывается. Если `~/.local/bin` нет в `PATH`,
установщик покажет команду для вашей оболочки. Если перенесёте папку проекта,
удалите `.venv` и старую ссылку и запустите установку снова.

Если `python3 -m venv` падает в Debian/Ubuntu:

```bash
sudo apt install python3-venv
```

Зависимости: `yt-dlp` (движок), `rich` (интерфейс), `imageio-ffmpeg`
(ffmpeg для склейки и конвертации — скачивать отдельно не нужно). На Linux
обычный `ffmpeg` из репозитория тоже подхватится автоматически и даст
встраивание обложек.

## Быстрый старт

```powershell
vdl https://youtu.be/VIDEO                      # лучшее качество в ~/Downloads
vdl URL -i                                      # выбрать качество/аудио/битрейт
vdl URL -q 1080 -o D:\Video                     # до 1080p в свою папку
vdl URL -a --audio-format m4a --audio-quality 320
vdl URL --playlist                              # весь плейлист
vdl URL -s                                      # посмотреть инфо, ничего не качать
vdl URL -F                                      # все доступные форматы
vdl URL --cookies-from-browser chrome           # одолжить логин из браузера
vdl                                             # интерактивный режим
```

В интерактивном режиме (`vdl` без аргументов) после вставки ссылки
открывается меню:

```
Download options
  0  keep current (best quality · mp4/mkv)
  1  video · best quality
  2  video · choose resolution
  3  audio · mp3
  4  audio · m4a (AAC)
  5  audio · opus
  6  audio · flac (lossless)
  7  audio · wav (uncompressed)
  8  custom yt-dlp format selector

  choose (0) ›
```

Выбираешь `2` — получаешь список разрешений, выбираешь `3` — затем формат
и битрейт (320/256/192/128/96 kbps или best VBR). Enter оставляет текущий
вариант, так что для быстрой загрузки достаточно нажать Enter два раза.
Выбор запоминается до конца сессии.

Можно передать несколько ссылок сразу — они скачаются по очереди, а с
`-j 3` — параллельно:

```powershell
vdl URL1 URL2 URL3 -j 3
```

## Что умеет

- **Автоопределение площадки** — YouTube, TikTok, Instagram, X, Facebook,
  Reddit, Vimeo, Twitch, VK, Rutube, Bilibili, SoundCloud и другие.
- **Выбор качества** — от `2160p` до `360p`, `best` / `worst`.
- **Интерактивный мастер** — при загрузке выбираешь видео/аудио, разрешение,
  формат и битрейт (320/256/192/128/96 kbps или best VBR).
- **Только звук** — `mp3`, `m4a`, `opus`, `wav`, `flac`, битрейт на выбор.
- **Плейлисты и каналы** — с прогрессом по каждому видео.
- **Метаданные, обложки, субтитры**, режим `--compat` (H.264/AAC MP4,
  который играет везде).
- **Параллельные загрузки** и лимит скорости (`--rate-limit 5M`).
- **Cookies из браузера** для приватного, возрастного и login-only контента.
- **Архив** (`--archive`) — повторный запуск пропускает уже скачанное.
- **Понятные ошибки** вместо простыни из yt-dlp, с подсказкой, что делать.
- **`vdl --update`** — обновляет движок, когда сайты что-то меняют.

## Полезные ключи

| Ключ | Что делает |
| --- | --- |
| `-q, --quality HEIGHT` | `best`, `2160`, `1440`, `1080`, `720`, `480`, `360`, `worst` |
| `-a, --audio` | только звук + конвертация через ffmpeg |
| `--audio-format` | `mp3` (по умолчанию), `m4a`, `opus`, `wav`, `flac` |
| `--audio-quality` | битрейт в kbps (`320`, `256`, `192`…) или `0` = best VBR |
| `-i, --ask` | спросить качество/формат/битрейт перед загрузкой |
| `-f, --format` | сырой селектор форматов yt-dlp |
| `--playlist` | качать все видео плейлиста/канала |
| `-o, --output` | папка назначения (по умолчанию `~/Downloads`) |
| `--filename` | свой шаблон имени файла |
| `-s, --info` | показать информацию и выйти |
| `-F, --formats` | список форматов |
| `--subs`, `--subs-lang` | субтитры и языки (`en,ru` по умолчанию) |
| `--thumbnail` | обложка (встраивается, если есть `ffprobe`) |
| `--metadata` | записать метаданные |
| `--compat` | приоритет H.264/AAC MP4 |
| `--cookies-from-browser` | `chrome`, `edge`, `firefox`, `brave`, `opera`, `vivaldi`… |
| `--cookies FILE` | свой `cookies.txt` |
| `--proxy`, `--rate-limit` | прокси и ограничение скорости |
| `-j, --jobs N` | скачивать N ссылок параллельно |
| `--archive` | пропускать уже скачанное |
| `--update` | обновить yt-dlp |
| `-v, --verbose` | логи yt-dlp |

Полный список: `vdl --help`.

## Ограничения

Это честный список того, что не сработает «из коробки»:

1. **Приватное, возрастное и login-only.** Instagram, часть TikTok, приватные
   видео YouTube и закрытые каналы требуют авторизации. Решение:
   `--cookies-from-browser chrome` (или `edge`/`firefox`), браузер лучше закрыть.
2. **Проверка «вы не робот» на YouTube.** Если YouTube просит подтвердить
   вход, помогут те же cookies из браузера. На «серверных» IP (VPS) YouTube
   часто блокирует загрузку сильнее.
3. **DRM-сервисы.** Netflix, Disney+, Spotify и подобные не поддерживаются —
   yt-dlp не обходит DRM. Это осознанно.
4. **Геоблокировки.** Нужен `--proxy` в разрешённой стране.
5. **Live-стримы.** Скачивать можно, но поведение зависит от площадки;
   завершённые эфиры качаются как обычные видео.
6. **ffprobe.** В комплекте с `imageio-ffmpeg` идёт только `ffmpeg`. Склейка
   видео и конвертация звука работают, а вот **встраивание обложки** требует
   полноценный ffmpeg (`winget install Gyan.FFmpeg` на Windows,
   `sudo apt install ffmpeg` на Debian/Ubuntu); без него обложка сохранится
   отдельным файлом.
7. **Сайты меняются.** Если что-то перестало качаться — сначала
   `vdl --update`. yt-dlp обновляется очень часто.
8. **Очень длинные названия** обрезаются (лимит Windows на путь), полный
   заголовок всегда виден в `-s`.
9. **Права.** Скачивай только то, что имеешь право скачивать, и соблюдай
   условия площадок.

## Если TikTok просит логин

Ошибка вида:

```
This post may not be comfortable for some audiences. Log in for access.
```

означает, что TikTok пометил видео как sensitive/18+ и отдаёт его только
авторизованному пользователю. Загрузчик тут ни при чём — нужны cookies:

1. Войди в TikTok в браузере (Chrome, Edge или Firefox).
2. Полностью закрой браузер — Chrome/Edge иногда держат базу cookies открытой.
3. Запусти загрузку с cookies:

```powershell
.\vdl.cmd "https://www.tiktok.com/@user/video/123" --cookies-from-browser chrome
```

Для Firefox:

```powershell
.\vdl.cmd "URL" --cookies-from-browser firefox
```

Если в браузере несколько профилей:

```powershell
.\vdl.cmd "URL" --cookies-from-browser "chrome:Profile 1"
```

Если Chrome не даёт прочитать cookies (шифрование/блокировка), проще всего
экспортировать их расширением вроде **Get cookies.txt LOCALLY** и передать файл:

```powershell
.\vdl.cmd "URL" --cookies cookies.txt
```

Cookies читаются локально и уходят только на сам сайт.

## Структура

```
vdl/
  cli.py         аргументы, интерактивный режим, батчи
  downloader.py  yt-dlp, форматы, прогресс, человеческие ошибки
  platforms.py   определение площадки и нормализация ссылок
  ui.py          баннер, панели, таблицы, прогресс-бар
  wizard.py      интерактивный выбор качества / аудио / битрейта
install.ps1      установка на Windows
install.sh       установка на Linux / macOS
vdl.cmd          запуск на Windows
vdl.sh           запуск на Linux / macOS
```

## Лицензия

MIT. Движок — [yt-dlp](https://github.com/yt-dlp/yt-dlp).
