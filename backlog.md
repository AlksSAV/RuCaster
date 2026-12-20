# Backlog RuCaster

Баги и задачи, обнаруженные в процессе разработки. Фиксируются по мере нахождения.

## Баги

### B-001. `sources.py`: некорректная проверка существования mountpoint
- **Файл:** `backend/app/api/sources.py`, строка ~47 (`create_source`)
- **Суть:** `if await session.execute(stmt):` — объект результата `execute()` всегда
  истинен, поэтому создание источника всегда получает 400 «mountpoint уже существует».
- **Как в эталоне:** так же, как было исправлено в `auth.py` (B-001-fix): заменить на
  `if (await session.execute(stmt)).scalar_one_or_none():`.
- **Приоритет:** высокий (ломает основной сценарий добавления базы).
- **Статус:** ✅ закрыто (`414fc17`).

### B-002. `security.py`: rate-limit на login никогда не срабатывал
- **Файл:** `backend/app/core/security.py:check_login_lockout`
- **Суть:** `check_login_lockout` при каждой разрешённой проверке обнулял
  `entry["attempts"]`. Реальный поток `/login` — «проверка → попытка», поэтому
  счётчик неудач не мог вырасти до порога: блокировка «5 попыток / 5 мин»
  (обещана в README) не включалась никогда.
- **Как в эталоне:** проверка не должна менять состояние; сброс счётчика —
  только по истечении окна или при успешном входе.
- **Приоритет:** высокий (Brute-force защита отсутствовала).
- **Статус:** ✅ закрыто (этот коммит). `check_login_lockout` стал чистой
  функцией; `record_login_attempt` ведёт скользящее окно `first_at` +
  сброс по успеху/истечении окна. Покрытие: `test_security.py`,
  `test_auth_api.py::TestLogin::test_lockout_*`.

## Доработки MVP (заглушки, помеченные TODO)

### T-001. `get_current_user` / `/api/auth/me` — не читает cookie
- **Файл:** `backend/app/api/auth.py`
- **Суть:** зависимость выбрасывает `NotImplementedError` / 401. Нужен разбор cookie
  `ntrip_session` (JWT) → загрузка пользователя из БД.
- **Блокирует:** все защищённые эндпоинты, привязка владельца к источникам.
- **Статус:** ✅ закрыто (`b48931b`, `ded4d65`). Реализованы `decode_access_token()`,
  `get_optional_user()`, `get_current_user()` и `/me` с `Depends`.

### T-002. Источники: owner захардкожен (`owner_id = "demo-owner"`)
- **Файл:** `backend/app/api/sources.py:create_source`
- **Блокируется:** T-001.
- **Статус:** ✅ закрыто (`3d26e91`). Owner берётся из JWT; `mine`/`editable`
  считаются по совпадению `owner_id` с ID текущего пользователя.

### T-003. Мониторинг возвращает пустые заглушки
- **Файл:** `backend/app/api/monitoring.py`
- **Суть:** `/status`, `/clients`, `/positions`, `/connections`, `/statistics` не
  подключены к `NtripHub`. Нужен общий стор состояния (hub уже хранит сессии).
- **Статус:** ✅ закрыто (`4b6910d`). Все 5 эндпоинтов подключены к `NtripHub`:
  `/status` — источники из БД + `alive` из SOURCE-сессий, клиенты по маунтам;
  `/clients` — активные клиентские сессии (позиции из GGA — T-005);
  `/positions` — координаты из GGA с `age_seconds`;
  `/connections` — кольцевой журнал 200 записей (свежие первыми);
  `/statistics` — накопительная статистика (счётчики + БД).
  Тесты: `test_monitoring.py` (hub-логика, 16) + `test_monitoring_api.py`
  (HTTP-эндпоинты через ASGI-транспорт, 7) — 23 passed.

### T-004. NTRIP: пароль SOURCE не проверялся корректно
- **Файл:** `backend/app/ntrip/hub.py:handle_source`, `backend/app/api/sources.py`
- **Суть:** пароли источников лежали открытым текстом, а сравнение шло через
  `verify_password` (bcrypt) — ни одна база не могла авторизоваться.
- **Статус:** ✅ закрыто (`aa84e4a`). Пароль хешируется bcrypt при создании источника,
  `verify_password` в `hub.py` корректно проверяет.
- **Остаток:** записи, созданные до фикса (plaintext в БД), не авторизуются —
  пересоздать вручную; автоматической миграции нет (см. Q-004).

### T-005. GGA от роверов не парсится из восходящего потока
- **Файл:** `backend/app/ntrip/hub.py:_read_source_stream`
- **Суть:** данные только ретранслировались; вызов `parse_gga`/`parse_rtcm3` не был
  встроен. Из-за этого `/positions` всегда пуст, карта без роверов.
- **Статус:** ✅ закрыто (`1607ca9`). Восходящий поток клиента буферизуется
  (`extract_nmea_lines`), валидный GGA (fix≠0) обновляет `position`/`position_at`
  сессии; `/positions` и `/clients` отдают координаты. RTCM-разбор — вне T-005 (T-009).

### T-006. WebSocket: /ws работает как echo
- **Файл:** `backend/app/main.py:ws_endpoint`
- **Суть:** нет авторизации по JWT и нет push-событий из hub
  (source online/offline, client connected, stats).
- **Статус:** ✅ закрыто. `/ws` авторизуется по cookie `ntrip_session` (JWT),
  при отсутствии/невалидности — close 4401 (фронт не переподключается).
  Из `NtripHub` пушатся события `source_connected/disconnected`,
  `client_connected/disconnected` (текстовые JSON-кадры `{type, data}`);
  ошибки WS не влияют на NTRIP-сессии. Дашборд подписан через `onWs`
  (мгновенный refresh + polling 5 с как fallback), индикатор «● live».

### T-007. Запись статики (records) — заглушки 501
- **Файл:** `backend/app/api/records.py`
- **Суть:** начать запись в `settings.records_dir`, ротация, zip по дням, ретенция.
- **Статус:** ✅ закрыто. `app/services/recorder.py`: `RecordManager` + `Recording`.
  `NtripHub.add_sink/remove_sink` — подписка на чанки потока источника, ошибка
  получателя не рвёт NTRIP. Запись идёт через `asyncio.Queue` (2048 чанков) и
  задачу-писатель `aiofiles`, поэтому диск не тормозит ретрансляцию; при
  переполнении очереди чанки отбрасываются со счётчиком `dropped_chunks`.
  Файлы: `<records_dir>/<mountpoint>/<ГГГГММДД>_<ЧЧММ>.rtcm`, ротация по смене
  календарных суток (UTC). Ретенция — фоновая задача раз в час по дате из имени
  файла (`retention_days`), пустые каталоги удаляются. Менеджер подключён в
  `lifespan`, при shutdown активные записи дописывают очередь и закрывают файлы.
  API: `POST /api/record/{mp}` (владелец/админ, проверка `can_record`, 409 при
  активной записи, лимит `max_record_duration_s`), `GET /api/record` (активные +
  диск + defaults), `DELETE /api/record/{pid}` (владелец/админ), `GET
  /api/record/{mp}` (файлы), `GET /api/record/{mp}/{fname}` (скачивание),
  `GET /api/record/{mp}/day/{date}` (zip за день). Имена файлов валидируются
  регуляркой — выхода за каталог нет. Тесты: `test_records.py` (24).

### T-008. Подмена координат (proxy) — заглушки 501
- **Файл:** `backend/app/api/proxy.py`
- **Суть:** relay/absolute/offset + публикация `<mp>_SHIFTED`/`<mp>_RELAY`.
- **Статус:** ✅ закрыто. `app/services/proxy_service.py`: `ProxyService` —
  реестр подмен, трансформация RTCM и relay-задачи.
  - **absolute** — замена ECEF X/Y/Z (DF025/DF026/DF027) в RTCM 1005/1006;
    остальные поля (номер станции, высота антенны 1006) сохраняются.
    Реализовано битовым сплайсом payload: `pyrtcm.RTCMMessage` неизменяем,
    поэтому пересобираются только три 38-битных поля.
  - **offset** — те же поля + de/dn/du (метры ECEF).
  - **relay** — подключение к внешнему NTRIP-кастеру (Basic-auth), поток
    отдаётся клиентам `<mp>_RELAY` через `NtripHub._broadcast_to_clients`.
  - `transform_chunk()` — потоковая буферизация: RTCM-кадр, разрезанный
    границей чанка, собирается из буфера (иначе клиент получал обрывок);
    кадры пересобираются с корректным CRC-24Q.
  - Оригинальный поток источника не меняется: подмены публикуются на
    отдельные mountpoints, они видны в sourcetable и доступны клиентам
    (авторизация — общий путь `handle_client`).
  - При отключении источника клиенты его SHIFTED-маунтов закрываются
    (`_cleanup_proxy_client_sessions`); relay-маунты не трогаются (их поток
    приходит извне).
  - API: `GET /api/proxy` (свои), `POST /api/proxy` (квота
    `quotas_substitutions`, владелец/админ, 404/403/409/422),
    `DELETE /api/proxy/{pid}`, `GET /api/proxy/{pid}/check-upstream`.
  - Схема БД: `ProxyModel` дополнена полями relay (`relay_host`, `relay_port`,
    `relay_mountpoint`, `relay_user`, `relay_password`); при старте подмены
    восстанавливаются из БД (`_restore_proxies`), relay-задачи перезапускаются.
  - Тесты: `test_proxy.py` (31) — трансформация, буферизация, CRUD/права/квота,
    relay-upstream, sourcetable, закрытие SHIFTED-клиентов. Всего 204 passed.

### T-009. Анализ RTCM-потока не реализован
- **Модуль:** `backend/app/services/` (пусто)
- **Суть:** окно 60 с, счётчики кадров/CRC, типы сообщений, вердикт rtk_ready (pyrtcm).
- **Статус:** ✅ закрыто. `app/services/rtcm_analysis.py`: `RtcmAnalyzer` —
  скользящее окно 60 с (deque), счётчики frames_ok/crc_errors/junk_bytes,
  статистика по типам сообщений (count, rate_hz, avg_size, last_seen),
  категории созвездий, вердикт `rtk_ready` из 5 проверок (координаты станции
  1005/1006, наблюдения MSM/legacy, эфемериды, чистый CRC, источник онлайн).
  `Hub.feed_rtcm` подключён к `_read_source_stream`; API
  `GET /analysis/{mountpoint}` (владелец/админ; 404/403/409).
  Попутно исправлен парсер: RTCM3 CRC — 3 байта (CRC-24Q), а не 2; теперь
  реально валидируется (`crc24q` в `gnss/parsers.py`, сверен с pyrtcm).
  Полное декодирование содержимого (спутники, CNR, ARP станции) — отложено.
  Тесты: `test_rtcm_analysis.py` (17), обновлены `test_gnss.py`.

### T-010. Admin API — заглушки 501
- **Файл:** `backend/app/api/admin.py`
- **Суть:** approve/reject/block/quota + проверка роли admin.
- **Статус:** ✅ закрыто. `require_admin` (роль admin из JWT), список пользователей,
  approve/reject/block/unblock/delete/quota/can-record. Защита: нельзя трогать свою
  учётку; удаление только при отсутствии источников у пользователя (409).

### T-011. Гео-утилиты: remote-station / remote-mountpoints — заглушки
- **Файл:** `backend/app/api/geo.py`
- **Суть:** подключение к внешним кастерам (httpx), чтение sourcetable/1005/1006.
- **Статус:** ✅ закрыто. `app/services/geo.py`: `parse_sourcetable` (NTRIP v1 `STR;`
  и v2 `SOURCELOG;`, координаты DMS+полушарие разбираются через split по `;`),
  `fetch_sourcetable` (httpx GET `/`), `connect_ntrip_source` (TCP GET mountpoint,
  базовая авторизация, чтение RTCM-потока до таймаута), `fetch_station_coords`
  (сначала sourcetable, для GGA/нулевых координат — RTCM 1006/1005 из потока),
  `ecef_to_wgs84` и декодеры 1005/1006 через `pyrtcm` (`RTCMMessage` + `ecef2llh`,
  1006 с высотой антенны). API: `GET /api/remote-mountpoints` (список маунтов с
  координатами), `GET /api/remote-station` (`found/ecef/lat/lon/height`), валидация
  host/port (400), сетевые ошибки → 502, таймаут → 504. Тесты: `test_geo.py` (24),
  кадры 1005/1006 собираются синтетически в раскладке полей pyrtcm.

### T-012. `create_source` не проверяет квоту пользователя
- **Файл:** `backend/app/api/sources.py:create_source`
- **Суть:** `UserModel.quotas_sources` нигде не учитывается — можно создать
  неограниченное число mountpoint'ов. Нужна проверка счётчика источников
  владельца перед вставкой (403 при превышении).
- **Приоритет:** средний.
- **Статус:** ✅ закрыто (`c2a77ab`, `236b366`). Проверка `count >= quota` перед
  вставкой. Покрытие тестами: `test_sources_quota.py`.

## Качество

### Q-001. Тесты покрывают только `gnss/parsers`
- Добавить: API (httpx AsyncClient + tmp SQLite), NTRIP (сокеты), hub-рассылку,
  security (bcrypt/JWT/лок-аут).
- **Важно:** `get_current_user` / `get_optional_user` / `decode_access_token` и
  права на `sources` (T-001, T-002, T-004) закрыты без тестов — проверка только
  ruff + импорт. Приоритет вырос: эти пути надо покрыть в первую очередь.
- **Статус:** ✅ закрыто. Покрыто:
  - `test_security.py` — bcrypt, JWT (в т.ч. просрочка/чужой секрет), лок-аут;
    обнаружен и исправлен B-002 (rate-limit не срабатывал).
  - `test_auth_api.py` — register/login/logout/me через httpx + tmp SQLite,
    реальные `get_current_user`/`get_optional_user` (cookie → JWT → БД),
    лок-аут по IP на 5 попытках.
  - `test_ntrip_server.py` — `parse_basic_auth`, `build_sourcetable`,
    `_handle_client`/`_dispatch` (SOURCE/GET/sourcetable/401) на фейковых
    reader/writer без реального TCP.
  - `test_sources_quota.py` — квота T-012; `test_monitoring*.py`,
    `test_ws_events.py` — hub и API мониторинга, WS-события.
  - Остаток (не блокирует): интеграционный прогон SOURCE+CLIENT через реальный
    сокет 2101 с ретрансляцией байтов — удобно добавить вместе с T-009.
  - 98 passed, ruff чистый.

### Q-002. mypy strict ещё не проходит
- **Файл:** `backend/pyproject.toml` — strict включён, но код не размечен.
  Прогонять точечно (`--follow-imports=skip` по модулям).
- **Статус:** ✅ закрыто (2026-12-04). `mypy app` в strict-режиме — **0 ошибок**
  (было 188 в 17 файлах). Что сделано:
  - `db/models.py` переведён на SQLAlchemy 2.0 (`DeclarativeBase` +
    `Mapped[...]`/`mapped_column()`) — сняло ~80 `arg-type` (атрибуты теперь
    `str`/`int`, а не `Column[str]`).
  - Стабы типов вынесены в `pyproject.toml[dev]`: `types-python-jose`,
    `types-passlib`, `types-aiofiles`; для `pyrtcm` (без стабов) —
    `[[tool.mypy.overrides]] ignore_missing_imports`.
  - Разметка: `dict` → `dict[str, Any]`, `asyncio.Task` → `asyncio.Task[None]`,
    аннотации возвращаемых значений во всех роутах FastAPI, `AsyncIterator[None]`
    для `lifespan`, `TYPE_CHECKING`-импорт `NtripHub` в `ntrip/server.py`.
  - Попутно найден и исправлен **реальный баг**: `main.py:_restore_proxies`
    обращался к `p.serve_mountpoint`/`p.dest_port`, которых нет в `ProxyModel` —
    старт сервиса падал с `AttributeError` при наличии активной подмены в БД.
    Теперь `serve_mountpoint = p.target_mountpoint` (как во всём API), `dest_port`
    убран (нигде не читался).
  - `getattr(..., None)` в `_manager`/`_get_proxy_service` заменён на `cast` +
    явную проверку `None` (были `no-any-return`).
  - Проверки: `mypy` 0 ошибок, `ruff check` + `ruff format --check` чистые,
    `pytest` — 204 passed, coverage 71%.
  - ⚠️ DDL: у колонок с `default` (`role`, `status`, `is_active`, `bytes_sent`,
    `duration`, `bytes_total` и др.) добавился `NOT NULL` — следствие корректной
    аннотации `Mapped[...]` без `| None`. На существующую БД не влияет
    (`create_all` не делает ALTER, значения проставляет SQLAlchemy).
- **Остаток закрыт (2026-12-05):** шаг `mypy app` (strict) добавлен в
  `.github/workflows/ci.yml` между `ruff format --check` и `alembic upgrade` —
  строгость типизации теперь блокирует пайплайн при деградации. `mypy` уже был
  в dev-зависимостях (`pip install -e ".[dev]"`), отдельных шагов установки не
  потребовалось. Локально: `mypy app` — 0 ошибок в 30 файлах.

### Q-003. Frontend не собран/не проверен
- **Файл:** `frontend/`
- **Суть:** `svelte-check` падал (CI-джоб помечен `continue-on-error`), конкретно:
  - ❌ ~~`src/app.html` — отсутствуют плейсхолдеры `%sveltekit.head%` и `%sveltekit.body%`~~ — закрыто (`58e77ea`)
  - ❌ ~~`src/lib/i18n/index.ts` — `$lang` невалиден вне `.svelte`-файла~~ — закрыто (`58e77ea`)
  - ❌ ~~`src/routes/+layout.svelte` — `<slot />` устарел для Svelte 5~~ — закрыто (`58e77ea`)
  - ✅ нет `src/lib/components/*.svelte` (карта Leaflet, таблицы, KPI-компоненты) — **в работе**
  - ❌ ~~`package-lock.json` отсутствует~~ — закрыто (`58e77ea`)
- **Приоритет:** высокий (блокирует сборку фронтенда).
- **Статус:** ✅ закрыто (2026-12-09). `svelte-check` и `vite build` проходят (0 ошибок).
  Реализованы переиспользуемые компоненты и страницы переведены на них:
  - `src/lib/components/`: `Card`, `KpiCard`, `Button`, `Field`, `StatusBadge`,
    `Table`, `SourceTable`, `ClientTable`, `MapView` (Leaflet вынесен из страницы,
    `leaflet.css` импортируется статически — раньше карта была без стилей и контролов).
  - `src/lib/types.ts` — общие типы ответов API; `src/lib/format.ts` —
    `fmtBytes` / `fmtRate` / `fmtAge` / `fmtDuration` / `orDash`.
  - `app.css`: убраны мёртвые директивы `@tailwind` (Tailwind в проекте не
    установлен), добавлены CSS-переменные палитры (`--surface`, `--accent`,
    `--good`, `--critical`, `--warn` и фоны) — все страницы используют их
    с fallback'ами.
  - Страницы `/dashboard`, `/stations`, `/map`, `/admin`, `/settings`, `/login`,
    `/register` переведены на компоненты; дублирующиеся стили карточек/таблиц/
    кнопок удалены.
  - Дашборд: вместо заглушек — таблица клиентов из `/clients` и реальный
    inbound rate (дельта суммы `bytes_received` источников по времени);
    `/stations` объединяет `/api/sources` с живым `/status` (alive, клиенты,
    объём, антенна) вместо поля `connected` из БД.
  - Проверено вживую на dev-сервере (backend :8001 + vite :5173) и на
    собранной adapter-node сборке (:3000): дашборд, станции, карта с тайлами
    OSM, логин (в т.ч. ошибка входа), регистрация, настройки; мобильный
    вьюпорт 488 px — KPI в один столбец, таблицы со скроллом по горизонтали.
    Ошибок в консоли нет.

### Q-005. CI: фронтенд-джоб не блокирует пайплайн
- **Файл:** `.github/workflows/ci.yml`
- **Суть:** `continue-on-error: true` для джоба `frontend` был поставлен как временная
  мера, пока `svelte-check` падал.
- **Приоритет:** средний (не скрывать реальные поломки фронтенда в будущем).
- **Статус:** ✅ закрыто. `continue-on-error` убран — джоб `frontend` теперь блокирует
  пайплайн. Основание: `svelte-check` и `vite build` проходят локально (0 ошибок).
  Попутно: `npm install` → `npm ci` (воспроизводимость по `package-lock.json`, I-005)
  и добавлен кэш npm по `frontend/package-lock.json`.

### B-003. CI-падения, скрытые `continue-on-error` и format-check
- **Файлы:** `backend/pyproject.toml`, `backend/tests/test_monitoring_api.py`
- **Суть:** после снятия `continue-on-error` и приведения кода к `ruff format`
  в CI вскрылись 11 падений тестов, которые до этого маскировались:
  1. `passlib 1.7.4` несовместим с `bcrypt>=4.1` (`AttributeError: __about__` →
     ложная `ValueError: password cannot be longer than 72 bytes`). В CI ставился
     bcrypt 5.0.0, локально был 4.0.1 — поэтому расхождение не замечалось.
  2. `test_monitoring_api.py` ходил в БД через глобальный `session_scope` по
     относительному пути `./data/rucaster.db`; в чистом CI файла нет →
     `unable to open database file`.
- **Приоритет:** высокий (CI был фактически красным).
- **Статус:** ✅ закрыто. `bcrypt>=4.0.1,<4.1` закреплён в зависимостях (воспроизводимо
  локально и в CI); в тестах мониторинга добавлена autouse-фикстура с in-memory БД
  (monkeypatch `app.ntrip.hub.session_scope`). Проверено воспроизведением обоих
  падений локально и их исчезновением после фикса: 173 passed, ruff/format чистые.

### B-004. Старая dev-БД без relay-колонок в `proxies`
- **Файлы:** `backend/app/db/session.py`, `backend/alembic/versions/794227dee3aa_add_proxy_relay_columns.py`
- **Суть:** на dev-БД, созданной через `create_all` до появления relay-полей, старт
  backend логировал `sqlite3.OperationalError: no such column: proxies.relay_host`
  из `_restore_proxies`. Причина: `init_db` при отсутствии `alembic_version` делал
  `stamp head` — версия первой ревизии проставлялась без фактических колонок, а
  `upgrade head` после этого был no-op. Приложение стартовало, но активные подмены
  не восстанавливались.
- **Статус:** ✅ закрыто (2026-12-14).
  - Новая ревизия `794227dee3aa` (`down_revision=13e3d41eb899`) идемпотентно
    добавляет `relay_host/port/mountpoint/user/password` в `proxies` (колонки
    проверяются через `inspect`, уже существующие пропускаются).
  - `_sync_upgrade`: при `stamp` теперь ставится **базовая** ревизия
    (`ScriptDirectory.get_bases()[0]`), затем `upgrade head` догоняет остальные
    миграции — вместо `stamp head`.
  - Тесты: `tests/test_db_migrations.py` (4) — stamped-БД, БД без
    `alembic_version`, БД с уже добавленными колонками, пустая БД.
  - Проверено на копии реальной dev-БД: колонки добавлены, версия
    `794227dee3aa`, данные (1 пользователь, 4 источника) целы. `alembic upgrade
    head` + `alembic check` на чистой БД — «No new upgrade operations detected».
  - Проверки: pytest 216 passed, ruff check/format чистые, mypy 0 ошибок.

### Q-004. Нет Alembic-миграций
- Сейчас `create_all` в lifespan. Для прода — `alembic init` + первая ревизия.
- **Статус:** ✅ закрыто (2026-12-05). Схема переведена на Alembic.
  - `backend/alembic/` + `backend/alembic.ini`; `sqlalchemy.url` в ini пустой —
    URL берётся из `app.core.config.settings` в `env.py` (единый источник
    настройки с `DATABASE_URL`/`.env`, без дублирования секрета в ini).
  - `env.py` — async-aware (`async_engine_from_config` + `run_sync`),
    `target_metadata = Base.metadata`, `render_as_batch=True` (SQLite не умеет
    `ALTER TABLE` напрямую — autogenerate корректно работает через batch),
    `fileConfig(..., disable_existing_loggers=False)` — программный запуск из
    lifespan не глушит логгеры приложения.
  - Первая ревизия `13e3d41eb899_initial_schema`: 5 таблиц (`users`, `sources`,
    `clients`, `records`, `proxies`), индексы, FK, enum-типы. Пустая
    `alembic check` / autogenerate-ревизия на мигрированной БД даёт `pass` —
    схема и модели синхронны (проверено).
  - `db/session.py`: `init_db()` вместо `create_all` → `alembic upgrade head`
    в `asyncio.to_thread` (alembic API синхронный). Ключевое поведение для
    существующих dev-БД: если таблицы есть, а `alembic_version` нет — сначала
    `stamp head`, затем `upgrade head`; данные не трогаются. Проверено на копии
    реальной dev-БД (1 пользователь, 4 источника → целы, версия проставлена).
  - Поиск `alembic.ini` (`_backend_dir`): `RUCASTER_ALEMBIC_INI` → каталог
    `backend/` от исходников → текущий каталог. Нужно потому, что при
    `pip install .` пакет живёт в `site-packages` и `parents[2]` больше не
    указывает на `backend/`.
  - `deploy/Dockerfile.backend`: `COPY alembic.ini` + `COPY alembic` — без этого
    образ падал бы на старте (миграции не найдены). `deploy/systemd/rucaster.service`:
    `ExecStartPre=… alembic upgrade head` — иначе два воркера (`--workers 2`)
    гоняются за `alembic_version` при первой миграции.
  - CI: `ruff check`/`format --check` теперь включают `alembic/`; добавлен шаг
    `alembic upgrade head` + `alembic check` на чистой БД.
  - `CONTRIBUTING.md` и `README.md` (раздел «Миграции БД») обновлены.
  - Проверки: `pytest` — 204 passed (тесты используют свой in-memory
    `create_all` и от Alembic не зависят), `ruff check`/`format --check` чистые,
    `mypy app` — 0 ошибок.
- **Остаток (не блокирует):** T-004 (пароли источников в plaintext, созданные до
  фикса) автоматической миграцией не лечится — исходный пароль не восстановить,
  такие записи пересоздаются вручную.

## Инфраструктура

### I-001. Docker-образы не собирались (на машине разработчика нет Docker)
- Проверить `deploy/Dockerfile.backend|frontend` и `docker-compose.yml` на хосте с Docker.

### I-002. systemd-юнит рассчитывает на фронтенд?
- `deploy/systemd/rucaster.service` поднимает только backend. Нужен второй юнит
  для SvelteKit (node build) или политика «фронт отдаёт nginx статикой».
- **Статус:** ✅ закрыто (2026-12-09). Выбран вариант со вторым юнитом:
  - `deploy/systemd/rucaster-web.service` — `node build/index.js` (adapter-node),
    `HOST=127.0.0.1`, `PORT=3000`, `NODE_ENV=production`; `After/Wants=rucaster.service`,
    перезапуск при сбое; ограничения `NoNewPrivileges`, `PrivateTmp`,
    `ProtectSystem=strict`, `ProtectHome`.
  - `scripts/setup.sh` переписан под реальную раскладку: репозиторий
    клонируется в `/opt/rucaster` (корень), а не в `/opt/rucaster/backend` —
    иначе `pip install -e .` и пути юнитов не совпадали. Добавлены `nodejs npm`
    в apt, `npm ci` + `npm run build`, установка и запуск обоих юнитов.
  - README: раздел «Развёртывание на Raspberry Pi (systemd)» — таблица юнитов,
    порты, роль nginx (upstream'ы `127.0.0.1` вместо имён docker-сервисов).
  - Проверки: `bash -n scripts/setup.sh` чистый; собранный фронтенд запущен
    ровно с env из юнита — `Listening on http://127.0.0.1:3000`, `/login` → 200,
    порт слушается только на loopback. Сам юнит на systemd не проверялся
    (Windows, нет systemd) — требуется прогон на Pi.

### I-003. Скрипты `.sh` не имеют Windows-аналогов
- Добавить `scripts/setup.ps1` / `run-dev.ps1` (разработка на Windows).
- **Статус:** ✅ закрыто (2026-12-12). Добавлены два скрипта PowerShell:
  - `scripts/setup.ps1` — идемпотентная подготовка рабочего места без прав
    администратора: поиск Python 3.12+ (`python` или `py -3.12`), создание
    `backend\.venv` и `pip install -e ".[dev]"`, `backend\.env` из `.env.example`
    со сгенерированным `JWT_SECRET_KEY` (I-006 — иначе приложение не стартует),
    `npm ci` для фронтенда. Флаг `-SkipFrontend` пропускает шаг frontend.
  - `scripts/run-dev.ps1` — аналог `run-dev.sh`: вызывает `setup.ps1 -SkipFrontend`
    и запускает `python -m app.main` из `backend/` (остановка — Ctrl+C).
  - Нюансы Windows PowerShell 5.1: `.ps1` сохранены в UTF-8 **с BOM** (без BOM
    5.1 читает файл как ANSI и кириллица в выводе превращается в мусор); код
    `python -c` не содержит двойных кавычек (PS 5.1 не экранирует их при передаче
    аргумента нативной команде — строка кода приходила обрезанной, версия Python
    не определялась); `.env` пишется без BOM (`[IO.File]::WriteAllLines` +
    `UTF8Encoding($false)`), иначе pydantic-settings читает первый ключ с артефактом.
  - Проверки: `[Parser]::ParseFile` — 0 ошибок синтаксиса; прогон `setup.ps1`
    на текущем окружении (идемпотентный путь: venv/.env уже есть — пропущены) и
    на чистой копии каталога (создан `.venv`, установлены все зависимости,
    `import app.main` — ok); генерация `.env` — 9 ключей, `JWT_SECRET_KEY` 64
    символа, не плейсхолдер; прогон `run-dev.ps1` — uvicorn поднялся,
    `GET /health` → 200 `{"status":"ok","ntrip_running":true}`, NTRIP слушает 2101.
    README («Быстрый старт», «Структура») обновлён.
- **Найдено попутно (вне I-003, требует отдельной задачи):** на существующей
  dev-БД старт backend логирует `sqlite3.OperationalError: no such column:
  proxies.relay_host` из `main.py:_restore_proxies` — у БД, созданной до
  ревизии с relay-полями, `stamp head` проставляет версию миграции без
  фактических колонок (следствие Q-004). Приложение стартует и `/health`
  отвечает, но активные подмены не восстанавливаются. → закрыто в B-004.

### I-004. `deploy/Dockerfile.frontend` не проверен на реальной сборке
- **Файл:** `deploy/Dockerfile.frontend`
- **Суть:** использует `npm install` + `npm run build`; при отсутствии
  `package-lock.json` сборка недетерминирована. После Q-003 заменить на `npm ci`.
- **Приоритет:** низкий.

### I-005. Нет `package-lock.json` в репозитории
- **Суть:** lock-файл не сгенерирован (`npm install --package-lock-only` не запускался).
  Без него CI и Docker-сборки не воспроизводимы.
- **Связано:** Q-003, Q-005, I-004.
- **Статус:** закрыт (`58e77ea`) — lock-файл закоммичен.

### I-006. В репозитории нет `.env` — только `.env.example`
- **Суть:** это правильно, но README/`scripts/setup.sh` не проверяют, что
  `JWT_SECRET_KEY` изменён перед запуском. Добавить валидацию на старте
  (предупреждение, если остался дефолтный плейсхолдер).
- **Приоритет:** средний (безопасность).
- **Статус:** ✅ закрыто (2026-12-09). `Settings.validate_security()` вызывается
  первым шагом в `lifespan` (`main.py`) до инициализации БД:
  - `jwt_secret_problem` — небезопасен плейсхолдер из `.env.example` **или**
    ключ короче 32 символов (HS256 требует ключ от 256 бит). Сообщение сразу
    содержит команду генерации секрета.
  - В проде (`DEBUG=false`) — `RuntimeError`, приложение не стартует; в
    `DEBUG=true` — предупреждение (локальная разработка); новый флаг
    `ALLOW_INSECURE_JWT_SECRET=true` — предупреждение (демо-стенды), добавлен
    в `.env.example` с пояснением.
  - `.env.example` и README обновлены (генерация секрета + описание поведения).
  - Тесты: `tests/test_config.py` (8) — плейсхолдер/пустой/короткий/длинный
    ключ, отказ в проде, предупреждения в debug и при явном opt-out.
  - Проверки: `pytest` — 212 passed, `ruff check`/`format --check` чистые,
    `mypy app` — 0 ошибок; отказ и предупреждение проверены запуском с
    плейсхолдером в обоих режимах.

### I-007. Снимки референсов остались локально
- **Суть:** `reference-snapshot-*/` в `.gitignore`. Если они нужны команде —
  вынести в отдельный приватный репозиторий; в публичном их быть не должно.
- **Статус:** решено (исключены из публикации).

### I-008. `docs/architecture-recommendations.md` ссылается на «Референс A/B»
- **Суть:** адреса источников анонимизированы. При внутреннем использовании
  сопоставление A/B ↔ конкретные сервисы хранить вне репозитория.
- **Статус:** решено.

## Результаты ревью проекта (2026-12-20)

### B-005. Публичные geo-endpoint'ы допускают SSRF
- **Файлы:** `backend/app/api/geo.py:36`, `backend/app/api/geo.py:89`
- **Суть:** `/api/remote-station` и `/api/remote-mountpoints` принимают произвольные
  host/port и не требуют авторизации. Сервер может подключаться к адресам
  внутренней сети; endpoint'ы также позволяют проверять доступность хостов.
- **Приоритет:** высокий (SSRF и сетевое сканирование).
- **Статус:** ⬜ открыто. Добавить авторизацию и запрет loopback/private/link-local
  адресов после разрешения DNS; учитывать редиректы и повторную DNS-резолюцию.

### B-006. Cookie авторизации привязана к localhost
- **Файл:** `backend/app/api/auth.py:91`
- **Суть:** login всегда выставляет `Domain=localhost`, поэтому браузер на
  production-домене cookie отвергнет. На HTTPS также не выставляется `Secure`.
  Logout удаляет cookie без такого же `domain`, из-за чего атрибуты удаления
  могут не совпасть с атрибутами cookie.
- **Приоритет:** высокий (production login/logout может не работать; cookie
  небезопасна при TLS-конфигурации).
- **Статус:** ⬜ открыто. Убрать фиксированный домен, корректно включать `Secure`
  за TLS и удалять cookie с совпадающими атрибутами.

### B-007. Login lockout использует адрес reverse proxy
- **Файл:** `backend/app/api/auth.py:69`
- **Суть:** `request.client.host` за nginx указывает на nginx, а не на клиента.
  Встроенная блокировка по IP поэтому общая для запросов через прокси, а не
  индивидуальная. Nginx передаёт `X-Forwarded-For`, но приложение его не
  использует.
- **Приоритет:** средний (блокировка одного клиента может затронуть всех; учёт
  IP неверен).
- **Статус:** ⬜ открыто. Настроить доверенный proxy middleware или извлекать IP
  только от доверенного прокси; не доверять произвольному клиентскому заголовку.

### B-008. Удаление источника оставляет его proxy-подмены
- **Файл:** `backend/app/api/sources.py:88`
- **Суть:** удаление source не удаляет связанные ProxyModel и runtime-состояние
  ProxyService. Остаются устаревшие proxy, relay-задачи и ссылки на несуществующий
  источник; записи также будут загружаться при следующем старте.
- **Приоритет:** средний (устаревшие данные и работающие фоновые задачи).
- **Статус:** ⬜ открыто. Удалять связанные proxy и останавливать relay в одной
  согласованной операции.

### B-009. Proxy target может конфликтовать с mountpoint источника
- **Файл:** `backend/app/api/proxy.py:111`
- **Суть:** уникальность `target_mountpoint` проверяется только среди proxy.
  Значение может совпасть с mountpoint источника; тогда выбор между source и
  proxy в NTRIP-обработчике неоднозначен.
- **Приоритет:** средний.
- **Статус:** ⬜ открыто. Проверять конфликты с источниками и proxy и обрабатывать
  гонки при создании через ограничение/ошибку БД.

### B-010. Ограничения NTRIP-соединений не применяются
- **Файлы:** `backend/app/core/config.py:53`, `backend/app/ntrip/server.py`
- **Суть:** `max_connections` и `max_connections_per_ip` публикуются в статусе,
  но NtripServer не проверяет их при принятии соединений.
- **Приоритет:** средний (заявленные лимиты не защищают от исчерпания ресурсов).
- **Статус:** ⬜ открыто. Внедрить общие и per-IP лимиты до обработки запросов,
  корректно учитывать освобождение соединений.

### B-011. Валидация регистрации и квот неполная
- **Файлы:** `backend/app/db/schemas.py:14`, `backend/app/db/schemas.py:247`
- **Суть:** пароль регистрации не ограничен по длине/минимальной стойкости;
  поля квот принимают отрицательные числа. Для bcrypt особенно важно ограничить
  длину пароля с учётом лимита алгоритма.
- **Приоритет:** средний.
- **Статус:** ⬜ открыто. Задать явные ограничения и покрыть граничные значения
  тестами.

### B-012. Публичные endpoints мониторинга раскрывают данные подключений
- **Файл:** `backend/app/api/monitoring.py`
- **Суть:** `/status`, `/clients`, `/positions`, `/connections` и `/statistics`
  не требуют аутентификации. В ответах могут быть IP-адреса клиентов и
  координаты роверов.
- **Приоритет:** средний (утечка метаданных и геолокации; публичность может быть
  задумана, требуется подтвердить политику доступа).
- **Статус:** ⬜ открыто. Определить публичные поля и закрыть чувствительные
  endpoints авторизацией либо обезличить ответы.

### B-013. Страница настроек обращается к отсутствующему API
- **Файл:** `frontend/src/routes/settings/+page.svelte:16`
- **Суть:** страница отправляет POST на `/api/settings/registration`, но такой
  маршрут не зарегистрирован. Остальные настройки страницы также меняются
  только локально и не загружаются/сохраняются на сервере.
- **Приоритет:** средний (функция сохранения настроек не работает).
- **Статус:** ⬜ открыто. Реализовать API и хранение настроек либо убрать
  недействующие элементы интерфейса.

### Q-006. Frontend lint падает на Prettier и включает generated output
- **Файлы:** `frontend/package.json`, конфигурация Prettier/ESLint
- **Суть:** `npm run lint` сначала проверяет весь каталог, включая `.svelte-kit/`
  и `build/`, поэтому после генерации находит сотни несформатированных файлов.
  Prettier также не распознаёт `.svelte` без явной загрузки
  `prettier-plugin-svelte`; отдельной конфигурации ESLint в проекте нет.
- **Приоритет:** низкий.
- **Статус:** ⬜ открыто. Добавить ignore для generated output, настроить плагины
  и конфигурацию линтера, затем проверить lint на чистом checkout и после build.

### Q-007. Client/record модели не отражают фактические runtime-данные
- **Файлы:** `backend/app/db/models.py`, `backend/app/ntrip/hub.py`,
  `backend/app/services/recorder.py`
- **Суть:** ClientModel и RecordModel объявлены в БД, но runtime-сессии клиентов
  и записей в них не сохраняются. История и часть статистики доступны только
  пока процесс работает и теряются при перезапуске.
- **Приоритет:** низкий (если постоянная история входит в требования).
- **Статус:** ⬜ открыто. Уточнить требования хранения; при необходимости
  сохранять подключение/отключение и жизненный цикл записи в БД.

## История релизов

### v0.1.1 — 2026-10-27 (auth, sources, frontend build)
- Backend:
  - B-001: `create_source` — исправлена проверка уникальности mountpoint
    (`scalar_one_or_none()` вместо `execute()` truthiness).
  - T-001: JWT-аутентификация по cookie `ntrip_session` — `get_current_user`,
    `get_optional_user`, `/api/auth/me`.
  - T-002: `create_source` использует реальный `owner_id` из JWT, `mine`/`editable`
    считаются по совпадению.
  - T-004: пароль источника хешируется bcrypt при создании, корректно проверяется
    в NTRIP SOURCE-сессии.
- Frontend:
  - Q-003 (основное): `app.html` — плейсхолдеры SvelteKit, `i18n` — `get(lang)`
    вместо `$lang`, `+layout.svelte` — `{@render children()}`.
  - I-005: `package-lock.json` закоммичен.
  - `vite build` и `svelte-check` проходят (0 ошибок).
- CI: frontend-джоб пока `continue-on-error` (ожидает компоненты Q-003-остаток).
- Репозиторий: https://github.com/AlksSAV/RuCaster
