#!/bin/sh
set -eu
cd "$(dirname "$0")"
for tool in ax links focus input touch
do
  swiftc "$tool.swift" -o "$tool"
done
