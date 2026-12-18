<!-- lang:en -->

Internal locale helper that keeps the English UI working through Dota 2's `dota_dutch` override folder.

- Enabled automatically when the game language is set to English.
- Copies `*_english.*` localization files into the pak as `*_dutch.*` and backs up/replaces loose locale files on disk.
- Uninstalling restores the loose localization files from `backup/#English Fix`.

<!-- lang:ru -->

Внутренний помощник локализации, поддерживающий английский интерфейс через папку `dota_dutch`.

- Включается автоматически, когда язык игры — английский.
- Копирует файлы локализации `*_english.*` в пак как `*_dutch.*` и заменяет отдельные файлы на диске с резервной копией.
- Удаление восстанавливает файлы локализации из `backup/#English Fix`.
