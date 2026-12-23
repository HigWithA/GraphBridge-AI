#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
mkdir -p .local
lib=/Applications/Ollama.app/Contents/Resources
if [ ! -x .local/probe ]; then
  clang -arch x86_64 cpu/ollama_x86_runner.c -L"$lib" -Wl,-rpath,"$lib" -lllama -lggml -o .local/probe
fi
for f in direct7.py answer7.sh answer7.py bench7.py; do
  if [ -f ".local/$f" ]; then
    cmp "cpu/$f" ".local/$f" || exit 1
  else
    cp "cpu/$f" ".local/$f"
  fi
done
exec caffeinate -i sh .local/answer7.sh
