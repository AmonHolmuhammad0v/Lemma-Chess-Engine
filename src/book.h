// Lemma, шахматный движок. Copyright (C) 2026 deserve
// SPDX-License-Identifier: GPL-3.0-or-later
// Свободная программа БЕЗ КАКИХ-ЛИБО ГАРАНТИЙ. Условия - в файле LICENSE.
#pragma once
#include <string>
#include <vector>

#include "board.h"

// Дебютная книга. Позиции ищутся по хешу, поэтому порядок ходов не важен.
enum class BookStyle { ANY, GAMBITS, SOLID };

// Ход из книги или 0. Вероятность хода пропорциональна числу вариантов, которые через него проходят;
// GAMBITS сначала ищет варианты, где гамбит предложит сторона, чей ход; SOLID такие варианты не играет,
// кроме ферзевого гамбита и гамбита Рети (пешка там возвращается). random - случайное число.
Move bookMove(const Position& pos, BookStyle style, uint64_t random);
// Есть ли позиция хотя бы в одном варианте книги.
bool inBook(uint64_t key);
// Название последней известной позиции партии (ключи всех позиций по порядку) или "".
std::string openingName(const std::vector<uint64_t>& keys);
