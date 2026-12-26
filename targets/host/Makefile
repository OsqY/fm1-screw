CC ?= gcc
CFLAGS := -std=gnu99 -O2 -Wall -Wextra -Werror -Wdouble-promotion -DPLAT_HOST=1 -DSCREW_HOST_LARGE_BUF=1 -I../../core
CORE_SRCS := ../../core/screw_samples.c ../../core/screw_dsp.c ../../core/screw_seq.c ../../core/screw_ui.c ../../core/screw_app.c
CORE_OBJS := $(patsubst ../../core/%.c,out/%.o,$(CORE_SRCS))

.PHONY: all test sanitize check-symbols check-fm1-syntax clean

all: out/test_screw_host

out:
	mkdir -p out

out/%.o: ../../core/%.c | out
	$(CC) $(CFLAGS) -c $< -o $@

out/plat_host.o: plat_host.c | out
	$(CC) $(CFLAGS) -c $< -o $@

out/test_screw_host: $(CORE_OBJS) out/plat_host.o test_screw_host.c | out
	$(CC) -std=gnu99 -O2 -Wall -Wextra -Werror -DPLAT_HOST=1 -DSCREW_HOST_LARGE_BUF=1 -I../../core $(CORE_OBJS) out/plat_host.o test_screw_host.c -o $@

test: out/test_screw_host
	./out/test_screw_host

check-symbols: $(CORE_OBJS)
	@echo "Checking core/*.o for forbidden heap/double/64-bit-div symbols..."
	@! nm -u $(CORE_OBJS) | grep -E '\b(malloc|calloc|realloc|free|__divdi3|__udivdi3|__moddi3|__umoddi3|__adddf3|__subdf3|__muldf3|__divdf3)\b'
	@echo "[PASS] Zero forbidden symbols in core/*.o"

check-fm1-syntax:
	@echo "Checking FM-1 tight-SRAM (!PLAT_HOST) build of core/ + targets/fm1/plat_fm1_glue.c..."
	$(CC) -std=gnu99 -O2 -Wall -Wextra -Werror -Wdouble-promotion -fsyntax-only -I../../core $(CORE_SRCS) ../fm1/plat_fm1_glue.c
	@echo "[PASS] FM-1 (!PLAT_HOST) syntax check clean"

sanitize: | out
	$(CC) -std=gnu99 -O1 -g -Wall -Wextra -Werror -Wdouble-promotion -fsanitize=address,undefined -fno-sanitize-recover=all -DPLAT_HOST=1 -DSCREW_HOST_LARGE_BUF=1 -I../../core $(CORE_SRCS) plat_host.c test_screw_host.c -o out/test_screw_san
	./out/test_screw_san

clean:
	rm -rf out
