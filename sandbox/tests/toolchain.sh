#!/usr/bin/env bash
# Run inside any target: builds and runs something with each toolchain.
set -uo pipefail
T="$(mktemp -d)"
trap 'rm -rf "${T:?}"' EXIT
cd "$T" || exit 1
fail=0
t() { # name command...
  local name="$1" out
  shift
  if out="$("$@" 2>&1)"; then echo "ok    $name"; else
    echo "FAIL  $name"
    tail -5 <<<"$out" | sed 's/^/        /'
    fail=1
  fi
}
cat >a.cpp <<'C'
#include <print>
#include <vector>
int main(int argc, char**) {
  std::vector<int> v(3);
  std::println("hi {}", v.size());
  return argc > 1 ? v.data()[argc + 5] : 0;  // out of bounds with an argument, for ASan
}
C
printf 'cmake_minimum_required(VERSION 3.28)\nproject(p CXX)\nset(CMAKE_CXX_STANDARD 23)\nadd_executable(p a.cpp)\n' >CMakeLists.txt
t "g++ C++23" bash -c 'g++ -std=c++23 a.cpp -o g && ./g'
t "clang++, libc++, lld" bash -c 'clang++ -std=c++23 -stdlib=libc++ -fuse-ld=lld a.cpp -o c && ./c'
t "g++, mold" bash -c 'g++ -std=c++23 -fuse-ld=mold a.cpp -o m && ./m && readelf -p .comment m | grep -q mold'
for cc in g++ clang++; do
  t "$cc ASan reports a bug" bash -c "$cc -std=c++23 -g -fsanitize=address a.cpp -o s-$cc && ./s-$cc && ! ./s-$cc x 2>err-$cc && grep -q heap-buffer-overflow err-$cc"
done
t "CMake, Ninja, ccache" bash -c 'cmake -GNinja -B b -DCMAKE_CXX_COMPILER_LAUNCHER=ccache . && cmake --build b && b/p'
t "gdb (ptrace works)" bash -c 'gdb -batch -ex "break main" -ex run -ex bt ./s-g++ | grep -q "main (argc=1"'
t "valgrind" valgrind -q --error-exitcode=9 ./g
t "clang-tidy, clangd" bash -c 'clang-tidy a.cpp -- -std=c++23 && clangd --version'
cargo init -q --name r --bin --vcs none r 2>/dev/null
t "cargo, clippy, rustfmt" bash -c 'cd r && cargo run -q && cargo test -q && cargo clippy -q -- -D warnings && cargo fmt --check'
t "rust-analyzer, rust-src" bash -c 'rust-analyzer --version && test -d "$(rustc --print sysroot)/lib/rustlib/src/rust/library"'
t "node, npm, pnpm" bash -c 'node -e "process.exit(0)" && npm --version && pnpm --version'
t "uv venv" bash -c 'uv venv -q v && v/bin/python -c "import ssl, sqlite3"'
mkdir gomod && printf 'package main\n\nimport "fmt"\n\nfunc main() { fmt.Println("hi") }\n' >gomod/main.go
t "go, gopls, golangci-lint" bash -c 'cd gomod && go mod init example.com/g && go run . && golangci-lint run && gopls version'
printf 'class A { public static void main(String[] a) { System.out.println("hi"); } }\n' >A.java
t "java" bash -c 'javac A.java && java A'
cat >p.tex <<'T'
\documentclass[conference]{IEEEtran}
\usepackage[T1]{fontenc}
\usepackage{amsmath,booktabs,enumitem,microtype,siunitx,tikz,tcolorbox,algpseudocode,quantikz,hyperref}
\begin{document}\title{T}\author{A}\maketitle Text, \SI{3}{\metre}, $\int x\,dx$.\end{document}
T
t "LaTeX, an IEEE paper" latexmk -pdf -interaction=nonstopmode p.tex
echo '= Title' >t.typ
t "typst, pandoc, graphviz" bash -c 'typst compile t.typ && echo "# T" | pandoc -t html && echo "digraph{a->b}" | dot -Tsvg'
t "headless browser" uvx playwright@1.64.1 screenshot --browser chromium 'data:text/html,hi' s.png
t "CLI tools" bash -c 'for c in rg fd bat jq yq gh git-lfs delta fzf just hyperfine shellcheck shfmt tmux ffmpeg magick sqlite3 sccache; do command -v $c >/dev/null || { echo "missing $c"; exit 1; }; done'
t "not root, no sudo" bash -c '[ "$(id -u)" != 0 ] && ! command -v sudo'
exit $fail
