#!/usr/bin/env bash
# A quick compile of the game's own scripts (Assembly-CSharp, no player build): Roslyn from the project's Unity editor,
# referencing the editor's UnityEngine modules, .NET Standard 2.1 and the packages Unity has already compiled
# (unity/Library/ScriptAssemblies, Newtonsoft). ~15 s against a full build's 20+ min; run it before queueing a build
# (the coordinator, 2026-12-12: two builds in a day lost to a duplicate member name). Exit 1 with the errors on a failure.
#   tools/unity/check_compile.sh [UNITY_DATA_DIR]
set -uo pipefail
cd "$(dirname "$0")/../../unity"
EDITOR_VERSION=$(sed -n 's/^m_EditorVersion: //p' ProjectSettings/ProjectVersion.txt | tr -d '\r')
DATA="${1:-/c/Program Files/Unity/Hub/Editor/$EDITOR_VERSION/Editor/Data}"
CSC=$(ls "$DATA"/DotNetSdk/sdk/*/Roslyn/bincore/csc.dll 2>/dev/null | head -1)
DOTNET=$(ls "$DATA"/DotNetSdk/dotnet.exe 2>/dev/null || command -v dotnet)
[ -n "$CSC" ] || { echo "check_compile: no Roslyn under $DATA"; exit 2; }
[ -d Library/ScriptAssemblies ] || { echo "check_compile: open or build the project once (no Library/ScriptAssemblies)"; exit 2; }
OUT=$(mktemp -d)
RSP="$OUT/check.rsp"
win() { cygpath -w "$1" 2>/dev/null || echo "$1"; }
{
  echo "-nologo -noconfig -target:library -nostdlib -langversion:10 -nullable:enable -nowarn:CS8600,CS8601,CS8602,CS8603,CS8604,CS8618,CS8619,CS8620,CS8625,CS0618,CS0649,CS0169,CS0414,CS0067"
  echo "-define:UNITY_6000;UNITY_STANDALONE;UNITY_STANDALONE_WIN;ENABLE_LEGACY_INPUT_MANAGER;ENABLE_INPUT_SYSTEM"
  echo "-out:\"$(win "$OUT/Assembly-CSharp.dll")\""
  echo "-r:\"$(win "$DATA/NetStandard/ref/2.1.0/netstandard.dll")\""
  for f in "$DATA"/NetStandard/compat/2.1.0/shims/netfx/*.dll; do [ -f "$f" ] && echo "-r:\"$(win "$f")\""; done
  for f in "$DATA"/Managed/UnityEngine/*.dll; do echo "-r:\"$(win "$f")\""; done
  for f in Library/ScriptAssemblies/*.dll; do
    case "$(basename "$f")" in Assembly-CSharp*|*Editor*|*Tests*|*CodeGen*) continue ;; esac
    echo "-r:\"$(win "$PWD/$f")\""
  done
  for f in $(find Library/PackageCache -path "*newtonsoft-json*/Runtime/Newtonsoft.Json.dll" | head -1); do echo "-r:\"$(win "$PWD/$f")\""; done
  find Assets -name "*.cs" -not -path "*/Editor/*" | while read -r f; do echo "\"$(win "$PWD/$f")\""; done
  for f in ${CHECK_EXTRA:-}; do echo "\"$(win "$f")\""; done
} > "$RSP"
"$DOTNET" "$CSC" "@$(win "$RSP")" > "$OUT/log.txt" 2>&1
rc=$?
grep -E "error CS" "$OUT/log.txt" | sort -u | head -40
n=$(grep -cE "error CS" "$OUT/log.txt")
echo "[check_compile] rc=$rc, $n errors"
rm -rf "${OUT:?}"
[ "$rc" = 0 ]
