# Компоненты

| Часть | Элемент | Код |
|---|---|---|
| Доска | `#board`, 64 кнопки | `layout`, `draw`, `tryMove` |
| Выбор превращения | `#promo` | `tryMove` |
| Премув | `#board .pre`, `#premoves` | `waiting`, `ahead`, `paint`, `unpre`, `sync` |
| Часы | `#ctop`, `#cbot` | `tick`, `press`, `setClock` |
| Меню | `#menu` | `open`, `panes` |
| Кнопки партии и просмотра | `#tools` | `go` и обработчики кнопок |
| Запись ходов | `#moves` | `list` |
| Полоса оценки у доски | `#bar` | `level`, `panes` |
| Оценка и данные движка | `#ev`, `#eng` | `evaluate`, `engine` |
| Разбор | `#rev`, `#graph`, `#imp` | `analyse`, `verdict`, `panel` |
| История партий | `#games` | `record`, `listGames`, `openGame` |
| Настройки, справка | `#set`, `#help` | `onchange` |

Состояния `main`: `data-tab` – открытый раздел, `.eval` – оценка включена, `.empty` – разбор без партии, `.timed` – игра с часами, `.broken` – движок не работает.
