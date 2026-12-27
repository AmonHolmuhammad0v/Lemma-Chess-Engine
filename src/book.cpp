// Lemma, шахматный движок. Copyright (C) 2026 deserve
// SPDX-License-Identifier: GPL-3.0-or-later
// Свободная программа БЕЗ КАКИХ-ЛИБО ГАРАНТИЙ. Условия - в файле LICENSE.
#include "book.h"

#include <cstdlib>
#include <sstream>
#include <unordered_map>
#include <unordered_set>

#include "book_data.h"

namespace {

struct Choice { Move move; int lines, gambits, risky; };  // risky - гамбиты, кроме спокойных

struct Book {
    std::unordered_map<uint64_t, std::vector<Choice>> choices;
    std::unordered_map<uint64_t, int> names;
    std::unordered_set<uint64_t> known;

    Book() {
        struct Step { uint64_t key; int side; Move move; bool playable, gambit, risky; };
        std::vector<std::vector<Step>> all;
        std::unordered_map<uint64_t, std::vector<Move>> offers;  // гамбит назван в одном варианте, а сыграть его можно в нескольких
        for (const char* text : BOOK_LINES) {
            std::vector<Step> steps;
            Position p;
            p.setFen(START_FEN);
            known.insert(p.key);
            std::istringstream in(text);
            std::string t;
            while (in >> t) {
                const size_t end = t.find_first_of("?#*+"), tag = t.find_first_of("#*+");
                Move m = parseMove(p, t.substr(0, end));
                if (!m) break;  // не бывает: tools/book.py проверяет ходы, tests - эту загрузку
                steps.push_back({p.key, p.side, m, t.find('?') == std::string::npos,
                                 tag != std::string::npos && t[tag] != '#',
                                 tag != std::string::npos && t[tag] == '*'});
                p.make(m);
                known.insert(p.key);
                if (tag != std::string::npos) names[p.key] = std::atoi(t.c_str() + tag + 1);
            }
            for (const Step& s : steps) if (s.risky) offers[s.key].push_back(s.move);
            all.push_back(steps);
        }
        for (auto& steps : all) {
            for (Step& s : steps) {
                auto it = offers.find(s.key);
                if (it != offers.end()) for (Move m : it->second) s.risky |= m == s.move;
            }
            // С конца: предложит ли каждая сторона гамбит дальше, не делая плохих ходов.
            bool ahead[2] = {false, false}, risky[2] = {false, false};
            for (size_t i = steps.size(); i-- > 0;) {
                const Step& s = steps[i];
                ahead[s.side] = s.playable && (ahead[s.side] || s.gambit);
                risky[s.side] = s.playable && (risky[s.side] || s.risky);
                if (!s.playable) continue;
                auto& list = choices[s.key];
                Choice* c = nullptr;
                for (Choice& x : list) if (x.move == s.move) c = &x;
                if (!c) { list.push_back({s.move, 0, 0, 0}); c = &list.back(); }
                c->lines++;
                c->gambits += ahead[s.side];
                c->risky += risky[s.side];
            }
        }
    }
};

const Book& book() {
    static const Book b;
    return b;
}

}  // namespace

Move bookMove(const Position& pos, BookStyle style, uint64_t random) {
    auto it = book().choices.find(pos.key);
    if (it == book().choices.end()) return 0;
    uint64_t lines = 0, gambits = 0, risky = 0;
    for (const Choice& c : it->second) { lines += c.lines; gambits += c.gambits; risky += c.risky; }
    const bool wantGambit = style == BookStyle::GAMBITS && gambits, solid = style == BookStyle::SOLID;
    if (solid && lines == risky) return 0;  // остались одни гамбиты: пусть думает поиск
    uint64_t r = random % (wantGambit ? gambits : solid ? lines - risky : lines);
    for (const Choice& c : it->second) {
        const uint64_t w = wantGambit ? c.gambits : solid ? c.lines - c.risky : c.lines;
        if (r < w) {
            // Хеш мог случайно совпасть, поэтому легальность проверяем.
            return parseMove(pos, moveToUci(c.move)) == c.move ? c.move : 0;
        }
        r -= w;
    }
    return 0;
}

bool inBook(uint64_t key) { return book().known.count(key) > 0; }

std::string openingName(const std::vector<uint64_t>& keys) {
    for (size_t i = keys.size(); i-- > 0;) {
        auto it = book().names.find(keys[i]);
        if (it != book().names.end()) return BOOK_NAMES[it->second];
    }
    return "";
}
