# Чужие части и совпадения

Лицензия самой Lemma пока не выбрана.

Код Lemma написан ИИ-ассистентом Claude. Файлы других движков в проект не включались. При сравнении с шестью
открытыми движками (Stockfish 11 и 16, Ethereal, Glaurung, Fruit, VICE; 27.12.2026) дословно совпало не больше 1,6%
коротких отрезков кода. Несколько фрагментов совпадают по существу. Вероятно, модель воспроизвела их по памяти;
точное происхождение установить нельзя.

## Совпадения с другими движками

| Где в Lemma | С чем совпадает | Лицензия источника |
|---|---|---|
| `src/search.cpp`, формула LMR 0.75 + ln d * ln m / 2.25 | Ethereal 12.75, `src/search.c` | GPL-3.0 |
| `src/board.cpp`, `findMagic`: схема поиска магических чисел | Stockfish, `src/bitboard.cpp` | GPL-3.0 |
| `src/board.cpp`, `rng`: начальное число 1070372631 | похоже на 1070372 в Stockfish и Ethereal | GPL-3.0 |
| `src/main.cpp`, `setPosition`: порядок разбора команды | Stockfish, `src/uci.cpp` | GPL-3.0 |

## Известные алгоритмы и данные

| Что | Источник |
|---|---|
| Генератор xorshift64* | Себастьяно Винья |
| Исходные таблицы полей в `src/eval.cpp` (затем подобраны заново) | Simplified Evaluation Function, Т. Михневский, Chess Programming Wiki; явная лицензия не найдена |
| Проверка записи общей таблицы (ключ XOR данные) | Hyatt, Mann, ICGA Journal 25(1), 2002 |
| Отсечение futility | Heinz, ICCA Journal 21(2), 1998 |

## Включено в приложение или нужно инструментам

| Что | Лицензия |
|---|---|
| Рисунки фигур, Colin M.L. Burnett (взяты через `chess.svg`) | CC BY-SA 3.0 |
| Шрифты Alegreya, Alegreya Sans | SIL OFL 1.1 |
| Названия дебютов, lichess-org/chess-openings | CC0 |
| python-chess (инструменты) | GPL-3.0-or-later |
| NumPy; requests (инструменты) | BSD-3-Clause и другие; Apache-2.0 |
| Emscripten (сборка для браузера; его код попадает в `engine.js`) | MIT и лицензия LLVM, при выпуске сверить |
| KaTeX, Playwright (сборка PDF, проверки) | в проект не включены |
