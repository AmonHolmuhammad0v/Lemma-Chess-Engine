#!/usr/bin/env python3
# Lemma, шахматный движок. Copyright (C) 2026 deserve
# SPDX-License-Identifier: GPL-3.0-or-later
# Свободная программа БЕЗ КАКИХ-ЛИБО ГАРАНТИЙ. Условия - в файле LICENSE.
"""Серия партий Lemma с ботами Lichess без браузера.
   python3 tools/lichess_bot.py --engine ./engine --games 10 --aim 2400 --rated --out data/lichess
Ключ bot:play берётся из переменной LICHESS_TOKEN; если её нет, его подставляет сеть среды.
Число партий задаётся заранее, каждая законченная партия записывается, каким бы ни был итог."""
import argparse, csv, json, os, random, sys, threading, time
import chess, chess.engine, requests
A = argparse.ArgumentParser()
for k, v in (('engine', './engine'), ('out', 'data/lichess'), ('host', 'https://lichess.org')): A.add_argument('--' + k, default=v)
for k, v in (('games', 1), ('aim', 2400), ('width', 150), ('limit', 300), ('inc', 3), ('threads', 4), ('hash', 256), ('tries', 12), ('pause', 10)): A.add_argument('--' + k, type=int, default=v)
A.add_argument('--rated', action='store_true')
A = A.parse_args()
HEAD = {'Authorization': 'Bearer ' + os.environ['LICHESS_TOKEN']} if os.environ.get('LICHESS_TOKEN') else {}
log = lambda *a: print(time.strftime('%H:%M:%S'), *a, flush=True)

class Refused(Exception):
    def __init__(self, code, text): super().__init__(f'{code} {text}'); self.code = code

def call(path, method='GET', once=False, **data):
    for i in range(7):
        try: r = requests.request(method, A.host + path, data=data or None, headers=HEAD, timeout=15)
        except requests.RequestException:
            if i == 6: raise
            time.sleep(.5 * (i + 1)); continue
        if r.status_code == 429 and not once: log('Lichess просит подождать минуту'); time.sleep(61); continue
        if r.status_code >= 500 and i < 6: time.sleep(i + 1); continue
        try: j = r.json()
        except ValueError: j = {}
        if not r.ok: raise Refused(r.status_code, j.get('error', ''))
        return j
    raise Refused(429, 'слишком много запросов')

def lines(path):
    """Поток: JSON в строке, раз в 7 секунд пустая строка. Молчание 20 секунд - связь пропала."""
    with requests.get(A.host + path, headers=HEAD, stream=True, timeout=(10, 20)) as r:
        if not r.ok: raise Refused(r.status_code, path)
        buf = b''
        for part in r.iter_content(None):
            buf += part
            *full, buf = buf.split(b'\n')
            for x in full: yield json.loads(x) if x.strip() else None

def think(left, inc):  # миллисекунды; та же формула, что в web/bot.src.html
    return min(20000, max(50, (left - 6e4) / 25 + inc * .6 - 300, left / 40 + inc * .5 - 300))

me = call('/api/account')
if me.get('title') != 'BOT': sys.exit('Это не аккаунт бота')
ME = me['id']
started, answers, current = [], {}, None
news = threading.Condition()

def events():
    while True:
        try:
            for m in lines('/api/stream/event'):
                if not m: continue
                with news:
                    if m['type'] == 'gameStart': started.append(m['game'].get('gameId') or m['game']['id'])
                    if m['type'] == 'challengeDeclined': answers[m['challenge']['id']] = m['challenge'].get('declineReason') or 'отказ'
                    news.notify_all()
                if m['type'] == 'challenge' and m['challenge']['challenger']['id'] != ME:
                    try: call(f"/api/challenge/{m['challenge']['id']}/decline", 'POST', reason='later')
                    except (Refused, requests.RequestException): pass
        except Refused as e:
            log('Поток событий:', e)
            if e.code == 401: os._exit(1)
            time.sleep(61 if e.code == 429 else 5)
        except (requests.RequestException, ValueError): pass
        time.sleep(1)

def find(seen):
    r = requests.get(A.host + '/api/bot/online?nb=300', timeout=30); r.raise_for_status()
    U = [json.loads(x) for x in r.text.split('\n') if x.strip()]
    ok = [u for u in U if u['id'] != ME and u['id'] not in seen and not u.get('disabled') and not u.get('tosViolation')
          and (b := u.get('perfs', {}).get('blitz')) and b['games'] >= 30 and not b.get('prov') and abs(b['rating'] - A.aim) <= A.width]
    random.shuffle(ok)
    log(f'В сети подходящих ботов: {len(ok)}')
    for u in ok[:A.tries]:
        who = f"{u['username']} ({u['perfs']['blitz']['rating']})"
        try: c = call('/api/challenge/' + u['username'], 'POST', once=True, **{'clock.limit': A.limit, 'clock.increment': A.inc,
                      'rated': str(A.rated).lower(), 'color': 'random', 'variant': 'standard'})
        except Refused as e:
            if e.code == 429: raise
            log(who, e); time.sleep(3); continue
        id = c.get('id') or c['challenge']['id']
        with news: news.wait_for(lambda: id in started or id in answers, 22)
        if id in started: return id
        log(who, answers.get(id, 'не ответил'))
        if id not in answers:
            try: call(f'/api/challenge/{id}/cancel', 'POST')
            except Refused: pass
            with news: news.wait_for(lambda: id in started, 2)  # мог принять в последний миг
            if id in started: return id
        time.sleep(3)

def play(id, eng):
    full = None; done = -1; gone = [None]; slow = []; clocks = None
    def claim():
        try: call(f'/api/bot/game/{id}/claim-victory', 'POST')
        except (Refused, requests.RequestException): pass
    while True:
        try:
            for m in lines('/api/bot/game/stream/' + id):
                if not m: continue
                if m['type'] == 'gameFull':
                    if not full: log('Партия', f'{A.host}/{id}', m['white'].get('name'), '-', m['black'].get('name'))
                    full = m; s = m['state']
                elif m['type'] == 'gameState': s = m
                elif m['type'] == 'opponentGone':
                    if gone[0]: gone[0].cancel(); gone[0] = None
                    if m['gone']: gone[0] = threading.Timer(m.get('claimWinInSeconds', 0) + .5, claim); gone[0].start()
                    continue
                else: continue
                white = full['white'].get('id') == ME
                if s['status'] not in ('created', 'started'):
                    if gone[0]: gone[0].cancel()
                    return full, s, white, slow, clocks
                L = s['moves'].split()
                if len(L) % 2 != (not white) or len(L) <= done: continue
                b = chess.Board()
                for x in L: b.push(b.parse_uci(x))  # понимает и рокировку «король бьёт ладью»
                left, inc = (s['wtime'], s['winc']) if white else (s['btime'], s['binc'])
                clocks = left / 1000; t = time.time(); ms = think(left, inc)
                mv = eng.play(b, chess.engine.Limit(time=ms / 1000), game=id).move
                spent = time.time() - t
                try: call(f'/api/bot/game/{id}/move/{mv.uci()}', 'POST')
                except Refused as e: log('Ход не принят:', mv, e); continue  # партия могла закончиться
                done = len(L); road = time.time() - t - spent
                if spent * 1000 > ms + 1500 or road > 2: slow.append((len(L) // 2 + 1, round(spent, 1), round(road, 1)))
        except Refused as e:
            log('Поток партии:', e)
            if e.code in (401, 404): raise
            time.sleep(61 if e.code == 429 else 2)
        except (requests.RequestException, ValueError) as e: log('Связь прервалась, подключаюсь снова:', type(e).__name__)
        time.sleep(1)

def record(id, full, s, white, clocks):
    foe = full['black' if white else 'white']; w = s.get('winner')
    res = 'draw' if not w else 'win' if (w == 'white') == white else 'loss'
    bot = foe.get('title') == 'BOT'; new = not os.path.exists(A.out + '.csv'); os.makedirs(A.out, exist_ok=True)
    with open(A.out + '.csv', 'a', newline='') as f:
        W = csv.writer(f, lineterminator='\n')
        if new: W.writerow('date,opponent,type,rating,provisional,level,lemma_color,clock,rated,result,end,game,where'.split(','))
        W.writerow([time.strftime('%Y-%m-%d', time.gmtime()), foe['name'] if bot else '-', 'bot' if bot else 'human', foe.get('rating', ''),
                    int(bool(foe.get('provisional'))), 5, 'white' if white else 'black', f'{A.limit // 60}+{A.inc}', int(full['rated']), res, s['status'], id if bot else '', 'server ' + eng.id.get('name', '')])
    try:
        time.sleep(3); r = requests.get(f'{A.host}/game/export/{id}?clocks=true&opening=true', timeout=20)
        if r.ok and bot: open(f'{A.out}/{id}.pgn', 'w').write(r.text)
    except requests.RequestException: log('Запись партии не скачалась:', id)
    log(f"ИТОГ {id}: {res}, {s['status']}, {foe['name']} ({foe.get('rating')}), ходов {len(s['moves'].split())}, на часах {clocks:.0f} с")
    return res

if call('/api/account/playing')['nowPlaying']: sys.exit('У бота уже идёт партия (открыта страница /bot?). Сначала её нужно закончить.')
eng = chess.engine.SimpleEngine.popen_uci(A.engine); eng.configure({'Threads': A.threads, 'Hash': A.hash, 'OwnBook': True, 'BookStyle': 'solid'})  # книга без гамбитов
log(eng.id.get('name'), 'потоков', A.threads, '| серия партий:', A.games, '| соперники около', A.aim)
threading.Thread(target=events, daemon=True).start(); time.sleep(1)
seen, total, fails = set(), {'win': 0, 'draw': 0, 'loss': 0}, 0
while sum(total.values()) < A.games and fails < 5:
    try: id = find(seen)
    except Refused as e: log('Вызовы ограничены:', e, '- жду 5 минут'); fails += 1; time.sleep(300 if A.pause else 0); continue
    except requests.RequestException as e: log('Нет связи:', type(e).__name__); fails += 1; time.sleep(30); continue
    if not id: fails += 1; seen.clear(); time.sleep(6 * A.pause); continue
    fails = 0; full, s, white, slow, clocks = play(id, eng)
    if s['status'] in ('aborted', 'noStart'): log('Партия отменена, не считается:', id); continue
    seen.add(full['black' if white else 'white'].get('id')); total[record(id, full, s, white, clocks or 0)] += 1
    if slow: log('Задержки (ход, думала, отправка):', slow)
    log('СЧЁТ', total); time.sleep(A.pause)
eng.quit(); log('КОНЕЦ', total)
