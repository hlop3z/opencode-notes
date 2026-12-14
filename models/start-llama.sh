#!/bin/sh
# Starts llama.cpp with the options it is given. Once every part of the model
# (-m) is on disk, it leaves out the download link (-mu): with the link,
# llama.cpp asks Hugging Face about the files at every start and may download
# the same 30 GB again.
set -eu

downloaded() {
  case $1 in
    *-00001-of-?????.gguf)
      total=${1##*-of-}
      total=${total%.gguf}
      for part in $(seq -f %05.0f 1 "$total"); do
        [ -s "${1%-00001-of-*}-$part-of-$total.gguf" ] || return 1
      done
      ;;
    *) [ -s "$1" ] ;;
  esac
}

model=
previous=
for option; do
  if [ "$previous" = -m ]; then model=$option; fi
  previous=$option
done

if downloaded "$model"; then
  echo "start-llama: model is on disk, starting without the download link"
  count=$#
  while [ "$count" -gt 0 ]; do
    option=$1
    shift
    count=$((count - 1))
    if [ "$option" = -mu ]; then
      shift
      count=$((count - 1))
    else
      set -- "$@" "$option"
    fi
  done
else
  echo "start-llama: model is missing or incomplete, downloading it"
fi

exec /app/llama-server "$@"
