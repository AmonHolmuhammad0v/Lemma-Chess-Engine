# Сборка

| Что | Команда | Нужно |
|---|---|---|
| Движок | `make` → `./engine` | g++ с C++17, make |
| Тесты | `make test` | то же |
| Книга после правки `book/openings.txt` | `tools/book.py` | python3, chess |
| Страница с движком | `sh web/build.sh` → `web/lemma.html` | Emscripten, python3, chess |
| Сайт | `python3 web/site.py https://lemma.dsrv.workers.dev` → `web/site/` | node с playwright, сеть (шрифты) |
| Архивы | `S=ПАПКА bash tools/pack.sh all` | python3 |

Проверено на g++ 13.3, Emscripten 3.1.6, node 22, Python 3.13; пакеты Python – `requirements.txt`.

- `make` собирает под процессор этой машины (`-march=native`). На другой такой файл может не запуститься («Illegal instruction»): пересобрать `make -B`.
- Для опытов, которые могут переехать на другой сервер: `make -B CXXFLAGS="-O3 -march=x86-64-v3 -std=c++17 -Wall -Wextra"`. Все сравниваемые движки собирать одинаково.
- Порядок для сайта: `web/build.sh`, затем `web/site.py`. Он же кладёт в сайт исходники этой версии (`lemma-src.zip`), этого требует GPL.
- `docs/lemma-math.*` и `docs/lemma-paper.*` (исходники и PDF) меняет только Research. Упаковка кладёт их в архив как есть. Числа строк кода в статье сами больше не обновляются.
