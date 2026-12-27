// Lemma, шахматный движок. Copyright (C) 2026 deserve
// SPDX-License-Identifier: GPL-3.0-or-later
// Свободная программа БЕЗ КАКИХ-ЛИБО ГАРАНТИЙ. Условия - в файле LICENSE.
#pragma once
#include "board.h"

// Оценка в сотых долях пешки с точки зрения того, чей ход.
int evaluate(const Position& pos);
// Разбивка по слагаемым для команды `eval`, с точки зрения белых.
std::string explainEval(const Position& pos);
