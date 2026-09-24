# ================================================================
# ByteStream — C版引导编译器构建
# 产物: bin/bscc (C版引导编译器)
# ================================================================
CC       := gcc
CFLAGS   := -O2
TCC_INC  := /usr/include/tcc
TCC_LIBS := -ltcc -ldl -lm -lz

BSCC  := bin/bscc
COMPILER_SRC := bootcompiler/compiler.c

.PHONY: all clean

all: $(BSCC)

$(BSCC): $(COMPILER_SRC) bootcompiler/compiler.h bootcompiler/bscc_runtime.h
	$(CC) $(CFLAGS) -I$(TCC_INC) -o $@ $(COMPILER_SRC) $(TCC_LIBS)

clean:
	rm -f $(BSCC)
