#pragma once
#include "board.h"

// Оценка в сотых долях пешки с точки зрения того, чей ход.
int evaluate(const Position& pos);
// Разбивка по слагаемым для команды `eval`, с точки зрения белых.
std::string explainEval(const Position& pos);
