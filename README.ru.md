# SIFT v0.0.1 (Alpha)

| [English](README.md) |

***ВНИМАНИЕ:
Это приложение находится в активной разработке (Альфа-релиз).
Функционал может меняться, и могут встречаться ошибки.
Используйте с осторожностью!***

Интерактивный файловый менеджер SIFT сканирует исходные деревья каталогов,
позволяет вам выбирать файлы и записывает их в размеченный дамп с возможностью
трансформации содержимого.

## Установка

Используйте Python 3.11 или новее, как того требует `pyproject.toml`.

```bash
uv sync
```

Дополнительный пакет `kotlin` устанавливает `tree-sitter-kotlin` и активирует
флаг `--remove-comments` для файлов с расширениями `.kt` и `.kts`
(`pyproject.toml`, `src/sift/core/transforms/kotlin.py`). Ошибки синтаксиса
Kotlin, обнаруженные во время удаления комментариев, сообщаются как ошибки
трансформации по файлам; если отсутствует какая-либо зависимость парсера, SIFT
сообщает, что этот необязательный дополнительный пакет обязателен.

```bash
uv sync --extra kotlin
```

### Уведомление об обновлении кэша

Схема кэша теперь версии 2. Если вы обновляетесь из сборки разработки, удалите
старую базу данных перед использованием нового кэша:

```bash
rm ~/.cache/sift/index.sqlite3
```

Старая схема может вызвать `RuntimeError` с ошибкой несовпадения версии схемы.
Функция `SiftEngine.scan` перехватывает `RuntimeError` инициализации кэша и
сканирует без использования кэша, но удаление старой базы данных предотвращает
использование устаревшего кэша (`cache.py`, `engine_scan.py`). Путь соблюдает
переменную среды `XDG_CACHE_HOME`, если она установлена.

## Быстрый старт

Запись размеченного дампа в стандартный вывод:

```bash
sift ./src --stdout
```

Эта команда печатает запись для каждого найденного файла.

Открытие интерактивного селектора:

```bash
sift-tui ./src
```

TUI (Text User Interface) открывает представление дерева и позволяет вам
выбрать файлы перед созданием дампа. Используйте терминал с поддержкой Unicode
для отображения маркеров выбора.

Восстановление дампа в каталог:

```bash
sift-restore bundle.txt restored/
```

Эта команда записывает каждую запись дампа в `restored/` и сообщает количество
записанных файлов.

## Формат дампа

Каждая запись по умолчанию состоит из открывателя, содержимого и закрывателя:

```text
<<<SIFT:путь>>>
<содержимое><<<END-SIFT>>>
```

По умолчанию шаблон вставляет перевод строки после открывателя и после
закрывателя; разрыв строки перед закрывателем берется из содержимого. Если
содержимое файла содержит стандартный открыватель для его пути или стандартный
закрыватель, SIFT добавляет одинаковый nonce 8-шестнадцатеричных знаков к
обоим маркерам. `make_markers` проверяет полученные маркеры на соответствие
содержимому (`src/sift/markers.py:22-50`).

```text
<<<SIFT:src/main.py>>>
print("hello")
<<<END-SIFT>>>

<<<SIFT:src/markers.py:1a2b3c4d>>>
BASE_CLOSE = "<<<END-SIFT>>>"
print("the closer occurs in this content")
<<<END-SIFT:1a2b3c4d>>>
```

Используйте `--file-format` для настройки каждой записи. Его поля — `{path}`,
`{content}`, `{opener}`, `{closer}` и `{end}`; см. справку CLI ниже.

## Конфигурация

Конфигурация наследуется от встроенных значений по умолчанию, затем от
пользовательского файла, ближайшего файла проекта, переменных среды и
аргументов командной строки (CLI). Пользовательский файл —
`~/.config/sift/siftrc.toml`; файл проекта — ближайший `.sift.toml`. Функция
`load_config` определяет первые четыре уровня, а переопределения CLI
применяются в точке входа (`src/sift/config.py:166-184`,
`src/sift/config.py:187-212`). `XDG_CONFIG_HOME` меняет базовый каталог для
пользовательского файла.

Пример перечисляет все поля в классах данных конфигурации. Комментарии
показывают значения по умолчанию из `ScanConfig`, `DumpConfig`, `CacheConfig`,
`RestoreConfig` и `KeysConfig` (`src/sift/config.py:13-68`). Поскольку TOML не
имеет `null`, для полей, значения по умолчанию которых — `None`, здесь
приведены конкретные примерные значения.

```toml
[scan]
roots = ["src"]                  # default: None
presets = ["base", "python"]     # default: None, resolved to ["base"]
include = ["*.py", "*.pyi"]      # default: None
include_add = []                 # default: []
exclude = []                     # default: None
exclude_add = []                 # default: []
exclude_dirs = [".git", ".hg", ".svn", ".idea", ".gradle", ".venv", "venv", "env", "node_modules", "build", "dist", "target", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", "site-packages"] # default: None
exclude_dirs_add = []            # default: []
respect_gitignore = true         # default: true

[dump]
file_format = "{opener}\n{content}{closer}\n" # default: same value
absolute_paths = false           # default: false
remove_comments = false          # default: false
remove_docs = false              # default: false
compact_json = false             # default: false
strip_leading_whitespace = false # default: false

[cache]
enabled = true                   # default: true
path = "~/.cache/sift/index.sqlite3" # default: None, resolved from XDG

[restore]
force = false                    # default: false

[keys]
toggle = "x"                     # default: "x"
toggle_visibility = "X"          # default: "X"
toggle_extensions = "e"          # default: "e"
toggle_actions = "a"             # default: "a"
toggle_units = "u"               # default: "u"
focus_view_filter = "f"          # default: "f"
focus_selection_filter = "s"     # default: "s"
next_view = "ctrl+tab"           # default: "ctrl+tab"
show_tree = "1"                  # default: "1"
show_table = "2"                 # default: "2"
show_preview = "3"               # default: "3"
show_log = "4"                   # default: "4"
open_preview = "o"               # default: "o"
down_vim = "j"                   # default: "j"
up_vim = "k"                     # default: "k"
down_emacs = "ctrl+n"            # default: "ctrl+n"
up_emacs = "ctrl+p"              # default: "ctrl+p"
tree_left = "h"                  # default: "h"
tree_right = "l"                 # default: "l"
tree_collapse_all = "H"          # default: "H"
preview_wrap = "w"               # default: "w"
quit = "q"                       # default: "q"
```

Поддерживаемые переменные среды — `SIFT_SCAN_PRESETS`, `SIFT_CACHE_PATH` и
`SIFT_NO_CACHE=1` (`src/sift/config.py:177-183`).

`include_add`, `exclude_add` и `exclude_dirs_add` добавляют элементы к
разрешенному пресету или настроенным спискам. Они не заменяют эти списки
(`src/sift/config.py:98-101`). Аргумент CLI `--include`, `--exclude` или
`--exclude-directory` заменяет соответствующее значение, заданное в
конфигурации (`src/sift/config.py:187-212`).

## Пресеты

Имена и шаблоны ниже считываются из `PRESETS` в `src/sift/presets.py:12-21`.

| Пресет       | Файлы или каталоги, заданные пресетом                                                  |
| ------------ | -------------------------------------------------------------------------------------- |
| `base`       | Исключает общие каталоги контроля версий, среды, сборки, кэша, зависимостей и пакетов. |
| `python`     | Включает `*.py` и `*.pyi`.                                                             |
| `javascript` | Включает `*.js`, `*.mjs` и `*.cjs`.                                                    |
| `typescript` | Включает `*.ts` и `*.tsx`.                                                             |
| `android`    | Включает `*.kt`, `*.kts`, `*.java` и `*.xml`.                                          |
| `go`         | Включает `*.go`, `go.mod` и `go.sum`.                                                  |
| `swift`      | Включает `*.swift`.                                                                    |
| `csharp`     | Включает `*.cs` и `*.csproj`.                                                          |

Компонуйте пресеты, указав их имена в `.sift.toml`:

```toml
[scan]
presets = ["base", "python"]
```

Установите `presets = []`, чтобы отключить пресет `base` по умолчанию. Добавьте
явные шаблоны при отключении:

```toml
[scan]
presets = []
include = ["*"]
exclude_dirs = []
```

## Справка CLI

### `sift`

Это дословный вывод команды `uv run sift --help`.

```text
usage: sift [-h] [-o FILE] [--dry-run | --stdout] [--exclude GLOB[,GLOB...]]
            [--exclude-dir GLOB[,GLOB...]] [--include GLOB[,GLOB...]]
            [--file-format TEMPLATE] [--absolute-paths] [--remove-comments]
            [--remove-docs] [--compact-json] [--python-spaces-to-tabs]
            [--python-tabs-to-spaces] [--yaml-to-json] [--json-to-yaml]
            [--strip-leading-whitespace] [--restore DUMP TARGET] [--force]
            [--no-gitignore]
            [DIR ...]

SIFT -- SIFT's Interactive File Trawler. Concatenate selected source files.

positional arguments:
  DIR                   source directories

options:
  -h, --help            show this help message and exit
  -o, --output FILE     output file; required unless --stdout or --dry-run is
                        requested
  --dry-run             list matching files only
  --stdout              write the dump to stdout
  --exclude GLOB[,GLOB...]
  --exclude-dir GLOB[,GLOB...]
  --include GLOB[,GLOB...]
                        only include matching files (default from
                        config/presets)
  --file-format, --separator-format TEMPLATE
                        per-file template with {path}, {content}, {opener},
                        {closer}, and {end} fields
  --absolute-paths, --absolute-path
                        write absolute rather than root-relative file paths
  --remove-comments
  --remove-docs
  --compact-json
  --python-spaces-to-tabs
  --python-tabs-to-spaces
  --yaml-to-json
  --json-to-yaml
  --strip-leading-whitespace
  --restore DUMP TARGET
                        restore files from a SIFT dump into TARGET (ignores
                        DIR arguments)
  --force               with --restore: overwrite existing files (default:
                        refuse)
  --no-gitignore        Do not apply .gitignore rules when scanning files.
```

| Флаг                                           | Значение по умолчанию                      | Использование                                                                                 |
| ---------------------------------------------- | ------------------------------------------ | --------------------------------------------------------------------------------------------- |
| `DIR ...`                                      | Обязательно для сканирования.              | Указывает один или более исходных каталогов.                                                  |
| `-h`, `--help`                                 | Не применимо.                              | Печатает справку и выходит.                                                                   |
| `-o`, `--output FILE`                          | Нет.                                       | Записывает файл дампа; требуется, если не указан `--stdout` или `--dry-run`.                  |
| `--dry-run`                                    | Выключен.                                  | Перечисляет совпадения без записи дампа.                                                      |
| `--stdout`                                     | Выключен.                                  | Записывает дамп в стандартный вывод.                                                          |
| `--exclude GLOB[,GLOB...]`                     | Значение из Config и разрешенного пресета. | Исключает совпадающие файлы.                                                                  |
| `--exclude-dir GLOB[,GLOB...]`                 | Значение из Config и разрешенного пресета. | Исключает совпадающие каталоги.                                                               |
| `--include GLOB[,GLOB...]`                     | Значение из Config и разрешенного пресета. | Ограничивает вывод совпадеющими файлами.                                                      |
| `--file-format`, `--separator-format TEMPLATE` | `DumpConfig.file_format`.                  | Устанавливает шаблон вывода на файл.                                                          |
| `--absolute-paths`, `--absolute-path`          | Выключен.                                  | Использует абсолютные пути в маркерах записи.                                                 |
| `--remove-comments`                            | Выключен.                                  | Удаляет комментарии для поддерживаемых типов файлов.                                          |
| `--remove-docs`                                | Выключен.                                  | Удаляет строки документации или документационные комментарии для поддерживаемых типов файлов. |
| `--compact-json`                               | Выключен.                                  | Удаляет незначительные пробелы из JSON.                                                       |
| `--strip-leading-whitespace`                   | Выключен.                                  | Обрезает начальные пробелы, кроме форматов, обработанных как небезопасные.                    |
| `--restore DUMP TARGET`                        | Не выбран.                                 | Восстанавливает записи из дампа SIFT в TARGET (игнорирует аргументы source directory).        |
| `--force`                                      | Выключен.                                  | Позволяет перезаписывать файлы с помощью `--restore`.                                         |
| `--no-gitignore`                               | Выключен.                                  | Отключает учёт правил `.gitignore` при сканировании файлов.                                   |

Флаги `store_true` по умолчанию равны `false`, а значения по умолчанию для
парсера вывода/шаблонов — `None` (`src/sift/cli.py:33-84`). Команда требует
исходный каталог для сканирования и режим вывода (`src/sift/cli.py:89-107`).

### `sift-tui`

TUI также принимает `--include`, `--exclude` и `--exclude-dir`. Эти повторимые
опции заменяют соответствующие значения в конфигурации или пресете, как
показано в выводе `uv run sift-tui --help` и реализованы в `tui/cli.py:23-43`.

```text
usage: sift-tui [-h] [--include GLOB[,GLOB...]] [--exclude GLOB[,GLOB...]]
                [--exclude-dir GLOB[,GLOB...]] [--debug [LEVEL]]
                [--no-gitignore]
                [DIR ...]

SIFT -- SIFT's Interactive File Trawler.

positional arguments:
  DIR                   source roots (default: from config or current
                        directory)

options:
  -h, --help            show this help message and exit
  --include GLOB[,GLOB...]
                        only include matching files (repeatable; replaces
                        config/preset includes)
  --exclude GLOB[,GLOB...]
                        exclude matching files (repeatable; replaces
                        config/preset excludes)
  --exclude-dir GLOB[,GLOB...]
                        exclude matching directories (repeatable; replaces
                        config/preset excludes)
  --debug [LEVEL]       Enable debug logging (debug, trace). Logs to
                        ~/.cache/sift/sift-debug.log or SIFT_DEBUG_LOG.
  --no-gitignore        Do not apply .gitignore rules when scanning files.
```

### `sift-restore`

Это дословный вывод команды `uv run sift-restore --help`.

```text
usage: sift-restore [-h] [--dry-run] [--force] dump target

Restore files from a SIFT dump into a target directory.

positional arguments:
  dump        SIFT dump file to read
  target      directory to write files into

options:
  -h, --help  show this help message and exit
  --dry-run   list entries without writing anything
  --force     overwrite existing files (default: refuse)
```

| Аргумент или флаг | Значение по умолчанию | Использование                             |
| ----------------- | --------------------- | ----------------------------------------- |
| `dump`            | Обязателен.           | Выбирает дамп для чтения.                 |
| `target`          | Обязателен.           | Выбирает каталог для записи файлов.       |
| `-h`, `--help`    | Не применимо.         | Печатает справку и выходит.               |
| `--dry-run`       | Выключен.             | Печатает пути без записи.                 |
| `--force`         | Выключен.             | Разрешает перезапись существующих файлов. |

Парсер восстановления определяет оба флага как `store_true`, поэтому они равны
`false`, если отсутствуют (`src/sift/restore_cli.py:18-27`).

## Руководство по TUI

Интерфейс имеет левую панель «Расширения» (Extensions), центральные вкладки для
Дерева (Tree), Таблицы (Table), Предпросмотра (Preview) и Журнала (Log), а
также правую панель «Действия» (Actions) с флажками трансформации и кнопкой
`DUMP` (`src/sift/tui/app.py:93-121`, `src/sift/tui/widgets/actions.py:68-73`).
Строка фильтра содержит поля ввода компактного просмотра и выбора, а также
элементы управления добавлением, замещением и удалением; высота этой строки —
одна строка терминала (`src/sift/tui/styles.tcss:11-15`).

Круги выбора показывают `&#9711;` для ничего выбрано, `&#9684;` для частично
выбрано, и `&#9679;` для полностью выбрано. «Ничего» тусклый, «частично»
нормальной яркости, а «полностью» — жирный (`src/sift/tui/format.py:11-16`,
`src/sift/tui/format.py:27-47`). Отдельный выбранный файл выделен жирным
шрифтом; невыбранный файл — тусклым
(`src/sift/tui/widgets/file_table.py:112-125`).

Нажмите заголовки Таблицы `Length` (Длина), `Modified` (Изменен) или `Changed`
(Изменено), чтобы отсортировать таблицу; нажатие на тот же заголовок меняет
текущий порядок (`src/sift/tui/widgets/file_table.py:67-80`,
`src/sift/tui/widgets/file_table.py:167-194`). Заголовки Дерева `Files`
(Файлы), `Length` и `Modified` также сортируют свои строки
(`src/sift/tui/widgets/file_tree.py:160-164`,
`src/sift/tui/widgets/file_tree.py:365-377`). При первоначальном выборе этих
ключей сортировки сначала отображаются большие длины и более новые временные
метки.

Нажмите `DUMP` для открытия модального окна пути вывода. Если путь уже
существует, второе окно спрашивает, хотите ли вы перезаписать его (
`src/sift/tui/app.py:547-559`, `src/sift/tui/app.py:599-605`,
`src/sift/tui/screens/overwrite.py:66-111`).

Предпросмотр показывает сообщение о бинарном файле вместо содержимого, если
обнаруживает  NUL байт в первых 8192 байтах. Он также пропускает текстовые
файлы размером более 512 КБ и отображает их размеры
(`src/sift/core.py:107-119`, `src/sift/tui/widgets/preview.py:39-58`,
`src/sift/tui/format.py:9`).

См. таблицу сочетаний клавиш по ссылке
[Сочетания клавиш TUI](#Сочетания-клавиш-TUI).

## Сочетания клавиш TUI

Эти значения по умолчанию являются полями класса `KeysConfig`
(`src/sift/config.py:45-68`). Настройте привязку по ее имени поля в разделе
`[keys]`.

| Клавиша       | Действие                                                             | Поле `KeysConfig`        |
| ------------- | -------------------------------------------------------------------- | ------------------------ |
| `x`           | Переключать текущий файл или каталог дерева.                         | `toggle`                 |
| `X`           | Переключать видимость для текущего расширения.                       | `toggle_visibility`      |
| `e`           | Показать или скрыть Расширения (Extensions).                         | `toggle_extensions`      |
| `a`           | Показать или скрыть Действия (Actions).                              | `toggle_actions`         |
| `u`           | Переключать человекочитаемые единицы размера.                        | `toggle_units`           |
| `f`           | Сфокусироваться на фильтре просмотра.                                | `focus_view_filter`      |
| `s`           | Сфокусироваться на фильтре выбора.                                   | `focus_selection_filter` |
| `ctrl+tab`    | Переключаться между Деревом и Таблицей.                              | `next_view`              |
| `1`           | Показать Древо (Tree).                                               | `show_tree`              |
| `2`           | Показать Таблицу (Table).                                            | `show_table`             |
| `3`           | Показать Предпросмотр (Preview).                                     | `show_preview`           |
| `4`           | Показать Журнал (Log).                                               | `show_log`               |
| `o`           | Предпросмотр для текущего файла или вернуться на предыдущую вкладку. | `open_preview`           |
| `j`, `ctrl+n` | Перейти вниз в списке.                                               | `down_vim`, `down_emacs` |
| `k`, `ctrl+p` | Перейти вверх в списке.                                              | `up_vim`, `up_emacs`     |
| `h`           | Свернуть текущий каталог дерева или перейти к его родителю.          | `tree_left`              |
| `l`           | Развернуть текущий каталог дерева.                                   | `tree_right`             |
| `H`           | Свернуть все раскрытые каталоги дерева до корня.                     | `tree_collapse_all`      |
| `w`           | Переключать перенос строк Предпросмотра.                             | `preview_wrap`           |
| `q`           | Выход (Quit).                                                        | `quit`                   |

Когда фокус находится на Предпросмотре, клавиши `j`, `k`, `ctrl+n`, `ctrl+p`,
`ctrl+f`, `ctrl+b`, `g`, `G`, `h` и `l` прокручивают его. Обработка прокрутки
предпросмотра реализована в `PreviewPane.on_key`
(`src/sift/tui/widgets/preview.py:64-90`). Нажатие `enter` раскрывает или
сворачивает каталог дерева и переключает выбор файла
(`src/sift/tui/widgets/file_tree.py:345-358`). `ctrl+q` является жестко
закодированным игнорируемым сочетанием клавиш (`src/sift/tui/bindings.py:40`).

## Кэш

Значение по умолчанию — `~/.cache/sift/index.sqlite3`; при установлено
переменная среды `XDG_CACHE_HOME` используется она (`src/sift/cache.py:33-40`).
Схема v2 хранит путь, размер, `mtime_ns`, `ctime_ns`, inode, устройство,
контрольную сумму (checksum), алгоритм контроля суммы и `last_seen`
(`src/sift/cache.py:12-30`). Включен режим WAL для обеспечения возможности
одновременных подключений чтения и записи (`src/sift/cache.py:55-71`).

Контрольная сумма повторно используется, если совпадают размер и `mtime_ns`.
Измененный размер или время модификации очищает сохраненную контрольную сумму,
поэтому следующий запрос пересчитывает SHA-256 (`src/sift/cache.py:97-122`,
`src/sift/cache.py:137-173`). `ctime_ns` сохраняется, но не участвует в этой
проверке инвалидации.

Чтобы сбросить индекс, удалите базу данных или установите `SIFT_NO_CACHE=1` для
отключения кэша. TUI по умолчанию записывает свой журнал сессии в
`~/.cache/sift/session.log`, используя каталог кэша с учетом XDG
(`src/sift/tui/widgets/log_pane.py:42-79`).

## Разработка

Линтинг и форматирование:

```bash
uv run ruff check src/ tests/
uv run ruff format src/ tests/
```

Проверка типов:

```bash
uv run mypy src/sift tests
```

*Примечание: `mypy src/sift tests` проверяет типы исходного кода и тестов.*

Установка pre-commit хуков:

```bash
uv run pre-commit install
```

Запустите набор тестов командой:

```bash
uv run pytest
```

Информацию о фикстурах и схеме тестов см. в [tests/README.ru.md](tests/README.ru.md).
Сведения об архитектуре и контрактах модулей см. в [src/sift/README.ru.md](src/sift/README.ru.md).
