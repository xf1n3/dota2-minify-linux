<!-- lang:en -->

Changes the Dota 2 cursor size and optionally converts an Xcursor theme into Dota's cursor files.

- **Cursor size** sets `cl_cursor_scale` and **Auto-scale cursor with resolution** controls `cl_auto_cursor_scale` in `game/dota/cfg/autoexec.cfg`; press **Apply patch** to update them.
- **Xcursor theme name or folder** can be a theme name (for example `catppuccin-latte-dark-cursors`), a theme root or its `cursors` folder; press **Choose Xcursor theme folder** to pick one.
- **Cursor art zoom** changes the internal size of the converted arrow for every cursor size.
- Theme conversion needs `python-pillow` and `xcur2png`; original cursor files are backed up in `backup/Custom Cursor` and restored on uninstall.
- Dota 2 must be restarted after patching for cursor size or theme changes to take effect.

<!-- lang:ru -->

Меняет размер курсора Dota 2 и при желании конвертирует тему Xcursor в файлы курсоров Dota.

- **Размер курсора** задаёт `cl_cursor_scale`, а **Автомасштаб курсора под разрешение** управляет `cl_auto_cursor_scale` в `game/dota/cfg/autoexec.cfg`; нажмите **Применить патч**, чтобы обновить их.
- **Название или папка темы Xcursor** может быть названием темы (например `catppuccin-latte-dark-cursors`), корнем темы или папкой `cursors`; нажмите **Выбрать папку темы Xcursor**, чтобы указать её.
- **Масштаб изображения курсора** меняет внутренний размер конвертируемой стрелки для всех размеров курсора.
- Для конвертации темы нужны `python-pillow` и `xcur2png`; оригинальные файлы курсоров сохраняются в `backup/Custom Cursor` и восстанавливаются при удалении.
- После патча Dota 2 нужно полностью перезапустить, чтобы изменились размер курсора или тема.
