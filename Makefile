CC ?= cc
CXX ?= c++
CFLAGS ?= -O2
CXXFLAGS ?= -O2
PYTHON ?= python3
WARN = -Wall -Wextra -Wpedantic -Wconversion -Werror
SAN = -O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer -no-pie
PROGRAMS = build/route-c build/route-cpp

.PHONY: all test bench sanitize clean
all: $(PROGRAMS)
build:
	mkdir -p build

build/route-c: c/main.c c/dataset_route.h common/driver.h | build
	$(CC) $(CPPFLAGS) $(CFLAGS) $(WARN) -std=c11 $< $(LDFLAGS) -o $@

build/route-cpp: cpp/main.cpp cpp/dataset_route.hpp common/driver.h | build
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) $(WARN) -std=c++17 $< $(LDFLAGS) -o $@

test: all
	$(PYTHON) tests/check.py
bench: all
	$(PYTHON) tests/check.py --bench
sanitize:
	$(MAKE) clean
	$(MAKE) CFLAGS="$(SAN)" CXXFLAGS="$(SAN)" test
	$(MAKE) clean
clean:
	$(RM) $(PROGRAMS)
