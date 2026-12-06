# Сверка журналов в PostgreSQL

Утилита для проверки журналирования после тестового прогона правил межсетевого экрана. Команды выполняются из корня репозитория. Требуются Python 3.11+, PostgreSQL 16 (можно запустить через Docker Compose) и зависимости из `event_audit/requirements.txt`.

CLI загружает два набора JSONL для выбранного прогона. В ожидаемых результатах у каждой строки есть `case_id` и `action`. В журнале дополнительно требуется уникальный `event_id`. Поддерживаются действия `allow` и `drop`. Повторная загрузка атомарно заменяет данные выбранного прогона. Остальные прогоны сохраняются.

```sh
docker compose up -d --wait database
python -m pip install -r event_audit/requirements.txt
python -m event_audit.audit init
python -m event_audit.audit load demo event_audit/demo/expected.jsonl event_audit/demo/observed.jsonl
python -m event_audit.audit report demo
```

Для своей базы укажи строку подключения в `NGFW_DSN`. Пример использует локальную тестовую базу из `compose.yaml`. Отчёт для демонстрационных данных помечает `deny-udp` как `missing`, а `deny-tcp` как `wrong_action`.

| Статус | Значение |
|---|---|
| `missing` | Для сценария отсутствует запись |
| `wrong_action` | Хотя бы одно записанное действие отличается от ожидаемого |
| `duplicate` | Для сценария зарегистрировано несколько событий |
| `unexpected` | В журнале есть событие для сценария, которого нет в плане |

Проверь повторную загрузку на исправленном наборе:

```sh
python -m event_audit.audit load demo event_audit/demo/expected.jsonl event_audit/demo/observed-fixed.jsonl
python -m event_audit.audit report demo
```

Коды возврата CLI: `0` при успехе, `1` при ошибке входных данных или БД, `2` при расхождениях в отчёте.

**Запуск тестов**

```sh
python -m unittest -v event_audit.test_audit
NGFW_TEST_DSN=postgresql://portfolio:portfolio@127.0.0.1:55432/portfolio python -m unittest -v event_audit.test_audit
```

Для второй команды в PowerShell сначала задай `$env:NGFW_TEST_DSN = 'postgresql://portfolio:portfolio@127.0.0.1:55432/portfolio'`, затем запусти `python -m unittest -v event_audit.test_audit`. Интеграционные тесты создают отдельную транзакционную схему. После завершения работы останови тестовую базу командой `docker compose down`.

В GitHub Actions запускается PostgreSQL из того же Compose-файла. Проверяются импорт, отчёт и оба кода возврата для демонстрационного прогона с расхождениями и после исправления.
