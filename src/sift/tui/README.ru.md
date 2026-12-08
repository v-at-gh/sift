| [English](README.md) |

***ВНИМАНИЕ: Это приложение находится в активной разработке (Альфа-релиз). Функционал может меняться, и могут встречаться ошибки. Используйте с осторожностью!***

# Флоу TUI

`tui/cli.py` считывает опциональные корни и повторимые фильтры сканирования, загружает конфигурацию, применяет переопределения CLI и запускает `SiftApp` (`cli.py:13-64`). `SiftApp` собирает компактную строку фильтрации, левую панель расширений (Extensions pane), центральные вкладки Дерево/Таблица/Предпросмотр/Журнал и правую панель действий (Actions pane) (`app.py:93-121`).

```mermaid
flowchart LR
    CLI[tui/cli.py] --> App[tui/app.py]
    App --> Engine[SiftEngine]
    App --> Extensions[ExtensionsPane]
    App --> Tree[FileTreeView]
    App --> Table[FileTableView]
    App --> Preview[PreviewPane]
    App --> Log[LogPane]
    App --> Actions[ActionsPane]
    Extensions -->|ExtensionToggleRequested| App
    Tree -->|FileToggleRequested, DirectoryToggleRequested| App
    Table -->|FileToggleRequested, CurrentFileChanged, SortChanged| App
    Log -->|LogErrorCountChanged| App
```

Приложение запускает фоновое сканирование и перестраивает свои представления после завершения сканирования (`app.py:125-178`). Виджеты владеют своим состоянием представления (строкой, курсором, расширением, предварительным просмотром или журналом). Они отправляют сообщения предметной области, когда операция требует изменения состояния движка; `SiftApp` обрабатывает эти сообщения и обновляет соответствующие виджеты (`widgets/file_tree.py:283-289`, `widgets/file_table.py:183-199`, `app.py:407-440`).

- `ExtensionsPane` группирует видимые файлы по расширениям и отправляет запросы на видимость расширений (`widgets/extensions.py:51-84`, `widgets/extensions.py:127-146`).
- `FileTreeView` отрисовывает раскрываемые каталоги и файлы и отправляет запросы на выбор файлов или каталогов (`widgets/file_tree.py:93-180`, `widgets/file_tree.py:283-289`).
- `FileTableView` отображает до 1000 видимых файлов и отправляет сообщения о сортировке, выборе и текущем файле (`widgets/file_table.py:20-37`, `widgets/file_table.py:109-125`, `widgets/file_table.py:183-199`).

- `PreviewPane` отображает выделенный файл, если не обнаруживает бинарный файл или файл размером более 512 КБ (`widgets/preview.py:33-58`).
- `LogPane` записывает в видимый журнал и, когда это возможно, в ротируемый файл `session.log` каталога кэша (`widgets/log_pane.py:42-79`).
- `ActionsPane` владеет флажками трансформации для комментариев, документации (docs), JSON и пробелов, а также кнопкой `DUMP` (`widgets/actions.py:68-79`).

Кнопка дампа открывает `DumpModalScreen` для пути вывода. Если этот путь существует, `OverwriteConfirmationScreen` запрашивает подтверждение перед замещением его (`app.py:547-559`, `app.py:599-605`, `screens/overwrite.py:15-64`, `screens/overwrite.py:66-111`). Приложение считывает значения флажков трансформации, строит `DumpOptions` и делегирует запись в `SiftEngine` (`app.py:579-588`, `app.py:661-668`).

Модуль `tui/messages.py` объявляет события для файлов, каталогов, расширений, текущих файлов, сортировки и счетчика журнала. События файлов и каталогов активно обрабатываются приложением, даже если комментарий в модуле помечает их как предстоящую экстракцию (`messages.py:7-11`, `app.py:407-440`).
